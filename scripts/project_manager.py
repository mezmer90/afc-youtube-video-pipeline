"""
Project Manager for YouTube Video Pipeline Engine
Handles CRUD operations for video projects
"""

from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime

from scripts.config import (
    PROJECTS_DIR, PROJECTS_ARCHIVED_DIR, PROJECT_REGISTRY_PATH,
    get_workspace_projects_dir, get_workspace_project_registry_path, get_active_workspace_id
)
from scripts.utils import slugify, get_date, read_json, write_json, ensure_directory, validate_file_structure


class ProjectManager:
    """
    Manages video projects - create, read, update, delete, archive.
    Now workspace-aware for multi-brand support.
    """

    def __init__(self, workspace_id: str = None):
        """
        Initialize project manager for a workspace.

        Args:
            workspace_id: Workspace ID (uses active workspace if None)
        """
        self.workspace_id = workspace_id or get_active_workspace_id()

        # Get workspace-specific paths
        self.projects_dir = get_workspace_projects_dir(self.workspace_id)
        self.archived_dir = self.projects_dir / '_archived'
        self.registry_path = get_workspace_project_registry_path(self.workspace_id)

        # Ensure directories exist
        ensure_directory(self.projects_dir)
        ensure_directory(self.archived_dir)

        # Load or create registry
        self._ensure_registry_exists()

    def _ensure_registry_exists(self):
        """Ensure project registry file exists"""
        if not self.registry_path.exists():
            default_registry = {
                "version": "1.0",
                "last_updated": get_date(),
                "projects": []
            }
            write_json(self.registry_path, default_registry)
            print(f"[OK] Created project registry: {self.registry_path}")

    def _load_registry(self) -> Dict[str, Any]:
        """Load project registry"""
        return read_json(self.registry_path, default={
            "version": "1.0",
            "last_updated": get_date(),
            "projects": []
        })

    def _save_registry(self, registry: Dict[str, Any]) -> bool:
        """Save project registry"""
        registry['last_updated'] = get_date()
        return write_json(self.registry_path, registry)

    def create_project(
        self,
        title: str,
        video_type: str = "tutorial",
        priority: str = "MEDIUM",
        cluster_name: Optional[str] = None,
        estimated_duration: str = "15-20 minutes",
        requires_presentation: bool = True,
        keywords: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Create a new video project.

        Args:
            title: Project title (e.g., "Sora AI Complete Guide")
            video_type: Type of video (tutorial, review, comparison, listicle)
            priority: Priority level (HIGH, MEDIUM, LOW)
            cluster_name: Source cluster name (if created from cluster)
            estimated_duration: Target video duration
            requires_presentation: Whether presentation HTML is needed
            keywords: List of related keywords

        Returns:
            Project data dict

        Example:
            >>> pm = ProjectManager()
            >>> project = pm.create_project(
            ...     title="Sora AI Complete Guide",
            ...     video_type="tutorial",
            ...     priority="HIGH"
            ... )
        """
        # Generate unique project ID
        slug = slugify(title)
        project_id = f"{slug}-v1"

        # Check if project already exists
        existing_project = self.get_project(project_id)
        if existing_project:
            # Auto-increment version
            version = 1
            while self.get_project(f"{slug}-v{version}"):
                version += 1
            project_id = f"{slug}-v{version}"

        # Create project directory
        project_dir = self.projects_dir / project_id
        project_dir.mkdir(parents=True, exist_ok=True)

        # Create subdirectories
        (project_dir / 'screenshots').mkdir(exist_ok=True)
        (project_dir / 'assets').mkdir(exist_ok=True)
        (project_dir / 'backups').mkdir(exist_ok=True)

        # Create project metadata
        project_data = {
            "id": project_id,
            "slug": slug,
            "title": title,
            "cluster_name": cluster_name or title,
            "status": "created",
            "stage": "initialized",
            "created_date": get_date(),
            "last_modified": get_date(),
            "estimated_duration": estimated_duration,
            "video_type": video_type,
            "priority": priority,
            "requires_presentation": requires_presentation,
            "version": int(project_id.split('-v')[-1]),
            "keywords": keywords or [],
            "files": {
                "research": None,
                "script": None,
                "sidebar_html": None,
                "presentation_html": None,
                "metadata": None
            },
            "dependencies": {
                "research_hash": None,
                "script_outdated": False,
                "html_outdated": False
            }
        }

        # Save project config
        config_path = project_dir / 'config.json'
        write_json(config_path, project_data)

        # Add to registry
        registry = self._load_registry()
        registry['projects'].append({
            "id": project_id,
            "title": title,
            "status": "created",
            "created_date": get_date(),
            "priority": priority
        })
        self._save_registry(registry)

        print(f"[OK] Created project: {project_id}")
        print(f"     Directory: {project_dir}")
        print(f"     Type: {video_type} | Priority: {priority}")

        return project_data

    def get_project_dir(self, project_id: str) -> Path:
        """
        Get the workspace-aware directory path for a project.

        Args:
            project_id: Project ID (e.g., "sora-ai-guide-v1")

        Returns:
            Path object for the project directory
        """
        return self.projects_dir / project_id

    def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        """
        Load project data by ID.

        Args:
            project_id: Project ID (e.g., "sora-ai-guide-v1")

        Returns:
            Project data dict, or None if not found
        """
        project_dir = self.projects_dir / project_id
        config_path = project_dir / 'config.json'

        if not config_path.exists():
            return None

        return read_json(config_path)

    def save_project(self, project_data: Dict[str, Any]) -> bool:
        """
        Save project data.

        Args:
            project_data: Project data dict

        Returns:
            bool: True if successful
        """
        project_id = project_data['id']
        project_dir = self.projects_dir / project_id
        config_path = project_dir / 'config.json'

        # Update last_modified
        project_data['last_modified'] = get_date()

        # Save config
        success = write_json(config_path, project_data)

        if success:
            # Update registry
            registry = self._load_registry()
            for project in registry['projects']:
                if project['id'] == project_id:
                    project['title'] = project_data['title']
                    project['status'] = project_data['status']
                    break
            self._save_registry(registry)

        return success

    def list_projects(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        video_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        List all projects with optional filters.

        Args:
            status: Filter by status (created, research, script, ready, completed, archived)
            priority: Filter by priority (HIGH, MEDIUM, LOW)
            video_type: Filter by video type (tutorial, review, comparison, listicle)

        Returns:
            List of project data dicts

        Example:
            >>> pm = ProjectManager()
            >>> high_priority = pm.list_projects(priority="HIGH")
            >>> in_progress = pm.list_projects(status="research")
        """
        registry = self._load_registry()
        projects = []

        for entry in registry['projects']:
            project_id = entry['id']
            project_data = self.get_project(project_id)

            if not project_data:
                continue

            # Apply filters
            if status and project_data.get('status') != status:
                continue
            if priority and project_data.get('priority') != priority:
                continue
            if video_type and project_data.get('video_type') != video_type:
                continue

            projects.append(project_data)

        return projects

    def update_project_status(self, project_id: str, status: str, stage: Optional[str] = None) -> bool:
        """
        Update project status and stage.

        Args:
            project_id: Project ID
            status: New status (created, research, script, html, ready, filmed, published)
            stage: New stage (initialized, researching, scripting, generating_html, ready_to_film)

        Returns:
            bool: True if successful
        """
        project_data = self.get_project(project_id)
        if not project_data:
            print(f"[ERROR] Project not found: {project_id}")
            return False

        project_data['status'] = status
        if stage:
            project_data['stage'] = stage

        return self.save_project(project_data)

    def archive_project(self, project_id: str, reason: str = "Project archived") -> bool:
        """
        Archive a project (soft delete).

        Args:
            project_id: Project ID
            reason: Reason for archiving

        Returns:
            bool: True if successful
        """
        project_dir = self.projects_dir / project_id
        archived_dir = self.archived_dir / project_id

        if not project_dir.exists():
            print(f"[ERROR] Project not found: {project_id}")
            return False

        try:
            # Update project status
            project_data = self.get_project(project_id)
            if project_data:
                project_data['status'] = 'archived'
                project_data['archived_date'] = get_date()
                project_data['archived_reason'] = reason
                self.save_project(project_data)

            # Move to archived directory
            import shutil
            shutil.move(str(project_dir), str(archived_dir))

            # Update registry
            registry = self._load_registry()
            for project in registry['projects']:
                if project['id'] == project_id:
                    project['status'] = 'archived'
                    break
            self._save_registry(registry)

            print(f"[OK] Archived project: {project_id}")
            print(f"     Moved to: {archived_dir}")
            print(f"     Reason: {reason}")

            return True

        except Exception as e:
            print(f"[ERROR] Failed to archive project {project_id}: {e}")
            return False

    def restore_project(self, project_id: str) -> bool:
        """
        Restore an archived project.

        Args:
            project_id: Project ID

        Returns:
            bool: True if successful
        """
        archived_dir = self.archived_dir / project_id
        project_dir = self.projects_dir / project_id

        if not archived_dir.exists():
            print(f"[ERROR] Archived project not found: {project_id}")
            return False

        try:
            import shutil
            shutil.move(str(archived_dir), str(project_dir))

            # Update status
            project_data = self.get_project(project_id)
            if project_data:
                project_data['status'] = 'created'
                if 'archived_date' in project_data:
                    del project_data['archived_date']
                if 'archived_reason' in project_data:
                    del project_data['archived_reason']
                self.save_project(project_data)

            # Update registry
            registry = self._load_registry()
            for project in registry['projects']:
                if project['id'] == project_id:
                    project['status'] = 'created'
                    break
            self._save_registry(registry)

            print(f"[OK] Restored project: {project_id}")
            return True

        except Exception as e:
            print(f"[ERROR] Failed to restore project {project_id}: {e}")
            return False

    def delete_project_permanent(self, project_id: str) -> bool:
        """
        Permanently delete a project (use with caution!).

        Args:
            project_id: Project ID

        Returns:
            bool: True if successful
        """
        # Check both active and archived directories
        project_dir = self.projects_dir / project_id
        archived_dir = self.archived_dir / project_id

        target_dir = project_dir if project_dir.exists() else archived_dir

        if not target_dir.exists():
            print(f"[ERROR] Project not found: {project_id}")
            return False

        try:
            import shutil
            shutil.rmtree(target_dir)

            # Remove from registry
            registry = self._load_registry()
            registry['projects'] = [p for p in registry['projects'] if p['id'] != project_id]
            self._save_registry(registry)

            print(f"[WARNING] Permanently deleted project: {project_id}")
            return True

        except Exception as e:
            print(f"[ERROR] Failed to delete project {project_id}: {e}")
            return False

    def get_project_stats(self) -> Dict[str, Any]:
        """
        Get overall project statistics.

        Returns:
            Dict with project counts by status, priority, etc.
        """
        registry = self._load_registry()
        all_projects = [self.get_project(p['id']) for p in registry['projects']]
        all_projects = [p for p in all_projects if p]  # Filter None

        stats = {
            'total_projects': len(all_projects),
            'by_status': {},
            'by_priority': {},
            'by_video_type': {},
            'archived_count': 0
        }

        for project in all_projects:
            # Count by status
            status = project.get('status', 'unknown')
            stats['by_status'][status] = stats['by_status'].get(status, 0) + 1

            # Count by priority
            priority = project.get('priority', 'MEDIUM')
            stats['by_priority'][priority] = stats['by_priority'].get(priority, 0) + 1

            # Count by video type
            vtype = project.get('video_type', 'tutorial')
            stats['by_video_type'][vtype] = stats['by_video_type'].get(vtype, 0) + 1

            # Count archived
            if status == 'archived':
                stats['archived_count'] += 1

        return stats

    def print_project_stats(self):
        """Print project statistics to console"""
        stats = self.get_project_stats()

        print("\n" + "="*60)
        print("Project Statistics")
        print("="*60)
        print(f"Total Projects: {stats['total_projects']}")
        print("")

        print("By Status:")
        for status, count in stats['by_status'].items():
            print(f"  {status}: {count}")
        print("")

        print("By Priority:")
        for priority, count in stats['by_priority'].items():
            print(f"  {priority}: {count}")
        print("")

        print("By Video Type:")
        for vtype, count in stats['by_video_type'].items():
            print(f"  {vtype}: {count}")

        print("="*60 + "\n")


# Test project manager
if __name__ == '__main__':
    print("Testing Project Manager...\n")

    pm = ProjectManager()

    # Create test project
    print("Test 1: Create project")
    project = pm.create_project(
        title="Sora AI Complete Guide",
        video_type="tutorial",
        priority="HIGH",
        keywords=["sora ai", "ai video", "text to video"]
    )
    print(f"Created: {project['id']}\n")

    # Load project
    print("Test 2: Load project")
    loaded = pm.get_project(project['id'])
    print(f"Loaded: {loaded['title']}\n")

    # List projects
    print("Test 3: List all projects")
    all_projects = pm.list_projects()
    print(f"Total projects: {len(all_projects)}\n")

    # Update status
    print("Test 4: Update status")
    pm.update_project_status(project['id'], "research", "researching")
    updated = pm.get_project(project['id'])
    print(f"Status: {updated['status']} | Stage: {updated['stage']}\n")

    # Print stats
    print("Test 5: Project statistics")
    pm.print_project_stats()

    print("[OK] Project manager test successful!")
