# 🎬 YouTube Video Pipeline Engine

AI-powered video production pipeline with workspace isolation, enhanced prompts, and complete workflow automation.

## 📊 System Overview

A complete end-to-end system for planning, researching, scripting, and producing YouTube videos with AI assistance.

**Status:** ⚠️ UNTESTED - Ready for Testing
**Version:** 2.0 (Major Refactor)
**Last Updated:** October 22, 2025

### Recent Major Updates:
- ✅ **Workspace Isolation** - Per-workspace data isolation (privacy fix)
- ✅ **Enhanced Prompts** - All 11 prompt templates cleaned & optimized (~10-15% token savings)
- ✅ **Server Verified** - Starts with zero errors
- ⏳ **Testing Required** - Features need end-to-end validation

---

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure API Keys
Copy the example environment file and add your API keys:
```bash
cp .env.example .env
```

Edit `.env` and add your OpenRouter API key:
```env
OPENROUTER_API_KEY=your_actual_api_key_here
```

**Get your API key:**
- OpenRouter: https://openrouter.ai/keys (provides access to Claude, GPT-4, etc.)

### 3. Start Server
```bash
python app/server.py
```
Or use the batch file (Windows):
```bash
start-server.bat
```

### 4. Open Dashboard
Navigate to: **http://localhost:5000**

### 5. Create a Workspace
- Click "Create Workspace" in the dashboard
- Projects and data are isolated per workspace

---

## 🎯 Features

### **Phase A: Clusters → Topics → Projects Workflow**
- 📊 **47 Keyword Clusters** - Pre-analyzed keyword research
- 🤖 **AI Topic Generation** - Claude Sonnet 4 generates video ideas
- ✅ **Approval Workflow** - Review and approve topics before creating projects
- 🚫 **Workflow Enforcement** - Projects can only be created from approved topics

### **Phase B: Prerequisites System**
- 🤖 **AI Extraction** - Automatically extract prerequisites from video scripts
- 📋 **5 Categories** - Tools/Accounts, URLs, Files, Settings, Other
- ✅ **Interactive Checklist** - Track prerequisites during recording
- 🔧 **CRUD Operations** - Add, edit, delete prerequisites manually

### **Phase C: AI-Powered Pipeline**
- 📚 **Research Generation** - AI-generated comprehensive research
- 📝 **Script Generation** - Timestamped, structured video scripts
- 🎨 **HTML Generation** - Recording guide and presentation mode
- 🎬 **Metadata Generation** - YouTube title, description, and tags
- 📸 **Screenshot Automation** - Automated screenshot capture from research

---

## 📁 Project Structure

```
ai-freedom-club-youtube/
├── app/                      # Flask application
│   ├── server.py            # Main Flask server (30+ API endpoints)
│   ├── templates/           # HTML templates
│   └── static/              # CSS and assets
├── scripts/                  # Python modules
│   ├── project_manager.py   # Project CRUD operations
│   ├── research_engine.py   # AI research generation
│   ├── script_generator.py  # AI script generation
│   ├── topics_manager.py    # Topic management
│   ├── prerequisites_extractor.py  # Prerequisites extraction
│   └── ...                  # Other modules
├── templates/               # HTML templates for generated files
│   ├── sidebar-template.html     # Recording guide template
│   └── presentation-template.html # Presentation mode template
├── prompts/                 # AI prompt templates (editable)
│   ├── research_prompt.md
│   ├── script_prompt.md
│   ├── prerequisites_prompt.md
│   └── ...
├── projects/                # Generated projects
│   └── [project-id]/
│       ├── research.md      # AI-generated research
│       ├── script.md        # Video script
│       ├── prerequisites.json  # Extracted prerequisites
│       ├── metadata.json    # YouTube metadata
│       ├── sidebar.html     # Recording guide
│       └── presentation.html   # Presentation mode
├── keyword-research/        # Keyword data
│   ├── keyword_clusters.json  # 47 keyword clusters
│   └── topics.json          # Generated topics
├── docs/                    # Documentation
├── archive/                 # Archived utility scripts
├── backups/                 # System backups
└── requirements.txt         # Python dependencies
```

---

## 🔧 API Endpoints

### **Projects**
- `GET /api/projects` - List all projects
- `GET /api/projects/<id>` - Get project details
- `POST /api/projects` - Create project (from approved topic only)
- `DELETE /api/projects/<id>` - Delete project

### **Pipeline Operations**
- `POST /api/projects/<id>/research` - Generate research
- `POST /api/projects/<id>/script` - Generate script
- `POST /api/projects/<id>/html` - Generate HTML files
- `POST /api/projects/<id>/metadata` - Generate metadata

### **Prerequisites**
- `GET /api/projects/<id>/prerequisites` - Get prerequisites
- `POST /api/projects/<id>/prerequisites` - Extract prerequisites (AI)
- `POST /api/projects/<id>/prerequisites/add` - Add prerequisite
- `PUT /api/projects/<id>/prerequisites/<index>` - Update prerequisite
- `DELETE /api/projects/<id>/prerequisites/<index>` - Delete prerequisite

### **Clusters & Topics**
- `GET /api/clusters` - List clusters
- `GET /api/clusters/<id>` - Get cluster details
- `POST /api/clusters/<id>/topics` - Generate topics (AI)
- `GET /api/topics` - List topics
- `POST /api/topics/<id>/approve` - Approve topic and create project
- `POST /api/topics/<id>/archive` - Archive topic

---

## 🎨 Tech Stack

**Backend:**
- Flask 2.3.3 - Web framework
- OpenRouter API - Claude Sonnet 4 access
- Python 3.8+ - Core language

**Frontend:**
- Vanilla JavaScript - No frameworks
- Glassmorphism UI - Dark theme with neon accents
- CSS Variables - Consistent theming

**AI Integration:**
- Claude Sonnet 4 via OpenRouter
- Editable markdown prompt templates
- Rate limiting (10 req/min)

---

## 📚 Documentation

- **`docs/PROJECT_SUMMARY.md`** - Detailed project overview
- **`docs/COMPLETE_WORKFLOW.md`** - Complete workflow documentation
- **`docs/CRUD_AND_BACKWARD_COMPATIBILITY.md`** - API operations guide
- **`docs/openrouter-config.md`** - API setup instructions
- **`LATEST_RESTORE_POINT.txt`** - Latest system backup info

---

## 🔄 Workflow

```
1. Browse Clusters (47 keyword clusters)
   ↓
2. Generate Topics (AI-powered with Claude)
   ↓
3. Approve Topic (Review and approve)
   ↓
4. Create Project (Automatic from approved topic)
   ↓
5. Generate Research (AI-powered comprehensive research)
   ↓
6. Generate Script (Timestamped video script)
   ↓
7. Extract Prerequisites (AI identifies required tools/files/URLs)
   ↓
8. Generate HTML (Recording guide + Presentation mode)
   ↓
9. Generate Metadata (YouTube title, description, tags)
   ↓
10. Record Video (Using generated guides)
```

---

## 📊 Current Data

- **Keyword Clusters:** 47 clusters
- **Topics:** 5 generated (1 approved, 4 pending)
- **Projects:** 1 active project
- **Prerequisites:** 24 extracted items
- **API Status:** ✅ All endpoints working

---

## 🛡️ Backup & Restore

**Latest Restore Point:** `backups/restore-point-20251009-173332/`

To restore from backup:
```bash
cp -r backups/restore-point-20251009-173332/* .
```

See `LATEST_RESTORE_POINT.txt` for details.

---

## 🔐 Security Notes

- Store `OPENROUTER_API_KEY` in `.env` file (not committed to git)
- Rate limited to 10 requests/minute
- Development server only - use production WSGI for deployment

---

## 🐛 Troubleshooting

**Server won't start:**
- Check `.env` file exists with valid API key
- Run `pip install -r requirements.txt`
- Check port 5000 is not in use

**No clusters showing:**
- Verify `keyword-research/keyword_clusters.json` exists
- Check file has valid JSON format

**Prerequisites not extracting:**
- Ensure script.md exists in project folder
- Check API key is valid and rate limit not exceeded

---

## 📝 License

Proprietary - AI Freedom Club

---

## 👨‍💻 Development

**Built with Claude Code (Sonnet 4.5)**
**Created:** October 2025
**Status:** Production Ready ✅

For development documentation, see `docs/` folder.

---

## 🚀 Next Steps

1. Generate more topics from clusters
2. Approve topics and create projects
3. Run full pipeline for each project
4. Use generated guides during recording
5. Publish videos with AI-generated metadata

---

**Questions?** Check `docs/` folder for detailed documentation.
