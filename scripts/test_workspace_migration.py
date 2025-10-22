"""
Test workspace migration and data integrity
"""

from scripts.workspace_manager import WorkspaceManager
from scripts.project_manager import ProjectManager
from scripts.topics_manager import TopicsManager
from scripts.cluster_manager import ClusterManager

print("="*60)
print("Testing Workspace Migration and Data Integrity")
print("="*60)

# Initialize workspace manager
wm = WorkspaceManager()
wm.set_active_workspace('default')

# Test ProjectManager
print("\n[TEST] ProjectManager with default workspace")
pm = ProjectManager()
projects = pm.list_projects()
print(f"  Workspace: {pm.workspace_id}")
print(f"  Projects found: {len(projects)}")
for p in projects:
    pid = p.get('project_id', p.get('id', 'unknown'))
    print(f"    - {p.get('title', 'Untitled')} ({pid}) - Status: {p.get('status', 'unknown')}")

# Test TopicsManager
print("\n[TEST] TopicsManager with default workspace")
tm = TopicsManager()
topics = tm.get_all_topics()
print(f"  Workspace: {tm.workspace_id}")
print(f"  Topics found: {len(topics)}")
for t in topics[:5]:
    print(f"    - {t.get('title', 'Untitled')} [{t.get('status', 'unknown')}]")

# Test ClusterManager
print("\n[TEST] ClusterManager with default workspace")
cm = ClusterManager()
clusters = cm.get_all_clusters()
print(f"  Workspace: {cm.workspace_id}")
print(f"  Clusters found: {len(clusters)}")
for c in clusters[:5]:
    print(f"    - {c.get('cluster_name', 'Unnamed')} ({c.get('keyword_count', 0)} keywords)")

# Test workspace statistics
print("\n[TEST] Workspace statistics")
stats = wm.get_statistics('default')
print(f"  Projects: {stats['projects']}")
print(f"  Clusters: {stats['clusters']}")
print(f"  Topics: {stats['topics']['total']}")
print(f"    - Pending: {stats['topics']['by_status']['pending']}")
print(f"    - Approved: {stats['topics']['by_status']['approved']}")
print(f"    - Archived: {stats['topics']['by_status']['archived']}")

# Test switching to test-brand workspace
print("\n[TEST] Switching to test-brand workspace")
wm.set_active_workspace('test-brand')
pm_test = ProjectManager()
tm_test = TopicsManager()
cm_test = ClusterManager()
print(f"  ProjectManager workspace: {pm_test.workspace_id}")
print(f"  TopicsManager workspace: {tm_test.workspace_id}")
print(f"  ClusterManager workspace: {cm_test.workspace_id}")
print(f"  Projects in test-brand: {len(pm_test.list_projects())}")
print(f"  Topics in test-brand: {len(tm_test.get_all_topics())}")
print(f"  Clusters in test-brand: {len(cm_test.get_all_clusters())}")

# Test workspace export/import
print("\n[TEST] Workspace export")
export_data = wm.export_workspace('default')
if export_data:
    print(f"  Export successful")
    print(f"  Exported {len(export_data.get('project_registry', {}).get('projects', []))} projects")
    print(f"  Exported {len(export_data.get('topics', {}).get('topics', []))} topics")
    print(f"  Exported {len(export_data.get('clusters', {}).get('clusters', []))} clusters")
else:
    print(f"  Export failed")

print("\n" + "="*60)
print("[OK] All workspace tests completed!")
print("="*60)
