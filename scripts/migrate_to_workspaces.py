"""
Migration Script: Move existing data to workspaces structure
"""

import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
WORKSPACES_DIR = BASE_DIR / 'workspaces'
DEFAULT_WORKSPACE = WORKSPACES_DIR / 'default'

print("="*60)
print("Migrating existing data to workspaces structure")
print("="*60)

# 1. Migrate projects
projects_src = BASE_DIR / 'projects'
projects_dst = DEFAULT_WORKSPACE / 'projects'

if projects_src.exists() and projects_src != projects_dst:
    print(f"\n[MIGRATE] Projects from {projects_src} to {projects_dst}")

    # Remove default empty directory if it exists
    if projects_dst.exists():
        for item in projects_dst.iterdir():
            if item.name != '_archived':
                if item.is_dir():
                    shutil.rmtree(item)
                else:
                    item.unlink()

    # Copy all projects
    if projects_src.is_dir():
        for item in projects_src.iterdir():
            dst_item = projects_dst / item.name
            if item.is_dir():
                if dst_item.exists():
                    shutil.rmtree(dst_item)
                shutil.copytree(item, dst_item)
                print(f"  [OK] Copied directory: {item.name}")
            else:
                shutil.copy2(item, dst_item)
                print(f"  [OK] Copied file: {item.name}")
else:
    print(f"\n[SKIP] No projects directory to migrate")

# 2. Migrate clusters
clusters_src = BASE_DIR / 'keyword-research' / 'clusters.json'
clusters_dst = DEFAULT_WORKSPACE / 'clusters.json'

if clusters_src.exists():
    print(f"\n[MIGRATE] Clusters from {clusters_src} to {clusters_dst}")
    shutil.copy2(clusters_src, clusters_dst)
    print(f"  [OK] Copied clusters.json")
else:
    print(f"\n[SKIP] No clusters.json to migrate")

# 3. Migrate topics
topics_src = BASE_DIR / 'topics-registry.json'
topics_dst = DEFAULT_WORKSPACE / 'topics-registry.json'

if topics_src.exists():
    print(f"\n[MIGRATE] Topics from {topics_src} to {topics_dst}")
    shutil.copy2(topics_src, topics_dst)
    print(f"  [OK] Copied topics-registry.json")
else:
    print(f"\n[SKIP] No topics-registry.json to migrate")

# 4. Migrate config
config_src = BASE_DIR / 'config'
config_dst = DEFAULT_WORKSPACE / 'config'

if config_src.exists() and config_src != config_dst:
    print(f"\n[MIGRATE] Config from {config_src} to {config_dst}")

    # Copy all config files
    for item in config_src.iterdir():
        if item.is_file():
            shutil.copy2(item, config_dst / item.name)
            print(f"  [OK] Copied {item.name}")
else:
    print(f"\n[SKIP] No config directory to migrate")

# 5. Migrate project registry if it exists
registry_src = BASE_DIR / 'projects' / 'project-registry.json'
registry_dst = DEFAULT_WORKSPACE / 'project-registry.json'

if registry_src.exists():
    print(f"\n[MIGRATE] Project registry from {registry_src} to {registry_dst}")
    shutil.copy2(registry_src, registry_dst)
    print(f"  ✓ Copied project-registry.json")
else:
    print(f"\n[SKIP] No project-registry.json to migrate")

print("\n" + "="*60)
print("[OK] Migration complete!")
print("="*60)
print("\nOld data locations preserved. You can safely delete them after verifying:")
print(f"  - {BASE_DIR / 'projects'}")
print(f"  - {BASE_DIR / 'keyword-research' / 'clusters.json'}")
print(f"  - {BASE_DIR / 'topics-registry.json'}")
print(f"  - {BASE_DIR / 'config'}")
print("\n" + "="*60)
