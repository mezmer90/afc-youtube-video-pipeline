"""
Workspace Manager for YouTube Video Pipeline Engine
Manages multiple workspaces for different brands/channels

Author: Claude Code
Created: October 9, 2025
"""

import json
import shutil
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

from scripts.utils import read_json, write_json, slugify


class WorkspaceManager:
    """
    Manages workspaces for multi-brand YouTube content production.

    Each workspace has:
    - Isolated projects, clusters, topics
    - Independent API configuration
    - Separate channel preset
    - Workspace-specific exclusions
    """

    def __init__(self, base_dir: Optional[Path] = None):
        """Initialize workspace manager"""
        if base_dir is None:
            from scripts.config import BASE_DIR
            base_dir = BASE_DIR

        self.base_dir = Path(base_dir)
        self.workspaces_dir = self.base_dir / 'workspaces'
        self.registry_path = self.workspaces_dir / 'workspace-registry.json'

        # Ensure workspaces directory exists
        self.workspaces_dir.mkdir(parents=True, exist_ok=True)

        # Initialize registry if it doesn't exist
        if not self.registry_path.exists():
            self._create_default_registry()

        print("[OK] Workspace manager initialized")

    def _create_default_registry(self):
        """Create default workspace registry"""
        default_registry = {
            'version': '1.0',
            'active_workspace': 'default',
            'workspaces': [
                {
                    'id': 'default',
                    'name': 'Default Workspace',
                    'description': 'Primary workspace for AI Freedom Club',
                    'created_at': datetime.now().isoformat(),
                    'color': '#00d4ff',  # Cyan
                    'icon': '🎬'
                }
            ]
        }
        write_json(self.registry_path, default_registry)

        # Create default workspace directories
        self._create_workspace_structure('default')

        print("[OK] Created default workspace registry")

    def _create_workspace_structure(self, workspace_id: str):
        """Create directory structure for a workspace"""
        workspace_dir = self.workspaces_dir / workspace_id

        # Create directories
        (workspace_dir / 'projects').mkdir(parents=True, exist_ok=True)
        (workspace_dir / 'projects' / '_archived').mkdir(parents=True, exist_ok=True)
        (workspace_dir / 'config').mkdir(parents=True, exist_ok=True)

        # Create empty data files
        if not (workspace_dir / 'clusters.json').exists():
            write_json(workspace_dir / 'clusters.json', {'clusters': []})

        if not (workspace_dir / 'topics-registry.json').exists():
            write_json(workspace_dir / 'topics-registry.json', {'topics': []})

        if not (workspace_dir / 'project-registry.json').exists():
            write_json(workspace_dir / 'project-registry.json', {
                'version': '1.0',
                'last_updated': '',
                'projects': []
            })

        # Create config files
        config_dir = workspace_dir / 'config'

        if not (config_dir / 'openrouter-config.json').exists():
            write_json(config_dir / 'openrouter-config.json', {
                'version': '1.0',
                'api': {
                    'provider': 'openrouter',
                    'base_url': 'https://openrouter.ai/api/v1',
                    'api_key': '',
                    'model': 'anthropic/claude-sonnet-4.5',
                    'max_tokens': 4000,
                    'temperature': 0.7
                },
                'rate_limiting': {
                    'requests_per_minute': 10,
                    'retry_attempts': 3,
                    'retry_delay_seconds': 2
                }
            })

        if not (config_dir / 'channel-preset.json').exists():
            write_json(config_dir / 'channel-preset.json', {
                'channel': {
                    'name': 'AI Freedom Club',
                    'tagline': 'AI Tools & Automation',
                    'standard_tags': ['AI', 'Artificial Intelligence', 'Technology'],
                    'affiliate_links': {}
                }
            })

        if not (config_dir / 'exclusions.json').exists():
            write_json(config_dir / 'exclusions.json', {
                'global_exclusions': {
                    'tools': [],
                    'topics': [],
                    'keywords': []
                },
                'project_specific': {}
            })

        print(f"[OK] Created workspace structure: {workspace_id}")

    def get_registry(self) -> Dict[str, Any]:
        """Get workspace registry"""
        return read_json(self.registry_path, default={
            'version': '1.0',
            'active_workspace': 'default',
            'workspaces': []
        })

    def get_all_workspaces(self) -> List[Dict[str, Any]]:
        """Get all workspaces"""
        registry = self.get_registry()
        return registry.get('workspaces', [])

    def get_workspace(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific workspace by ID"""
        workspaces = self.get_all_workspaces()
        for workspace in workspaces:
            if workspace.get('id') == workspace_id:
                return workspace
        return None

    def get_active_workspace(self) -> str:
        """
        Get currently active workspace ID with validation.

        If the active workspace no longer exists, falls back to 'default'
        and updates the registry.

        Returns:
            str: Active workspace ID
        """
        registry = self.get_registry()
        active_id = registry.get('active_workspace', 'default')

        # Validate that active workspace still exists
        workspace = self.get_workspace(active_id)

        if not workspace:
            print(f"[WARNING] Active workspace '{active_id}' no longer exists.")
            print(f"[WARNING] Falling back to 'default' workspace.")

            # Ensure default workspace exists
            if not self.get_workspace('default'):
                print("[ERROR] Default workspace missing! Creating it now...")
                self._create_workspace_structure('default')
                # Add to registry if not present
                workspaces = registry.get('workspaces', [])
                if not any(w.get('id') == 'default' for w in workspaces):
                    workspaces.append({
                        'id': 'default',
                        'name': 'Default Workspace',
                        'description': 'Primary workspace for AI Freedom Club',
                        'created_at': datetime.now().isoformat(),
                        'color': '#00d4ff',
                        'icon': '🎬'
                    })
                    registry['workspaces'] = workspaces

            # Set default as active
            registry['active_workspace'] = 'default'
            write_json(self.registry_path, registry)
            active_id = 'default'

        return active_id

    def set_active_workspace(self, workspace_id: str) -> bool:
        """Set active workspace"""
        # Verify workspace exists
        if not self.get_workspace(workspace_id):
            print(f"[ERROR] Workspace not found: {workspace_id}")
            return False

        registry = self.get_registry()
        registry['active_workspace'] = workspace_id
        write_json(self.registry_path, registry)

        print(f"[OK] Active workspace set to: {workspace_id}")
        return True

    def create_workspace(
        self,
        name: str,
        description: str = "",
        color: str = "#00d4ff",
        icon: str = "🎬"
    ) -> Dict[str, Any]:
        """
        Create a new workspace

        Args:
            name: Workspace name
            description: Workspace description
            color: Brand color (hex)
            icon: Emoji icon

        Returns:
            Created workspace dict
        """
        registry = self.get_registry()
        workspaces = registry.get('workspaces', [])

        # Generate unique ID
        workspace_id = slugify(name)

        # Check for duplicates
        counter = 1
        original_id = workspace_id
        while any(w.get('id') == workspace_id for w in workspaces):
            workspace_id = f"{original_id}-{counter}"
            counter += 1

        # Create workspace
        workspace = {
            'id': workspace_id,
            'name': name,
            'description': description,
            'created_at': datetime.now().isoformat(),
            'color': color,
            'icon': icon
        }

        # Add to registry
        workspaces.append(workspace)
        registry['workspaces'] = workspaces
        write_json(self.registry_path, registry)

        # Create workspace structure
        self._create_workspace_structure(workspace_id)

        print(f"[OK] Workspace created: {workspace_id}")
        return workspace

    def update_workspace(self, workspace_id: str, updates: Dict[str, Any]) -> bool:
        """Update workspace metadata"""
        registry = self.get_registry()
        workspaces = registry.get('workspaces', [])

        for i, workspace in enumerate(workspaces):
            if workspace.get('id') == workspace_id:
                # Don't allow changing ID
                if 'id' in updates:
                    del updates['id']

                # Update fields
                workspace.update(updates)
                workspace['updated_at'] = datetime.now().isoformat()

                # Save
                registry['workspaces'] = workspaces
                write_json(self.registry_path, registry)

                print(f"[OK] Workspace updated: {workspace_id}")
                return True

        print(f"[ERROR] Workspace not found: {workspace_id}")
        return False

    def delete_workspace(self, workspace_id: str, force: bool = False) -> bool:
        """
        Delete a workspace

        Args:
            workspace_id: Workspace ID to delete
            force: If True, deletes even if it's the active workspace

        Returns:
            True if successful
        """
        # Cannot delete default workspace
        if workspace_id == 'default':
            print("[ERROR] Cannot delete default workspace")
            return False

        # Check if active workspace
        if self.get_active_workspace() == workspace_id and not force:
            print("[ERROR] Cannot delete active workspace. Switch to another workspace first.")
            return False

        registry = self.get_registry()
        workspaces = registry.get('workspaces', [])

        # Remove from registry
        filtered_workspaces = [w for w in workspaces if w.get('id') != workspace_id]

        if len(filtered_workspaces) == len(workspaces):
            print(f"[ERROR] Workspace not found: {workspace_id}")
            return False

        registry['workspaces'] = filtered_workspaces

        # If deleted workspace was active, switch to default
        if registry.get('active_workspace') == workspace_id:
            registry['active_workspace'] = 'default'

        write_json(self.registry_path, registry)

        # Archive workspace directory
        workspace_dir = self.workspaces_dir / workspace_id
        if workspace_dir.exists():
            archive_dir = self.workspaces_dir / '_archived' / f"{workspace_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            archive_dir.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(workspace_dir), str(archive_dir))
            print(f"[OK] Workspace archived: {archive_dir}")

        print(f"[OK] Workspace deleted: {workspace_id}")
        return True

    def get_workspace_path(self, workspace_id: str) -> Path:
        """Get path to workspace directory"""
        return self.workspaces_dir / workspace_id

    def get_workspace_config_path(self, workspace_id: str, config_file: str) -> Path:
        """Get path to workspace config file"""
        return self.workspaces_dir / workspace_id / 'config' / config_file

    def export_workspace(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        """Export workspace data for backup/transfer"""
        workspace = self.get_workspace(workspace_id)
        if not workspace:
            return None

        workspace_dir = self.get_workspace_path(workspace_id)

        export_data = {
            'metadata': workspace,
            'exported_at': datetime.now().isoformat(),
            'clusters': read_json(workspace_dir / 'clusters.json', default={'clusters': []}),
            'topics': read_json(workspace_dir / 'topics-registry.json', default={'topics': []}),
            'project_registry': read_json(workspace_dir / 'project-registry.json', default={'projects': []}),
            'config': {
                'openrouter': read_json(workspace_dir / 'config' / 'openrouter-config.json', default={}),
                'channel_preset': read_json(workspace_dir / 'config' / 'channel-preset.json', default={}),
                'exclusions': read_json(workspace_dir / 'config' / 'exclusions.json', default={})
            }
        }

        return export_data

    def import_workspace(self, export_data: Dict[str, Any], new_name: Optional[str] = None) -> Optional[str]:
        """Import workspace from exported data"""
        metadata = export_data.get('metadata', {})

        # Use new name if provided, otherwise use exported name
        name = new_name if new_name else metadata.get('name', 'Imported Workspace')

        # Create workspace
        workspace = self.create_workspace(
            name=name,
            description=metadata.get('description', 'Imported workspace'),
            color=metadata.get('color', '#00d4ff'),
            icon=metadata.get('icon', '🎬')
        )

        workspace_id = workspace['id']
        workspace_dir = self.get_workspace_path(workspace_id)

        # Import data
        if 'clusters' in export_data:
            write_json(workspace_dir / 'clusters.json', export_data['clusters'])

        if 'topics' in export_data:
            write_json(workspace_dir / 'topics-registry.json', export_data['topics'])

        if 'project_registry' in export_data:
            write_json(workspace_dir / 'project-registry.json', export_data['project_registry'])

        if 'config' in export_data:
            config = export_data['config']
            if 'openrouter' in config:
                write_json(workspace_dir / 'config' / 'openrouter-config.json', config['openrouter'])
            if 'channel_preset' in config:
                write_json(workspace_dir / 'config' / 'channel-preset.json', config['channel_preset'])
            if 'exclusions' in config:
                write_json(workspace_dir / 'config' / 'exclusions.json', config['exclusions'])

        print(f"[OK] Workspace imported: {workspace_id}")
        return workspace_id

    def get_statistics(self, workspace_id: str) -> Dict[str, Any]:
        """Get workspace statistics"""
        workspace_dir = self.get_workspace_path(workspace_id)

        # Count projects
        project_registry = read_json(workspace_dir / 'project-registry.json', default={'projects': []})
        projects_count = len(project_registry.get('projects', []))

        # Count clusters
        clusters = read_json(workspace_dir / 'clusters.json', default={'clusters': []})
        clusters_count = len(clusters.get('clusters', []))

        # Count topics
        topics = read_json(workspace_dir / 'topics-registry.json', default={'topics': []})
        topics_data = topics.get('topics', [])
        topics_count = len(topics_data)

        # Count by status
        topics_by_status = {
            'pending': len([t for t in topics_data if t.get('status') == 'pending']),
            'approved': len([t for t in topics_data if t.get('status') == 'approved']),
            'archived': len([t for t in topics_data if t.get('status') == 'archived'])
        }

        return {
            'projects': projects_count,
            'clusters': clusters_count,
            'topics': {
                'total': topics_count,
                'by_status': topics_by_status
            }
        }


# CLI for testing
if __name__ == '__main__':
    print("="*60)
    print("Workspace Manager - Test")
    print("="*60)

    manager = WorkspaceManager()

    # List workspaces
    workspaces = manager.get_all_workspaces()
    print(f"\n[OK] Found {len(workspaces)} workspaces:")
    for ws in workspaces:
        print(f"  {ws['icon']} {ws['name']} ({ws['id']})")
        stats = manager.get_statistics(ws['id'])
        print(f"     Projects: {stats['projects']}, Clusters: {stats['clusters']}, Topics: {stats['topics']['total']}")

    active = manager.get_active_workspace()
    print(f"\n[OK] Active workspace: {active}")

    print("\n" + "="*60)
    print("[OK] Workspace manager test complete!")
    print("="*60)
