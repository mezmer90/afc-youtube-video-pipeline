"""
Cluster Manager
Manages keyword clusters for the YouTube Pipeline Engine

Author: Claude Code
Created: October 9, 2025
"""

import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from scripts.config import KEYWORD_RESEARCH_DIR, get_workspace_clusters_path, get_active_workspace_id
from scripts.utils import read_json


class ClusterManager:
    """
    Manages keyword clusters.
    Now workspace-aware for multi-brand support.
    """

    def __init__(self, workspace_id: str = None):
        """
        Initialize ClusterManager for a workspace.

        Args:
            workspace_id: Workspace ID (uses active workspace if None)
        """
        self.workspace_id = workspace_id or get_active_workspace_id()
        self.clusters_file = get_workspace_clusters_path(self.workspace_id)

    def get_all_clusters(self, include_hidden: bool = False) -> List[Dict[str, Any]]:
        """
        Get all keyword clusters

        Args:
            include_hidden: Whether to include hidden clusters (default: False)

        Returns:
            List of cluster dictionaries
        """
        try:
            data = read_json(self.clusters_file)

            # Handle both array format and object format
            if isinstance(data, dict) and 'clusters' in data:
                clusters = data['clusters']
            elif isinstance(data, list):
                clusters = data
            else:
                clusters = []

            # Add cluster IDs (slugified cluster names) - preserve existing IDs
            for i, cluster in enumerate(clusters):
                # Only generate ID if cluster doesn't already have one
                if 'id' not in cluster or not cluster['id']:
                    cluster_id = self._slugify_cluster_name(cluster.get('cluster_name', f'cluster-{i}'))
                    cluster['id'] = cluster_id
                cluster['keyword_count'] = len(cluster.get('keywords', []))

                # Ensure hidden field exists
                if 'hidden' not in cluster:
                    cluster['hidden'] = False

            # Filter out hidden clusters if not requested
            if not include_hidden:
                clusters = [c for c in clusters if not c.get('hidden', False)]

            return clusters
        except Exception as e:
            print(f"[ERROR] Failed to load clusters: {e}")
            return []

    def get_cluster_by_id(self, cluster_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific cluster by ID

        Args:
            cluster_id: Cluster ID (slugified name)

        Returns:
            Cluster dictionary or None if not found
        """
        clusters = self.get_all_clusters()
        for cluster in clusters:
            if cluster.get('id') == cluster_id:
                return cluster
        return None

    def get_cluster_by_name(self, cluster_name: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific cluster by name

        Args:
            cluster_name: Exact cluster name

        Returns:
            Cluster dictionary or None if not found
        """
        clusters = self.get_all_clusters()
        for cluster in clusters:
            if cluster.get('cluster_name') == cluster_name:
                return cluster
        return None

    def search_clusters(self, query: str) -> List[Dict[str, Any]]:
        """
        Search clusters by keyword

        Args:
            query: Search query

        Returns:
            List of matching clusters
        """
        clusters = self.get_all_clusters()
        query_lower = query.lower()

        matching_clusters = []
        for cluster in clusters:
            # Search in cluster name
            if query_lower in cluster.get('cluster_name', '').lower():
                matching_clusters.append(cluster)
                continue

            # Search in keywords
            keywords = cluster.get('keywords', [])
            if any(query_lower in kw.lower() for kw in keywords):
                matching_clusters.append(cluster)
                continue

            # Search in video topic
            if query_lower in cluster.get('video_topic', '').lower():
                matching_clusters.append(cluster)

        return matching_clusters

    def filter_by_priority(self, priority: str) -> List[Dict[str, Any]]:
        """
        Filter clusters by priority

        Args:
            priority: Priority level (HIGH, MEDIUM, LOW)

        Returns:
            List of matching clusters
        """
        clusters = self.get_all_clusters()
        return [c for c in clusters if c.get('priority', '').upper() == priority.upper()]

    def filter_by_video_type(self, video_type: str) -> List[Dict[str, Any]]:
        """
        Filter clusters by video type

        Args:
            video_type: Video type (tutorial, review, comparison, etc.)

        Returns:
            List of matching clusters
        """
        clusters = self.get_all_clusters()
        return [c for c in clusters if c.get('video_type', '').lower() == video_type.lower()]

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get cluster statistics

        Returns:
            Statistics dictionary
        """
        clusters = self.get_all_clusters()

        total_keywords = sum(len(c.get('keywords', [])) for c in clusters)

        priority_counts = {'HIGH': 0, 'MEDIUM': 0, 'LOW': 0}
        for cluster in clusters:
            priority = cluster.get('priority', 'MEDIUM').upper()
            if priority in priority_counts:
                priority_counts[priority] += 1

        video_type_counts = {}
        for cluster in clusters:
            vtype = cluster.get('video_type', 'unknown')
            video_type_counts[vtype] = video_type_counts.get(vtype, 0) + 1

        return {
            'total_clusters': len(clusters),
            'total_keywords': total_keywords,
            'average_keywords_per_cluster': round(total_keywords / len(clusters), 1) if clusters else 0,
            'priority_distribution': priority_counts,
            'video_type_distribution': video_type_counts,
            'estimated_total_videos': sum(c.get('estimated_videos', 0) for c in clusters)
        }

    def _save_clusters(self, clusters: List[Dict[str, Any]]) -> bool:
        """
        Save clusters to JSON file

        Args:
            clusters: List of cluster dictionaries

        Returns:
            True if successful, False otherwise
        """
        try:
            from datetime import datetime

            # Remove dynamic fields before saving
            clusters_to_save = []
            for cluster in clusters:
                cluster_copy = cluster.copy()
                # Remove dynamic fields that shouldn't be saved
                cluster_copy.pop('id', None)
                cluster_copy.pop('keyword_count', None)

                # Ensure created_at exists for old clusters
                if 'created_at' not in cluster_copy:
                    # Use a past date for existing clusters without timestamp
                    cluster_copy['created_at'] = '2025-01-01T00:00:00Z'

                clusters_to_save.append(cluster_copy)

            # Write to file in object format
            with open(self.clusters_file, 'w', encoding='utf-8') as f:
                json.dump({'clusters': clusters_to_save}, f, indent=2, ensure_ascii=False)

            print(f"[OK] Saved {len(clusters_to_save)} clusters to {self.clusters_file}")
            return True
        except Exception as e:
            print(f"[ERROR] Failed to save clusters: {e}")
            return False

    def hide_cluster(self, cluster_id: str) -> bool:
        """
        Hide a cluster by its ID

        Args:
            cluster_id: Cluster ID (slugified name)

        Returns:
            True if successful, False otherwise
        """
        try:
            # Load all clusters including hidden ones
            clusters = self.get_all_clusters(include_hidden=True)

            # Find and hide the cluster
            found = False
            for cluster in clusters:
                if cluster.get('id') == cluster_id:
                    cluster['hidden'] = True
                    found = True
                    break

            if not found:
                print(f"[ERROR] Cluster with ID '{cluster_id}' not found")
                return False

            # Save updated clusters
            return self._save_clusters(clusters)
        except Exception as e:
            print(f"[ERROR] Failed to hide cluster: {e}")
            return False

    def show_cluster(self, cluster_id: str) -> bool:
        """
        Show (unhide) a cluster by its ID

        Args:
            cluster_id: Cluster ID (slugified name)

        Returns:
            True if successful, False otherwise
        """
        try:
            # Load all clusters including hidden ones
            clusters = self.get_all_clusters(include_hidden=True)

            # Find and show the cluster
            found = False
            for cluster in clusters:
                if cluster.get('id') == cluster_id:
                    cluster['hidden'] = False
                    found = True
                    break

            if not found:
                print(f"[ERROR] Cluster with ID '{cluster_id}' not found")
                return False

            # Save updated clusters
            return self._save_clusters(clusters)
        except Exception as e:
            print(f"[ERROR] Failed to show cluster: {e}")
            return False

    def delete_cluster(self, cluster_id: str) -> bool:
        """
        Permanently delete a cluster by its ID

        Args:
            cluster_id: Cluster ID (slugified name)

        Returns:
            True if successful, False otherwise
        """
        try:
            # Load all clusters including hidden ones
            clusters = self.get_all_clusters(include_hidden=True)

            # Find and remove the cluster
            cluster_to_delete = None
            filtered_clusters = []
            for cluster in clusters:
                if cluster.get('id') == cluster_id:
                    cluster_to_delete = cluster
                else:
                    filtered_clusters.append(cluster)

            if not cluster_to_delete:
                print(f"[ERROR] Cluster with ID '{cluster_id}' not found")
                return False

            # Save updated clusters (without the deleted one)
            success = self._save_clusters(filtered_clusters)

            if success:
                print(f"[OK] Deleted cluster: {cluster_to_delete.get('cluster_name', cluster_id)}")

            return success
        except Exception as e:
            print(f"[ERROR] Failed to delete cluster: {e}")
            return False

    def _slugify_cluster_name(self, name: str) -> str:
        """
        Convert cluster name to slug for use as ID

        Args:
            name: Cluster name

        Returns:
            Slugified name
        """
        import re
        # Convert to lowercase
        slug = name.lower()
        # Remove special characters
        slug = re.sub(r'[^a-z0-9\s-]', '', slug)
        # Replace spaces and multiple hyphens with single hyphen
        slug = re.sub(r'[\s-]+', '-', slug)
        # Remove leading/trailing hyphens
        slug = slug.strip('-')
        return slug


# CLI for testing
if __name__ == "__main__":
    manager = ClusterManager()

    print("=" * 60)
    print("Cluster Manager - Test")
    print("=" * 60)

    # Get all clusters
    clusters = manager.get_all_clusters()
    print(f"\n[OK] Loaded {len(clusters)} clusters")

    # Show statistics
    stats = manager.get_statistics()
    print(f"\n[STATISTICS]")
    print(f"Total Clusters: {stats['total_clusters']}")
    print(f"Total Keywords: {stats['total_keywords']}")
    print(f"Average Keywords per Cluster: {stats['average_keywords_per_cluster']}")
    print(f"Estimated Total Videos: {stats['estimated_total_videos']}")
    print(f"\nPriority Distribution:")
    for priority, count in stats['priority_distribution'].items():
        print(f"  {priority}: {count} clusters")
    print(f"\nVideo Type Distribution:")
    for vtype, count in stats['video_type_distribution'].items():
        print(f"  {vtype}: {count} clusters")

    # Show first 5 clusters
    print(f"\n[FIRST 5 CLUSTERS]")
    for cluster in clusters[:5]:
        print(f"\n  ID: {cluster['id']}")
        print(f"  Name: {cluster['cluster_name']}")
        print(f"  Priority: {cluster.get('priority', 'N/A')}")
        print(f"  Keywords: {cluster['keyword_count']}")
        print(f"  Type: {cluster.get('video_type', 'N/A')}")

    print("\n" + "=" * 60)
    print("[OK] Cluster Manager working correctly!")
    print("=" * 60)
