"""
Migration script to add created_at timestamps to existing clusters
"""

import json
from pathlib import Path
from datetime import datetime

def add_timestamps_to_workspace(workspace_path: Path):
    """Add timestamps to clusters in a specific workspace"""
    clusters_file = workspace_path / 'clusters.json'

    if not clusters_file.exists():
        print(f"[SKIP] No clusters file found in {workspace_path.name}")
        return

    try:
        # Read clusters
        with open(clusters_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Handle both array and object format
        if isinstance(data, dict) and 'clusters' in data:
            clusters = data['clusters']
        elif isinstance(data, list):
            clusters = data
        else:
            print(f"[ERROR] Invalid clusters format in {workspace_path.name}")
            return

        # Add timestamps to clusters without one
        updated_count = 0
        for cluster in clusters:
            if 'created_at' not in cluster:
                # Use a past date for existing clusters
                cluster['created_at'] = '2025-01-01T00:00:00Z'
                updated_count += 1

        # Save back
        with open(clusters_file, 'w', encoding='utf-8') as f:
            json.dump({'clusters': clusters}, f, indent=2, ensure_ascii=False)

        print(f"[OK] Updated {updated_count}/{len(clusters)} clusters in {workspace_path.name}")

    except Exception as e:
        print(f"[ERROR] Failed to update {workspace_path.name}: {e}")


def main():
    """Main migration function"""
    print("="*60)
    print("Adding created_at timestamps to existing clusters")
    print("="*60 + "\n")

    # Get workspaces directory
    workspaces_dir = Path(__file__).parent.parent / 'workspaces'

    if not workspaces_dir.exists():
        print("[ERROR] Workspaces directory not found")
        return

    # Process each workspace
    for workspace_path in workspaces_dir.iterdir():
        if workspace_path.is_dir():
            add_timestamps_to_workspace(workspace_path)

    print("\n" + "="*60)
    print("[OK] Migration complete!")
    print("="*60)


if __name__ == '__main__':
    main()
