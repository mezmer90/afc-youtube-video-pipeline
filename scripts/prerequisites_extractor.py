"""
Prerequisites Extractor
Extracts actionable pre-requisites from video scripts using AI

Author: Claude Code
Created: October 9, 2025
"""

import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
from scripts.project_manager import ProjectManager
from scripts.api_client import OpenRouterClient
from scripts.utils import read_markdown, write_json, backup_file


class PrerequisitesExtractor:
    """Extracts pre-requisites from video scripts"""

    def __init__(self):
        """Initialize PrerequisitesExtractor"""
        self.project_manager = ProjectManager()
        self.api_client = OpenRouterClient(require_api_key=False)
        print("[OK] Prerequisites extractor initialized")

    def extract_prerequisites(
        self,
        project_id: str,
        custom_instructions: Optional[str] = None,
        progress_callback: Optional[Callable] = None
    ) -> bool:
        """
        Extract pre-requisites from script using AI

        Args:
            project_id: Project ID
            custom_instructions: Optional custom instructions for AI

        Returns:
            True if successful, False otherwise
        """
        try:
            # Report starting progress
            if progress_callback:
                progress_callback(0, "Starting prerequisites extraction...")

            # Get project
            project = self.project_manager.get_project(project_id)
            if not project:
                print(f"[ERROR] Project not found: {project_id}")
                return False

            # Check if script exists
            project_dir = self.project_manager.get_project_dir(project_id)
            script_path = project_dir / 'script.md'

            if not script_path.exists():
                print(f"[ERROR] Script not found. Generate script first.")
                return False

            # Load script
            script_content = read_markdown(script_path)
            if not script_content:
                print(f"[ERROR] Script is empty")
                return False

            if progress_callback:
                progress_callback(25, "Analyzing script content...")

            print(f"\n[INFO] Extracting pre-requisites for: {project['title']}")
            print(f"[INFO] Script length: {len(script_content)} characters")

            # Prepare prompt variables
            prompt_variables = {
                'TOPIC': project['title'],
                'SCRIPT': script_content[:15000]  # Limit to avoid token overflow
            }

            # Add custom instructions if provided
            if custom_instructions:
                prompt_variables['CUSTOM_INSTRUCTIONS'] = custom_instructions

            # Generate pre-requisites using AI
            print("[INFO] Calling AI to extract pre-requisites...")

            if progress_callback:
                progress_callback(50, "Calling Claude API to extract prerequisites (1-2 minutes)...")

            response = self.api_client.generate_with_prompt_template(
                prompt_name='prerequisites_prompt',
                variables=prompt_variables,
                max_tokens=3000,
                temperature=0.5  # Lower temperature for more structured output
            )

            # Parse JSON response
            response_text = response.strip()

            if progress_callback:
                progress_callback(75, "Processing prerequisites response...")

            # Extract JSON if wrapped in markdown code block
            if response_text.startswith('```'):
                lines = response_text.split('\n')
                # Find the JSON content between ``` markers
                json_lines = []
                in_json = False
                for line in lines:
                    if line.strip().startswith('```'):
                        if in_json:
                            break
                        in_json = True
                        continue
                    if in_json:
                        json_lines.append(line)
                response_text = '\n'.join(json_lines)

            try:
                prerequisites_data = json.loads(response_text)
            except json.JSONDecodeError as e:
                print(f"[ERROR] Failed to parse JSON response: {e}")
                print(f"[DEBUG] Response: {response_text[:500]}")
                return False

            # Validate structure
            if 'prerequisites' not in prerequisites_data:
                print(f"[ERROR] Invalid response structure (missing 'prerequisites' key)")
                return False

            prerequisites = prerequisites_data['prerequisites']

            # Validate that prerequisites array is not empty
            if not prerequisites or len(prerequisites) == 0:
                print(f"[WARNING] No prerequisites found in script")
                print(f"[INFO] The AI did not identify any prerequisites in this script.")
                print(f"[INFO] You can either:")
                print(f"  1. Add prerequisites manually in the UI")
                print(f"  2. Regenerate the script with more specific instructions")
                print(f"  3. Provide custom instructions to the prerequisites extractor")
                return False

            # Add metadata
            from datetime import datetime
            prerequisites_data['extracted_at'] = datetime.now().isoformat()
            prerequisites_data['project_id'] = project_id
            prerequisites_data['project_title'] = project['title']

            # Save prerequisites
            prerequisites_path = project_dir / 'prerequisites.json'

            # Backup existing file if present
            if prerequisites_path.exists():
                backup_file(prerequisites_path)

            write_json(prerequisites_path, prerequisites_data)

            if progress_callback:
                progress_callback(90, "Saving prerequisites...")

            print(f"\n[OK] Extracted {len(prerequisites)} pre-requisites")

            # Print summary by category
            categories = {}
            for prereq in prerequisites:
                cat = prereq.get('category', 'Other')
                categories[cat] = categories.get(cat, 0) + 1

            print(f"\n[SUMMARY] Pre-requisites by category:")
            for cat, count in categories.items():
                print(f"  {cat}: {count}")

            # Update project stage (don't change status, just mark prerequisites as complete)
            project_data = self.project_manager.get_project(project_id)
            if project_data:
                project_data['stage'] = 'prerequisites_complete'
                self.project_manager.save_project(project_data)

            if progress_callback:
                progress_callback(100, "Prerequisites extraction complete!")

            return True

        except Exception as e:
            print(f"[ERROR] Failed to extract pre-requisites: {e}")
            import traceback
            traceback.print_exc()
            return False

    def get_prerequisites(self, project_id: str) -> Dict[str, Any]:
        """
        Get pre-requisites for a project

        Args:
            project_id: Project ID

        Returns:
            Pre-requisites data or empty dict
        """
        try:
            project_dir = self.project_manager.get_project_dir(project_id)
            prerequisites_path = project_dir / 'prerequisites.json'

            if not prerequisites_path.exists():
                return {'prerequisites': []}

            with open(prerequisites_path, 'r', encoding='utf-8') as f:
                return json.load(f)

        except Exception as e:
            print(f"[ERROR] Failed to load pre-requisites: {e}")
            return {'prerequisites': []}

    def add_prerequisite(
        self,
        project_id: str,
        category: str,
        title: str,
        description: str = "",
        linked_section: str = "",
        timestamp: str = "",
        required: bool = True
    ) -> bool:
        """
        Manually add a pre-requisite

        Args:
            project_id: Project ID
            category: Category (Tools/Accounts, URLs, Files, Settings, Other)
            title: Pre-requisite title
            description: Description
            linked_section: Script section name
            timestamp: Timestamp in script
            required: Is it required?

        Returns:
            True if successful
        """
        try:
            # Get existing prerequisites
            prerequisites_data = self.get_prerequisites(project_id)

            # Add new prerequisite
            new_prereq = {
                'category': category,
                'title': title,
                'description': description,
                'linked_section': linked_section,
                'timestamp': timestamp,
                'required': required
            }

            prerequisites_data['prerequisites'].append(new_prereq)

            # Save
            project_dir = self.project_manager.get_project_dir(project_id)
            prerequisites_path = project_dir / 'prerequisites.json'
            write_json(prerequisites_path, prerequisites_data)

            print(f"[OK] Added pre-requisite: {title}")
            return True

        except Exception as e:
            print(f"[ERROR] Failed to add pre-requisite: {e}")
            return False

    def update_prerequisite(
        self,
        project_id: str,
        prereq_index: int,
        updates: Dict[str, Any]
    ) -> bool:
        """
        Update a pre-requisite

        Args:
            project_id: Project ID
            prereq_index: Index of pre-requisite to update
            updates: Fields to update

        Returns:
            True if successful
        """
        try:
            prerequisites_data = self.get_prerequisites(project_id)
            prerequisites = prerequisites_data.get('prerequisites', [])

            if prereq_index < 0 or prereq_index >= len(prerequisites):
                print(f"[ERROR] Invalid pre-requisite index: {prereq_index}")
                return False

            # Update fields
            for key, value in updates.items():
                prerequisites[prereq_index][key] = value

            # Save
            project_dir = self.project_manager.get_project_dir(project_id)
            prerequisites_path = project_dir / 'prerequisites.json'
            write_json(prerequisites_path, prerequisites_data)

            print(f"[OK] Updated pre-requisite at index {prereq_index}")
            return True

        except Exception as e:
            print(f"[ERROR] Failed to update pre-requisite: {e}")
            return False

    def delete_prerequisite(self, project_id: str, prereq_index: int) -> bool:
        """
        Delete a pre-requisite

        Args:
            project_id: Project ID
            prereq_index: Index of pre-requisite to delete

        Returns:
            True if successful
        """
        try:
            prerequisites_data = self.get_prerequisites(project_id)
            prerequisites = prerequisites_data.get('prerequisites', [])

            if prereq_index < 0 or prereq_index >= len(prerequisites):
                print(f"[ERROR] Invalid pre-requisite index: {prereq_index}")
                return False

            # Remove
            deleted = prerequisites.pop(prereq_index)

            # Save
            project_dir = self.project_manager.get_project_dir(project_id)
            prerequisites_path = project_dir / 'prerequisites.json'
            write_json(prerequisites_path, prerequisites_data)

            print(f"[OK] Deleted pre-requisite: {deleted.get('title', 'Unknown')}")
            return True

        except Exception as e:
            print(f"[ERROR] Failed to delete pre-requisite: {e}")
            return False


# CLI for testing
if __name__ == "__main__":
    import sys

    extractor = PrerequisitesExtractor()

    if len(sys.argv) < 2:
        print("Usage: python -m scripts.prerequisites_extractor <project_id>")
        sys.exit(1)

    project_id = sys.argv[1]

    print("="*60)
    print("Prerequisites Extractor - Test")
    print("="*60)

    success = extractor.extract_prerequisites(project_id)

    if success:
        # Show extracted prerequisites
        prereqs_data = extractor.get_prerequisites(project_id)
        prereqs = prereqs_data.get('prerequisites', [])

        print(f"\n[EXTRACTED PRE-REQUISITES] ({len(prereqs)} total)")
        for i, prereq in enumerate(prereqs):
            print(f"\n{i+1}. [{prereq['category']}] {prereq['title']}")
            print(f"   Description: {prereq.get('description', 'N/A')}")
            print(f"   Section: {prereq.get('linked_section', 'N/A')} {prereq.get('timestamp', '')}")
            print(f"   Required: {'Yes' if prereq.get('required', True) else 'No'}")

    print("\n" + "="*60)
