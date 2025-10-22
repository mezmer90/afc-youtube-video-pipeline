# Cleanup & Reset Guide

## Overview

The cleanup tool helps you safely delete generated files, reset projects, or start fresh when testing or troubleshooting.

## Quick Start

**Windows:** Double-click `cleanup-tool.bat`

**Manual:** Run `python cleanup.py`

---

## Options Available

### 1. List Projects with Status
Shows all projects and their current state:
- ✅ Green = All files present
- ⚠️ Yellow = Missing files or stage mismatch

Example output:
```
✅ sora-ai-complete-guide-v1
   Stage: html_complete
   Research: ✓
   Script: ✓
   Sidebar: ✓
   Presentation: ✓
   Metadata: ✓

⚠️ test-project-v1
   Stage: html_complete
   Research: ✓
   Script: ✓
   Sidebar: ✗
   Presentation: ✗
   🔴 Issues: Missing sidebar, Missing presentation
```

### 2. Delete Generated Files from ONE Project
**What it does:**
- Deletes all generated files (research, script, HTML, metadata, prerequisites, screenshots)
- Keeps the project config file
- Resets project stage to "new"

**Safe for:**
- Regenerating files for a single project
- Testing generation pipeline on one project
- Fixing corrupted files

**Files deleted:**
- research.md
- script.md
- sidebar.html
- presentation.html
- metadata.json
- prerequisites.json
- html_generation_result.json
- locked_sections.json
- screenshots/ folder

### 3. Delete ALL Projects
**⚠️ WARNING: Permanent deletion**

Deletes all projects in the active workspace.

**Confirmation required:** Type `DELETE ALL PROJECTS`

### 4. Delete ALL Topics
**⚠️ WARNING: Permanent deletion**

Deletes all video topics in the active workspace.

**Confirmation required:** Type `DELETE ALL TOPICS`

### 5. Delete ALL Clusters
**⚠️ WARNING: Permanent deletion**

Deletes all keyword clusters in the active workspace.

**Confirmation required:** Type `DELETE ALL CLUSTERS`

### 6. RESET WORKSPACE (Delete Everything)
**⚠️ DANGER: Complete reset**

Deletes EVERYTHING in the active workspace:
- All projects
- All topics
- All clusters

Gives you a completely fresh start.

**Confirmation required:** Type `RESET WORKSPACE`

---

## Common Use Cases

### Troubleshooting HTML Generation

If HTML generation fails:

1. Run `cleanup-tool.bat`
2. Choose option **2** (Delete generated files from ONE project)
3. Select the problem project
4. Try generating again - you'll get fresh logs

### Starting Fresh for Testing

If you want to test the full pipeline:

1. Run `cleanup-tool.bat`
2. Choose option **6** (RESET WORKSPACE)
3. Type `RESET WORKSPACE` to confirm
4. Generate fresh clusters → topics → projects

### Fixing Broken Projects

If projects are stuck in wrong stage:

1. Run `cleanup-tool.bat`
2. Choose option **1** to see which projects have issues
3. Choose option **2** to reset problem projects
4. Regenerate files from fresh state

---

## Safety Features

✅ **Confirmation Required** - All destructive actions require typed confirmation

✅ **Backups** - HTML generator automatically backs up files before overwriting

✅ **Workspace Isolation** - Only affects active workspace, other workspaces untouched

✅ **Config Preserved** - Project config files kept when deleting generated files

---

## Error Logging

When generation fails, you'll see detailed logs like:

```
[HTML API] Starting HTML generation for project: test-project-v1
[HTML API] ✓ Project found: Test Project
[HTML API] ✓ Script file exists: workspaces/default/projects/test-project-v1/script.md
[HTML API] ✓ Script size: 15,234 bytes

[SIDEBAR] Step 1/7: Loading project data...
[SIDEBAR] ✓ Project loaded: Test Project
[SIDEBAR] Step 2/7: Checking for script file...
[SIDEBAR] ✓ Script file found
[SIDEBAR] Step 3/7: Reading script content...
[SIDEBAR] ✓ Script loaded: 15234 characters
[SIDEBAR] Step 4/7: Parsing script sections...
[ERROR] No sections found in script. Script may be malformed.
[ERROR] Expected format: ## [00:00] SECTION NAME
```

**Copy and paste these logs when reporting issues!**

---

## Tips

1. **Always check status first** - Use option 1 before deleting

2. **Single project cleanup** - Use option 2 for targeted fixes (safer than deleting all)

3. **Test with one project** - Don't delete everything to test HTML generation

4. **Save your work** - Export workspace before major cleanup if unsure

5. **Check console logs** - Detailed error messages help diagnose issues

---

## Workspaces

The cleanup tool only affects the **active workspace**.

To see active workspace:
```
Active Workspace: default
```

To change workspace, use the workspace switcher in the web UI.

---

## What's NOT Deleted

When you delete generated files (option 2):
- ✅ Project config.json (preserved)
- ✅ Workspace settings (preserved)
- ✅ Other workspaces (untouched)
- ✅ Backups folder (preserved)

---

## Need Help?

If cleanup tool isn't working:
1. Check console for error messages
2. Make sure server is NOT running
3. Verify you have write permissions
4. Check workspace path exists

For corrupted data:
1. Use cleanup tool to reset
2. Check backups folder for restore points
3. Re-import from workspace export if needed
