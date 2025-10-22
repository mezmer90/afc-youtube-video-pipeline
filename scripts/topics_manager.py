"""
Topics Manager
Manages video topics linked to keyword clusters

Author: Claude Code
Created: October 9, 2025
"""

import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
from scripts.config import BASE_DIR, get_workspace_topics_path, get_active_workspace_id
from scripts.utils import read_json, write_json, slugify, load_prompt_template
from scripts.api_client import OpenRouterClient


class TopicsManager:
    """
    Manages video topics.
    Now workspace-aware for multi-brand support.
    """

    def __init__(self, workspace_id: str = None):
        """
        Initialize TopicsManager for a workspace.

        Args:
            workspace_id: Workspace ID (uses active workspace if None)
        """
        self.workspace_id = workspace_id or get_active_workspace_id()
        self.topics_file = get_workspace_topics_path(self.workspace_id)
        self.api_client = OpenRouterClient(require_api_key=False)

        # Create topics file if it doesn't exist
        if not self.topics_file.exists():
            write_json(self.topics_file, {'topics': []})

    def get_all_topics(self) -> List[Dict[str, Any]]:
        """
        Get all topics

        Returns:
            List of topic dictionaries
        """
        try:
            data = read_json(self.topics_file)
            return data.get('topics', [])
        except Exception as e:
            print(f"[ERROR] Failed to load topics: {e}")
            return []

    def get_topic_by_id(self, topic_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific topic by ID

        Args:
            topic_id: Topic ID

        Returns:
            Topic dictionary or None if not found
        """
        topics = self.get_all_topics()
        for topic in topics:
            if topic.get('id') == topic_id:
                return topic
        return None

    def get_topics_by_cluster(self, cluster_id: str) -> List[Dict[str, Any]]:
        """
        Get all topics for a specific cluster

        Args:
            cluster_id: Cluster ID

        Returns:
            List of topics for this cluster
        """
        topics = self.get_all_topics()
        return [t for t in topics if t.get('cluster_id') == cluster_id]

    def get_topics_by_status(self, status: str) -> List[Dict[str, Any]]:
        """
        Get all topics with a specific status

        Args:
            status: Topic status (pending, approved, archived)

        Returns:
            List of matching topics
        """
        topics = self.get_all_topics()
        return [t for t in topics if t.get('status', 'pending').lower() == status.lower()]

    def create_topic(
        self,
        cluster_id: str,
        cluster_name: str,
        title: str,
        description: str = "",
        source: str = "manual"
    ) -> Dict[str, Any]:
        """
        Create a new topic

        Args:
            cluster_id: Cluster ID this topic belongs to
            cluster_name: Cluster name (for display)
            title: Topic title
            description: Topic description
            source: How topic was created (manual or ai_generated)

        Returns:
            Created topic dictionary
        """
        topics = self.get_all_topics()

        # Generate unique ID
        topic_id = self._generate_topic_id(title)

        # Check if ID already exists
        counter = 1
        original_id = topic_id
        while any(t.get('id') == topic_id for t in topics):
            topic_id = f"{original_id}-{counter}"
            counter += 1

        # Create topic
        topic = {
            'id': topic_id,
            'cluster_id': cluster_id,
            'cluster_name': cluster_name,
            'title': title,
            'description': description,
            'status': 'pending',
            'source': source,
            'created_at': datetime.now().isoformat(),
            'approved_at': None,
            'project_id': None  # Set when approved and project is created
        }

        # Add to topics
        topics.append(topic)

        # Save
        write_json(self.topics_file, {'topics': topics})

        print(f"[OK] Topic created: {topic_id}")
        return topic

    def update_topic(self, topic_id: str, updates: Dict[str, Any]) -> bool:
        """
        Update a topic

        Args:
            topic_id: Topic ID to update
            updates: Dictionary of fields to update

        Returns:
            True if successful, False otherwise
        """
        topics = self.get_all_topics()

        for i, topic in enumerate(topics):
            if topic.get('id') == topic_id:
                # Update fields
                for key, value in updates.items():
                    if key != 'id':  # Don't allow changing ID
                        topic[key] = value

                topic['updated_at'] = datetime.now().isoformat()

                # Save
                write_json(self.topics_file, {'topics': topics})
                print(f"[OK] Topic updated: {topic_id}")
                return True

        print(f"[ERROR] Topic not found: {topic_id}")
        return False

    def approve_topic(self, topic_id: str, project_id: str) -> bool:
        """
        Approve a topic and link it to a project

        Args:
            topic_id: Topic ID to approve
            project_id: Project ID that was created from this topic

        Returns:
            True if successful, False otherwise
        """
        updates = {
            'status': 'approved',
            'approved_at': datetime.now().isoformat(),
            'project_id': project_id
        }
        return self.update_topic(topic_id, updates)

    def archive_topic(self, topic_id: str) -> bool:
        """
        Archive a topic (soft delete)

        Args:
            topic_id: Topic ID to archive

        Returns:
            True if successful, False otherwise
        """
        updates = {
            'status': 'archived',
            'archived_at': datetime.now().isoformat()
        }
        return self.update_topic(topic_id, updates)

    def delete_topic(self, topic_id: str) -> bool:
        """
        Permanently delete a topic

        Args:
            topic_id: Topic ID to delete

        Returns:
            True if successful, False otherwise
        """
        topics = self.get_all_topics()

        # Find and remove topic
        filtered_topics = [t for t in topics if t.get('id') != topic_id]

        if len(filtered_topics) == len(topics):
            print(f"[ERROR] Topic not found: {topic_id}")
            return False

        # Save
        write_json(self.topics_file, {'topics': filtered_topics})
        print(f"[OK] Topic deleted: {topic_id}")
        return True

    def generate_topics_from_cluster(
        self,
        cluster_id: str,
        cluster_name: str,
        cluster_keywords: List[str],
        count: int = 5,
        custom_instructions: str = None
    ) -> List[Dict[str, Any]]:
        """
        Generate topic ideas using AI

        Args:
            cluster_id: Cluster ID
            cluster_name: Cluster name
            cluster_keywords: List of keywords in cluster
            count: Number of topics to generate (default 5)
            custom_instructions: Optional custom instructions to guide topic generation

        Returns:
            List of generated topics
        """
        # Prepare keywords sample (first 20 keywords)
        keywords_sample = cluster_keywords[:20]

        # Get current date for context
        current_date = datetime.now().strftime("%B %d, %Y")

        # Build prompt
        prompt = load_prompt_template('topics_generation_prompt', {
            'CURRENT_DATE': current_date,
            'CLUSTER_NAME': cluster_name,
            'CLUSTER_KEYWORDS': ', '.join(keywords_sample),
            'COUNT': str(count),
            'CUSTOM_INSTRUCTIONS': custom_instructions if custom_instructions else 'None'
        })

        try:
            print(f"[INFO] Generating {count} topic ideas for cluster: {cluster_name}")
            if custom_instructions:
                print(f"[INFO] Using custom instructions: {custom_instructions[:100]}...")

            # Call AI
            response = self.api_client.generate(
                prompt=prompt,
                max_tokens=2000,
                temperature=0.8  # Higher temperature for more creative ideas
            )

            # Parse JSON response
            response_text = response.strip()

            # Extract JSON if wrapped in markdown code block
            if response_text.startswith('```'):
                lines = response_text.split('\n')
                response_text = '\n'.join(lines[1:-1])  # Remove first and last lines (```)

            data = json.loads(response_text)

            # Create topics
            generated_topics = []
            for topic_data in data.get('topics', [])[:count]:
                topic = self.create_topic(
                    cluster_id=cluster_id,
                    cluster_name=cluster_name,
                    title=topic_data.get('title', 'Untitled Topic'),
                    description=topic_data.get('description', ''),
                    source='ai_generated'
                )
                generated_topics.append(topic)

            print(f"[OK] Generated {len(generated_topics)} topics")
            return generated_topics

        except Exception as e:
            print(f"[ERROR] Failed to generate topics: {e}")
            return []

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get topic statistics

        Returns:
            Statistics dictionary
        """
        topics = self.get_all_topics()

        status_counts = {
            'pending': len([t for t in topics if t.get('status') == 'pending']),
            'approved': len([t for t in topics if t.get('status') == 'approved']),
            'archived': len([t for t in topics if t.get('status') == 'archived'])
        }

        source_counts = {
            'manual': len([t for t in topics if t.get('source') == 'manual']),
            'ai_generated': len([t for t in topics if t.get('source') == 'ai_generated'])
        }

        return {
            'total_topics': len(topics),
            'status_distribution': status_counts,
            'source_distribution': source_counts
        }

    def _generate_topic_id(self, title: str) -> str:
        """
        Generate topic ID from title

        Args:
            title: Topic title

        Returns:
            Topic ID (slugified title)
        """
        return slugify(title)


# CLI for testing
if __name__ == "__main__":
    manager = TopicsManager()

    print("=" * 60)
    print("Topics Manager - Test")
    print("=" * 60)

    # Get all topics
    topics = manager.get_all_topics()
    print(f"\n[OK] Loaded {len(topics)} topics")

    # Show statistics
    stats = manager.get_statistics()
    print(f"\n[STATISTICS]")
    print(f"Total Topics: {stats['total_topics']}")
    print(f"\nStatus Distribution:")
    for status, count in stats['status_distribution'].items():
        print(f"  {status}: {count} topics")
    print(f"\nSource Distribution:")
    for source, count in stats['source_distribution'].items():
        print(f"  {source}: {count} topics")

    print("\n" + "=" * 60)
    print("[OK] Topics Manager working correctly!")
    print("=" * 60)
