"""
Cleanup Script - Reset/Delete Project Data
Provides safe cleanup options for testing and troubleshooting
"""

import sys
from pathlib import Path
import shutil
import json
from datetime import datetime

# Add scripts to path
sys.path.insert(0, str(Path(__file__).parent))

from scripts.project_manager import ProjectManager
from scripts.cluster_manager import ClusterManager
from scripts.topics_manager import TopicsManager
from scripts.workspace_manager import WorkspaceManager


class Cleanup:
    """Safe cleanup utilities for resetting data"""

    def __init__(self):
        self.workspace_manager = WorkspaceManager()
        self.project_manager = ProjectManager()
        self.cluster_manager = ClusterManager()
        self.topics_manager = TopicsManager()

    def delete_all_projects(self, confirm: bool = False):
        """Delete ALL projects in active workspace"""
        if not confirm:
            print("⚠️  WARNING: This will DELETE ALL PROJECTS in the active workspace!")
            response = input("Type 'DELETE ALL PROJECTS' to confirm: ")
            if response != "DELETE ALL PROJECTS":
                print("❌ Cancelled")
                return False

        projects = self.project_manager.list_projects()
        print(f"\n🗑️  Deleting {len(projects)} projects...")

        for project in projects:
            project_id = project['id']
            print(f"  - Deleting: {project_id}")
            self.project_manager.archive_project(project_id, "Cleanup script")

        print(f"✅ Deleted {len(projects)} projects")
        return True

    def delete_all_topics(self, confirm: bool = False):
        """Delete ALL topics in active workspace"""
        if not confirm:
            print("⚠️  WARNING: This will DELETE ALL TOPICS in the active workspace!")
            response = input("Type 'DELETE ALL TOPICS' to confirm: ")
            if response != "DELETE ALL TOPICS":
                print("❌ Cancelled")
                return False

        topics = self.topics_manager.get_all_topics()
        print(f"\n🗑️  Deleting {len(topics)} topics...")

        for topic in topics:
            topic_id = topic['id']
            print(f"  - Deleting: {topic_id}")
            self.topics_manager.delete_topic(topic_id)

        print(f"✅ Deleted {len(topics)} topics")
        return True

    def delete_all_clusters(self, confirm: bool = False):
        """Delete ALL clusters in active workspace"""
        if not confirm:
            print("⚠️  WARNING: This will DELETE ALL CLUSTERS in the active workspace!")
            response = input("Type 'DELETE ALL CLUSTERS' to confirm: ")
            if response != "DELETE ALL CLUSTERS":
                print("❌ Cancelled")
                return False

        clusters = self.cluster_manager.get_all_clusters()
        print(f"\n🗑️  Deleting {len(clusters)} clusters...")

        for cluster in clusters:
            cluster_id = cluster['id']
            print(f"  - Deleting: {cluster_id}")
            self.cluster_manager.delete_cluster(cluster_id)

        print(f"✅ Deleted {len(clusters)} clusters")
        return True

    def delete_project_generated_files(self, project_id: str):
        """Delete only generated files for a project, keep config"""
        print(f"\n🗑️  Deleting generated files for: {project_id}")

        project_dir = self.project_manager.get_project_dir(project_id)
        if not project_dir.exists():
            print(f"❌ Project not found: {project_id}")
            return False

        # Files to delete
        files_to_delete = [
            'research.md',
            'script.md',
            'sidebar.html',
            'presentation.html',
            'metadata.json',
            'prerequisites.json',
            'html_generation_result.json',
            'locked_sections.json'
        ]

        deleted = 0
        for filename in files_to_delete:
            file_path = project_dir / filename
            if file_path.exists():
                file_path.unlink()
                print(f"  ✓ Deleted: {filename}")
                deleted += 1

        # Delete screenshots folder
        screenshots_dir = project_dir / 'screenshots'
        if screenshots_dir.exists():
            shutil.rmtree(screenshots_dir)
            print(f"  ✓ Deleted: screenshots/")
            deleted += 1

        # Reset project stage
        project = self.project_manager.get_project(project_id)
        if project:
            project['stage'] = 'new'
            project['status'] = 'pending'
            project['files'] = {}
            self.project_manager.save_project(project)
            print(f"  ✓ Reset project stage to 'new'")

        print(f"✅ Deleted {deleted} items, project reset to fresh state")
        return True

    def reset_workspace_to_empty(self, confirm: bool = False):
        """Complete reset - delete everything in active workspace"""
        if not confirm:
            print("⚠️  WARNING: This will DELETE EVERYTHING in the active workspace!")
            print("   - All projects")
            print("   - All topics")
            print("   - All clusters")
            response = input("Type 'RESET WORKSPACE' to confirm: ")
            if response != "RESET WORKSPACE":
                print("❌ Cancelled")
                return False

        print("\n🧹 Starting complete workspace reset...\n")

        # Delete in reverse dependency order
        self.delete_all_projects(confirm=True)
        self.delete_all_topics(confirm=True)
        self.delete_all_clusters(confirm=True)

        print("\n✅ Workspace reset complete - fresh start!")
        return True

    def list_projects_with_issues(self):
        """List projects that might have generation issues"""
        projects = self.project_manager.list_projects()

        print("\n📊 Project Status Report:")
        print("="*60)

        for project in projects:
            project_id = project['id']
            project_dir = self.project_manager.get_project_dir(project_id)

            has_research = (project_dir / 'research.md').exists()
            has_script = (project_dir / 'script.md').exists()
            has_sidebar = (project_dir / 'sidebar.html').exists()
            has_presentation = (project_dir / 'presentation.html').exists()
            has_metadata = (project_dir / 'metadata.json').exists()

            stage = project.get('stage', 'unknown')

            # Detect issues
            issues = []
            if not has_research and stage not in ['new', 'pending']:
                issues.append("Missing research")
            if not has_script and stage in ['script_complete', 'html_complete', 'ready_to_film']:
                issues.append("Missing script")
            if not has_sidebar and stage in ['html_complete', 'ready_to_film']:
                issues.append("Missing sidebar")
            if not has_presentation and stage in ['html_complete', 'ready_to_film']:
                issues.append("Missing presentation")

            status_icon = "✅" if not issues else "⚠️"
            print(f"\n{status_icon} {project_id}")
            print(f"   Stage: {stage}")
            print(f"   Research: {'✓' if has_research else '✗'}")
            print(f"   Script: {'✓' if has_script else '✗'}")
            print(f"   Sidebar: {'✓' if has_sidebar else '✗'}")
            print(f"   Presentation: {'✓' if has_presentation else '✗'}")
            print(f"   Metadata: {'✓' if has_metadata else '✗'}")

            if issues:
                print(f"   🔴 Issues: {', '.join(issues)}")

        print("\n" + "="*60)


def main():
    """Interactive cleanup menu"""
    cleanup = Cleanup()

    print("\n" + "="*60)
    print("🧹 CLEANUP & RESET TOOL")
    print("="*60)

    active_workspace = cleanup.workspace_manager.get_active_workspace()
    print(f"\n📂 Active Workspace: {active_workspace}")

    while True:
        print("\n" + "="*60)
        print("OPTIONS:")
        print("="*60)
        print("1. List projects with status")
        print("2. Delete generated files from ONE project (keeps project)")
        print("3. Delete ALL projects")
        print("4. Delete ALL topics")
        print("5. Delete ALL clusters")
        print("6. RESET WORKSPACE (delete everything)")
        print("0. Exit")
        print("="*60)

        choice = input("\nEnter choice (0-6): ").strip()

        if choice == "0":
            print("\n👋 Goodbye!")
            break

        elif choice == "1":
            cleanup.list_projects_with_issues()

        elif choice == "2":
            projects = cleanup.project_manager.list_projects()
            if not projects:
                print("\n❌ No projects found")
                continue

            print("\n📋 Available projects:")
            for i, project in enumerate(projects, 1):
                print(f"{i}. {project['id']}")

            try:
                idx = int(input("\nEnter project number: ")) - 1
                if 0 <= idx < len(projects):
                    project_id = projects[idx]['id']
                    cleanup.delete_project_generated_files(project_id)
                else:
                    print("❌ Invalid project number")
            except ValueError:
                print("❌ Invalid input")

        elif choice == "3":
            cleanup.delete_all_projects()

        elif choice == "4":
            cleanup.delete_all_topics()

        elif choice == "5":
            cleanup.delete_all_clusters()

        elif choice == "6":
            cleanup.reset_workspace_to_empty()

        else:
            print("❌ Invalid choice")


if __name__ == '__main__':
    main()
