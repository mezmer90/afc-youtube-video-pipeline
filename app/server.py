"""
Flask Backend Server for YouTube Video Pipeline Engine
Provides API endpoints for frontend dashboard
"""

# Force unbuffered output (fix Windows console buffering)
import sys
import os
os.environ['PYTHONUNBUFFERED'] = '1'
sys.stdout.reconfigure(line_buffering=True)

from flask import Flask, jsonify, request, send_from_directory, render_template, Response, stream_with_context
from pathlib import Path
import json
from datetime import datetime
import threading
import queue
import uuid

# Add scripts to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.project_manager import ProjectManager
from scripts.enhanced_research_engine import EnhancedResearchEngine
from scripts.script_generator import ScriptGenerator
from scripts.html_generator import HTMLGenerator
from scripts.metadata_generator import MetadataGenerator
from scripts.gamma_presentation_generator import GammaPresentationGenerator
from scripts.cluster_manager import ClusterManager
from scripts.topics_manager import TopicsManager
from scripts.prerequisites_extractor import PrerequisitesExtractor
from scripts.enhanced_cluster_generator import EnhancedClusterGenerator
from scripts.workspace_manager import WorkspaceManager
from scripts.trend_finder import TrendFinder
from scripts.config import PROJECTS_DIR, KEYWORDS_DIR
from scripts.utils import read_markdown, write_markdown, read_json, write_json
from scripts.logger import main_logger, api_logger, error_logger, log_api_request, log_api_response, log_error
import time

# Initialize Flask app
app = Flask(__name__,
            static_folder='static',
            template_folder='templates')

# ============================================================================
# WORKSPACE-AWARE MANAGER INITIALIZATION
# ============================================================================
# All managers are now per-workspace to ensure complete data isolation

# Initialize workspace manager (global - manages all workspaces)
workspace_manager = WorkspaceManager()

# Validate active workspace exists (with auto-fallback to default if deleted)
active_workspace = workspace_manager.get_active_workspace()
print(f"[OK] Active workspace: {active_workspace}")

# Per-workspace manager dictionaries (workspace_id -> instance)
project_managers = {}
research_engines = {}
script_generators = {}
html_generators = {}
metadata_generators = {}
gamma_generators = {}
cluster_managers = {}
topics_managers = {}
prerequisites_extractors = {}
cluster_generators = {}
trend_finders = {}

# Getter functions - lazily create managers for active workspace
def get_project_manager():
    """Get ProjectManager for active workspace"""
    workspace_id = workspace_manager.get_active_workspace()
    if workspace_id not in project_managers:
        project_managers[workspace_id] = ProjectManager(workspace_id=workspace_id)
    return project_managers[workspace_id]

def get_research_engine():
    """Get EnhancedResearchEngine for active workspace"""
    workspace_id = workspace_manager.get_active_workspace()
    if workspace_id not in research_engines:
        print(f"[INFO] Initializing EnhancedResearchEngine for workspace: {workspace_id}")
        research_engines[workspace_id] = EnhancedResearchEngine(workspace_id=workspace_id)
        print(f"[OK] Enhanced Research Engine initialized for workspace: {workspace_id}")
    return research_engines[workspace_id]

def get_script_generator():
    """Get ScriptGenerator for active workspace"""
    workspace_id = workspace_manager.get_active_workspace()
    if workspace_id not in script_generators:
        script_generators[workspace_id] = ScriptGenerator()
    return script_generators[workspace_id]

def get_html_generator():
    """Get HTMLGenerator for active workspace"""
    workspace_id = workspace_manager.get_active_workspace()
    if workspace_id not in html_generators:
        html_generators[workspace_id] = HTMLGenerator()
    return html_generators[workspace_id]

def get_metadata_generator():
    """Get MetadataGenerator for active workspace"""
    workspace_id = workspace_manager.get_active_workspace()
    if workspace_id not in metadata_generators:
        metadata_generators[workspace_id] = MetadataGenerator()
    return metadata_generators[workspace_id]

def get_gamma_generator():
    """Get GammaPresentationGenerator for active workspace"""
    workspace_id = workspace_manager.get_active_workspace()
    if workspace_id not in gamma_generators:
        gamma_generators[workspace_id] = GammaPresentationGenerator()
    return gamma_generators[workspace_id]

def get_cluster_manager():
    """Get ClusterManager for active workspace"""
    workspace_id = workspace_manager.get_active_workspace()
    if workspace_id not in cluster_managers:
        cluster_managers[workspace_id] = ClusterManager(workspace_id=workspace_id)
    return cluster_managers[workspace_id]

def get_topics_manager():
    """Get TopicsManager for active workspace"""
    workspace_id = workspace_manager.get_active_workspace()
    if workspace_id not in topics_managers:
        topics_managers[workspace_id] = TopicsManager(workspace_id=workspace_id)
    return topics_managers[workspace_id]

def get_prerequisites_extractor():
    """Get PrerequisitesExtractor for active workspace"""
    workspace_id = workspace_manager.get_active_workspace()
    if workspace_id not in prerequisites_extractors:
        prerequisites_extractors[workspace_id] = PrerequisitesExtractor()
    return prerequisites_extractors[workspace_id]

def get_cluster_generator():
    """Get EnhancedClusterGenerator for active workspace"""
    workspace_id = workspace_manager.get_active_workspace()
    if workspace_id not in cluster_generators:
        cluster_generators[workspace_id] = EnhancedClusterGenerator(workspace_id=workspace_id)
    return cluster_generators[workspace_id]

def get_trend_finder():
    """Get TrendFinder for active workspace (requires YouTube API key)"""
    workspace_id = workspace_manager.get_active_workspace()
    if workspace_id not in trend_finders:
        try:
            trend_finders[workspace_id] = TrendFinder(workspace_id=workspace_id)
        except ValueError as e:
            raise ValueError(str(e))
    return trend_finders[workspace_id]

# Initialize managers for startup workspace (for compatibility)
print("[INFO] Initializing managers for active workspace...")
get_project_manager()
get_research_engine()
print("[OK] Core managers initialized")


# ============================================================================
# SSE PROGRESS TRACKING
# ============================================================================

# Global storage for SSE progress streams
progress_streams = {}


# ============================================================================
# REQUEST/RESPONSE LOGGING
# ============================================================================

@app.before_request
def log_request():
    """Log all incoming requests"""
    request.start_time = time.time()
    if request.path.startswith('/api/'):
        log_api_request(
            endpoint=request.path,
            method=request.method,
            params=dict(request.args) if request.args else None
        )


@app.after_request
def log_response(response):
    """Log all outgoing responses"""
    if hasattr(request, 'start_time') and request.path.startswith('/api/'):
        duration = time.time() - request.start_time
        log_api_response(
            endpoint=request.path,
            status=response.status_code,
            duration=duration
        )
    return response


@app.errorhandler(Exception)
def handle_exception(e):
    """Log all uncaught exceptions"""
    log_error(e, f"Uncaught exception in {request.method} {request.path}")

    # Return JSON error response
    return jsonify({
        'success': False,
        'error': 'Internal server error'
    }), 500


# ============================================================================
# PAGINATION HELPER
# ============================================================================

def paginate(items, page=1, per_page=20):
    """
    Paginate a list of items

    Args:
        items: List of items to paginate
        page: Page number (1-indexed)
        per_page: Items per page

    Returns:
        dict with paginated data and metadata
    """
    total = len(items)
    total_pages = (total + per_page - 1) // per_page  # Ceiling division

    # Validate page number
    if page < 1:
        page = 1
    if page > total_pages and total_pages > 0:
        page = total_pages

    # Calculate slice indices
    start = (page - 1) * per_page
    end = start + per_page

    # Get page items
    page_items = items[start:end]

    return {
        'items': page_items,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total': total,
            'total_pages': total_pages,
            'has_prev': page > 1,
            'has_next': page < total_pages
        }
    }


# ============================================================================
# ROUTES - Frontend Pages
# ============================================================================

@app.route('/')
def index():
    """Main dashboard"""
    return render_template('index.html')


@app.route('/clusters')
def clusters():
    """Clusters view"""
    return render_template('clusters.html')


@app.route('/cluster/<cluster_id>')
def cluster_detail(cluster_id):
    """Cluster detail view"""
    return render_template('cluster-detail.html')


@app.route('/topics')
def topics():
    """Topics management view"""
    return render_template('topics.html')


@app.route('/project/<project_id>')
def project_detail(project_id):
    """Project detail view"""
    return render_template('project-detail.html')


@app.route('/settings')
def settings():
    """Settings page"""
    return render_template('settings.html')


@app.route('/workspaces')
def workspaces_page():
    """Workspaces management page"""
    return render_template('workspaces.html')


# ============================================================================
# API ENDPOINTS - Projects
# ============================================================================

@app.route('/api/projects', methods=['GET'])
def get_projects():
    """Get all projects with pagination"""
    try:
        # Get pagination parameters
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)

        # Get all projects
        projects = get_project_manager().list_projects()

        # Paginate results
        paginated = paginate(projects, page=page, per_page=per_page)

        return jsonify({
            'success': True,
            'projects': paginated['items'],
            'pagination': paginated['pagination']
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>', methods=['GET'])
def get_project(project_id):
    """Get project details"""
    try:
        project = get_project_manager().get_project(project_id)
        if not project:
            return jsonify({
                'success': False,
                'error': 'Project not found'
            }), 404

        # Add file contents if they exist - use workspace-aware paths from project_manager
        project_dir = get_project_manager().get_project_dir(project_id)

        # Initialize files dict if not exists
        if 'files' not in project:
            project['files'] = {}

        # Load research
        research_path = project_dir / 'research.md'
        if research_path.exists():
            project['research_content'] = read_markdown(research_path)

        # Load script
        script_path = project_dir / 'script.md'
        if script_path.exists():
            project['script_content'] = read_markdown(script_path)

        # Check for sidebar HTML (recording guide)
        sidebar_html_path = project_dir / 'sidebar.html'
        if sidebar_html_path.exists():
            project['files']['sidebar_html'] = str(sidebar_html_path)

        # Load metadata
        metadata_path = project_dir / 'metadata.json'
        if metadata_path.exists():
            project['metadata_content'] = read_json(metadata_path)

        # Load Gamma presentation metadata
        gamma_metadata_path = project_dir / 'gamma_presentation.json'
        if gamma_metadata_path.exists():
            gamma_metadata = read_json(gamma_metadata_path)
            project['gamma_url'] = gamma_metadata.get('gamma_url')
            project['gamma_presentation_metadata'] = str(gamma_metadata_path)
            project['gamma_generation_id'] = gamma_metadata.get('generation_id')
            project['gamma_credits_used'] = gamma_metadata.get('credits_used')
            project['gamma_generated_date'] = gamma_metadata.get('generated_date')

        # Check for Gamma presentation files
        gamma_pdf_path = project_dir / 'gamma_presentation.pdf'
        if gamma_pdf_path.exists():
            project['gamma_presentation_pdf'] = str(gamma_pdf_path)

        gamma_pptx_path = project_dir / 'gamma_presentation.pptx'
        if gamma_pptx_path.exists():
            project['gamma_presentation_pptx'] = str(gamma_pptx_path)

        return jsonify({
            'success': True,
            'project': project
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/projects', methods=['POST'])
def create_project():
    """
    Create new project - ONLY from approved topics
    Manual project creation is disabled. Projects must be created through the workflow:
    Clusters → Topics → Approve Topic → Create Project
    """
    try:
        data = request.json

        # WORKFLOW ENFORCEMENT: Require topic_id
        if 'topic_id' not in data or not data['topic_id']:
            return jsonify({
                'success': False,
                'error': 'Projects can only be created from approved topics. Please use the Clusters → Topics workflow.',
                'workflow_url': '/clusters'
            }), 403

        # Verify topic exists and is approved
        topic_id = data['topic_id']
        topic = get_topics_manager().get_topic_by_id(topic_id)

        if not topic:
            return jsonify({
                'success': False,
                'error': f'Topic not found: {topic_id}'
            }), 404

        if topic.get('status') != 'approved':
            return jsonify({
                'success': False,
                'error': 'Topic must be approved before creating a project. Please approve the topic first.',
                'topic_id': topic_id
            }), 403

        # Create project from approved topic
        project_id = get_project_manager().create_project(
            title=data['title'],
            video_type=data.get('video_type', 'tutorial'),
            priority=data.get('priority', 'MEDIUM'),
            keywords=data.get('keywords', []),
            cluster_name=topic.get('cluster_name', '')
        )

        return jsonify({
            'success': True,
            'project_id': project_id
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>', methods=['DELETE'])
def delete_project(project_id):
    """Archive project"""
    try:
        success = get_project_manager().archive_project(project_id, 'User request')
        return jsonify({
            'success': success
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================================================
# API ENDPOINTS - Pipeline Actions
# ============================================================================

@app.route('/api/projects/<project_id>/research', methods=['POST'])
def generate_research(project_id):
    """Generate research with enhanced multi-source scraping (blocking, for backward compatibility)"""
    try:
        data = request.json
        keywords = data.get('keywords', [])
        additional_context = data.get('additional_context', '')

        print(f"[Research] Starting research generation for project: {project_id}")
        print(f"[Research] Keywords: {keywords}")
        print(f"[Research] Additional context: {additional_context}")

        success = get_research_engine().generate_research_for_project(
            project_id=project_id,
            keywords=keywords,
            additional_context=additional_context
        )

        if success:
            print(f"[Research] Research generated successfully for {project_id}")
            return jsonify({
                'success': True,
                'message': 'Research generated successfully!'
            })
        else:
            print(f"[Research] Research generation returned False for {project_id}")
            return jsonify({
                'success': False,
                'error': 'Research generation failed. Please check the server logs for details.'
            }), 500
    except Exception as e:
        print(f"[Research ERROR] Exception during research generation: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>/research/stream', methods=['POST'])
def start_research_stream(project_id):
    """Start research generation with SSE progress streaming"""
    try:
        data = request.json
        keywords = data.get('keywords', [])
        additional_context = data.get('additional_context', '')

        print(f"[Research SSE] Starting research generation stream for project: {project_id}")
        print(f"[Research SSE] Keywords: {keywords}")

        # Generate unique task ID
        task_id = str(uuid.uuid4())

        # Create progress queue for this task
        progress_queue = queue.Queue()
        progress_streams[task_id] = {
            'queue': progress_queue,
            'result': None,
            'completed': False,
            'project_id': project_id
        }

        # Progress callback function
        def progress_callback(progress, message):
            """Called by research engine to report progress"""
            progress_queue.put({
                'progress': progress,
                'message': message,
                'type': 'progress'
            })

        # Start research in background thread
        def run_research():
            try:
                print(f"[Research SSE] Background thread started for task: {task_id}")

                success = get_research_engine().generate_research_for_project(
                    project_id=project_id,
                    keywords=keywords,
                    additional_context=additional_context,
                    progress_callback=progress_callback
                )

                # Store result
                progress_streams[task_id]['result'] = success
                progress_streams[task_id]['completed'] = True

                # Send completion event
                if success:
                    progress_queue.put({
                        'type': 'complete',
                        'success': True,
                        'message': 'Research generation complete!'
                    })
                    print(f"[Research SSE] Task {task_id} completed successfully")
                else:
                    progress_queue.put({
                        'type': 'error',
                        'error': 'Research generation failed. Please check server logs.'
                    })
                    print(f"[Research SSE] Task {task_id} failed")

            except Exception as e:
                print(f"[Research SSE ERROR] Task {task_id} exception: {e}")
                import traceback
                traceback.print_exc()

                progress_streams[task_id]['completed'] = True
                progress_queue.put({
                    'type': 'error',
                    'error': str(e)
                })

        # Start background thread
        thread = threading.Thread(target=run_research, daemon=True)
        thread.start()

        print(f"[Research SSE] Task created: {task_id}")
        return jsonify({
            'success': True,
            'task_id': task_id
        })

    except Exception as e:
        print(f"[Research SSE ERROR] Failed to start task: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>/research/progress/<task_id>')
def research_progress(project_id, task_id):
    """SSE endpoint for streaming research progress"""

    # Verify task exists
    if task_id not in progress_streams:
        return jsonify({
            'error': 'Task not found'
        }), 404

    def generate():
        """Generator function for SSE streaming"""
        progress_queue = progress_streams[task_id]['queue']

        print(f"[Research SSE] Client connected to progress stream: {task_id}")

        while True:
            try:
                # Get next progress update (blocking with timeout)
                update = progress_queue.get(timeout=1)

                # Send SSE event
                yield f"data: {json.dumps(update)}\n\n"

                # If completed or error, stop streaming
                if update['type'] in ['complete', 'error']:
                    print(f"[Research SSE] Stream ending for task {task_id}: {update['type']}")
                    break

            except queue.Empty:
                # Send heartbeat to keep connection alive
                yield ": heartbeat\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'  # Disable nginx buffering
        }
    )


@app.route('/api/projects/<project_id>/script', methods=['POST'])
def generate_script(project_id):
    """Generate script"""
    try:
        data = request.json
        video_type = data.get('video_type')
        duration = data.get('duration', '15-20 minutes')
        negative_prompts = data.get('negative_prompts', [])

        # Validate project exists
        project = get_project_manager().get_project(project_id)
        if not project:
            return jsonify({
                'success': False,
                'error': 'Project not found'
            }), 404

        # Check if research exists
        project_dir = get_project_manager().get_project_dir(project_id)
        research_path = project_dir / 'research.md'
        if not research_path.exists():
            return jsonify({
                'success': False,
                'error': 'Research file not found. Please generate research first before creating a script.'
            }), 400

        # Load locked sections if they exist
        locked_sections_path = project_dir / 'locked_sections.json'
        locked_sections = None

        if locked_sections_path.exists():
            locked_sections = read_json(locked_sections_path, default={})

        success = get_script_generator().generate_script(
            project_id=project_id,
            video_type=video_type,
            duration=duration,
            negative_prompts=negative_prompts,
            locked_sections=locked_sections
        )

        if success:
            return jsonify({
                'success': True,
                'message': 'Script generated successfully!'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Script generation failed. Please check the server logs for details.'
            }), 500

    except Exception as e:
        log_error(e, f"Script generation failed for project {project_id}")
        return jsonify({
            'success': False,
            'error': f'Script generation error: {str(e)}'
        }), 500


@app.route('/api/projects/<project_id>/script/stream', methods=['POST'])
def start_script_stream(project_id):
    """Start script generation with SSE progress streaming"""
    try:
        data = request.json
        video_type = data.get('video_type')
        duration = data.get('duration', '15-20 minutes')
        negative_prompts = data.get('negative_prompts', [])

        print(f"[Script SSE] Starting script generation stream for project: {project_id}")

        # Generate unique task ID
        task_id = str(uuid.uuid4())

        # Create progress queue for this task
        progress_queue = queue.Queue()
        progress_streams[task_id] = {
            'queue': progress_queue,
            'result': None,
            'completed': False,
            'project_id': project_id
        }

        # Progress callback function
        def progress_callback(progress, message):
            """Called by script generator to report progress"""
            progress_queue.put({
                'progress': progress,
                'message': message,
                'type': 'progress'
            })

        # Start script generation in background thread
        def run_script_generation():
            try:
                print(f"[Script SSE] Background thread started for task: {task_id}")

                # Load locked sections if they exist
                project_dir = get_project_manager().get_project_dir(project_id)
                locked_sections_path = project_dir / 'locked_sections.json'
                locked_sections = None
                if locked_sections_path.exists():
                    locked_sections = read_json(locked_sections_path, default={})

                success = get_script_generator().generate_script(
                    project_id=project_id,
                    video_type=video_type,
                    duration=duration,
                    negative_prompts=negative_prompts,
                    locked_sections=locked_sections,
                    progress_callback=progress_callback
                )

                # Store result
                progress_streams[task_id]['result'] = success
                progress_streams[task_id]['completed'] = True

                # Send completion event
                if success:
                    progress_queue.put({
                        'type': 'complete',
                        'success': True,
                        'message': 'Script generation complete!'
                    })
                    print(f"[Script SSE] Task {task_id} completed successfully")
                else:
                    progress_queue.put({
                        'type': 'error',
                        'error': 'Script generation failed. Please check server logs.'
                    })
                    print(f"[Script SSE] Task {task_id} failed")

            except Exception as e:
                print(f"[Script SSE ERROR] Task {task_id} exception: {e}")
                import traceback
                traceback.print_exc()

                progress_streams[task_id]['completed'] = True
                progress_queue.put({
                    'type': 'error',
                    'error': str(e)
                })

        # Start background thread
        thread = threading.Thread(target=run_script_generation, daemon=True)
        thread.start()

        print(f"[Script SSE] Task created: {task_id}")
        return jsonify({
            'success': True,
            'task_id': task_id
        })

    except Exception as e:
        print(f"[Script SSE ERROR] Failed to start task: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>/script/progress/<task_id>')
def script_progress(project_id, task_id):
    """SSE endpoint for streaming script progress"""

    # Verify task exists
    if task_id not in progress_streams:
        return jsonify({
            'error': 'Task not found'
        }), 404

    def generate():
        """Generator function for SSE streaming"""
        progress_queue = progress_streams[task_id]['queue']

        print(f"[Script SSE] Client connected to progress stream: {task_id}")

        while True:
            try:
                # Get next progress update (blocking with timeout)
                update = progress_queue.get(timeout=1)

                # Send SSE event
                yield f"data: {json.dumps(update)}\n\n"

                # If completed or error, stop streaming
                if update['type'] in ['complete', 'error']:
                    print(f"[Script SSE] Stream ending for task {task_id}: {update['type']}")
                    break

            except queue.Empty:
                # Send heartbeat to keep connection alive
                yield ": heartbeat\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'  # Disable nginx buffering
        }
    )


@app.route('/api/projects/<project_id>/html', methods=['POST'])
def generate_html(project_id):
    """Generate HTML sidebar only (presentations now use Gamma AI)"""
    import traceback

    try:
        print(f"\n{'='*80}", flush=True)
        print(f"[HTML API] Starting sidebar generation for project: {project_id}", flush=True)
        print(f"{'='*80}\n", flush=True)

        # Validate project exists
        print(f"[HTML API] Validating project...", flush=True)
        project = get_project_manager().get_project(project_id)
        if not project:
            error_msg = f'Project not found: {project_id}'
            print(f"[HTML API ERROR] {error_msg}", flush=True)
            return jsonify({
                'success': False,
                'error': error_msg
            }), 404

        print(f"[HTML API] [OK] Project found: {project['title']}", flush=True)

        # Check if script exists (required for generation)
        print(f"[HTML API] Checking for script file...", flush=True)
        project_dir = get_project_manager().get_project_dir(project_id)
        script_path = project_dir / 'script.md'
        if not script_path.exists():
            error_msg = f'Script file not found at: {script_path}\nPlease generate a script first before creating HTML sidebar.'
            print(f"[HTML API ERROR] {error_msg}", flush=True)
            return jsonify({
                'success': False,
                'error': 'Script file not found. Please generate a script first before creating HTML sidebar.',
                'script_path': str(script_path)
            }), 400

        print(f"[HTML API] [OK] Script file exists: {script_path}", flush=True)
        print(f"[HTML API] [OK] Script size: {script_path.stat().st_size:,} bytes", flush=True)

        # Get parameters from request
        data = request.get_json(silent=True) or {}
        delete_existing = data.get('delete_existing', False)

        print(f"[HTML API] Generation options:", flush=True)
        print(f"[HTML API]   - Delete existing: {delete_existing}", flush=True)

        # Handle deletion of existing HTML files (regeneration)
        if delete_existing:
            print(f"\n[HTML API] Regeneration mode: Deleting sidebar.html...", flush=True)
            sidebar_path = project_dir / 'sidebar.html'

            if sidebar_path.exists():
                sidebar_path.unlink()
                print(f"[HTML API] [OK] Deleted: sidebar.html", flush=True)

            print(f"[HTML API] Proceeding with generation...\n", flush=True)

        # Generate HTML sidebar only (skip presentation - use Gamma AI instead)
        print(f"[HTML API] Generating sidebar...", flush=True)
        result = get_html_generator().generate_all(project_id, force_skip_presentation=True)

        if result['success']:
            print(f"\n[HTML API SUCCESS] Sidebar generated successfully!", flush=True)
            if result.get('sidebar_path'):
                print(f"[HTML API SUCCESS]   ✓ sidebar.html: {result['sidebar_path']}", flush=True)

            return jsonify({
                'success': True,
                'message': 'Sidebar generated successfully! Use Gamma AI for presentations.',
                'sidebar_path': result.get('sidebar_path'),
                'project_id': project_id
            })
        else:
            error_msg = result.get('error', 'Sidebar generation failed')
            print(f"\n[HTML API ERROR] Generation failed: {error_msg}", flush=True)

            return jsonify({
                'success': False,
                'error': error_msg,
                'project_id': project_id
            }), 500

    except Exception as e:
        error_msg = str(e)
        print(f"\n[HTML API EXCEPTION] Unhandled exception during sidebar generation:", flush=True)
        print(f"[HTML API EXCEPTION] Error: {error_msg}", flush=True)
        print(f"[HTML API EXCEPTION] Full traceback:", flush=True)
        traceback.print_exc()
        sys.stdout.flush()  # Force flush after traceback

        log_error(e, f"Sidebar generation failed for project {project_id}")

        return jsonify({
            'success': False,
            'error': f'Sidebar generation error: {error_msg}',
            'error_type': type(e).__name__,
            'traceback': traceback.format_exc(),
            'project_id': project_id
        }), 500


@app.route('/api/projects/<project_id>/html/progress', methods=['GET'])
def get_html_generation_progress(project_id):
    """Get real-time HTML generation progress"""
    try:
        # Check if progress status file exists
        project_dir = get_project_manager().get_project_dir(project_id)
        status_file = project_dir / '.html_generation_status.json'

        if status_file.exists():
            progress = read_json(status_file)
            return jsonify(progress)
        else:
            # No active generation
            return jsonify({
                'status': 'idle',
                'current_step': '',
                'total_steps': 0,
                'completed_steps': 0,
                'progress_percent': 0,
                'substeps': []
            })

    except Exception as e:
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>/metadata', methods=['POST'])
def generate_metadata(project_id):
    """Generate YouTube metadata"""
    try:
        data = request.json
        custom_instructions = data.get('custom_instructions')

        # Validate project exists
        project = get_project_manager().get_project(project_id)
        if not project:
            return jsonify({
                'success': False,
                'error': 'Project not found'
            }), 404

        # Check if script exists (required for metadata generation)
        project_dir = get_project_manager().get_project_dir(project_id)
        script_path = project_dir / 'script.md'
        if not script_path.exists():
            return jsonify({
                'success': False,
                'error': 'Script file not found. Please generate a script first before creating metadata.'
            }), 400

        # Generate metadata
        success = get_metadata_generator().generate_metadata(
            project_id=project_id,
            custom_instructions=custom_instructions
        )

        if success:
            # Update project stage to indicate metadata generation complete
            get_project_manager().update_project_status(
                project_id,
                status='ready',
                stage='ready_to_film'
            )

            return jsonify({
                'success': True,
                'message': 'Metadata generated successfully!'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Metadata generation failed. Please check the server logs for details.'
            }), 500

    except Exception as e:
        log_error(e, f"Metadata generation failed for project {project_id}")
        return jsonify({
            'success': False,
            'error': f'Metadata generation error: {str(e)}'
        }), 500


@app.route('/api/projects/<project_id>/gamma', methods=['POST'])
def generate_gamma_presentation(project_id):
    """Generate Gamma AI presentation"""
    try:
        data = request.json or {}
        custom_instructions = data.get('custom_instructions')
        presentation_length = data.get('presentation_length', 'standard')  # short, standard, or comprehensive

        # Validate project exists
        project = get_project_manager().get_project(project_id)
        if not project:
            return jsonify({
                'success': False,
                'error': 'Project not found'
            }), 404

        # Check if script exists (required for presentation generation)
        project_dir = get_project_manager().get_project_dir(project_id)
        script_path = project_dir / 'script.md'
        if not script_path.exists():
            return jsonify({
                'success': False,
                'error': 'Script file not found. Please generate a script first before creating a Gamma presentation.'
            }), 400

        print(f"\n[Gamma API] Starting presentation generation for project: {project_id}")

        # Create progress callback
        status_file = project_dir / '.gamma_generation_status.json'

        def progress_callback(update):
            """Write progress updates to status file"""
            try:
                from scripts.utils import write_json
                write_json(status_file, update)
            except Exception as e:
                print(f"[WARNING] Could not update progress: {e}")

        # Generate presentation with progress tracking
        result = get_gamma_generator().generate_presentation(
            project_id=project_id,
            custom_instructions=custom_instructions,
            progress_callback=progress_callback,
            presentation_length=presentation_length
        )

        # Clean up status file after generation
        if status_file.exists():
            status_file.unlink()

        if result['success']:
            return jsonify({
                'success': True,
                'message': 'Gamma presentation generated successfully!',
                'gamma_url': result.get('gamma_url'),
                'pdf_file': result.get('pdf_file'),
                'pptx_file': result.get('pptx_file'),
                'credits_used': result.get('credits_used'),
                'generation_id': result.get('generation_id')
            })
        else:
            return jsonify({
                'success': False,
                'error': result.get('error', 'Gamma presentation generation failed')
            }), 500

    except Exception as e:
        # Clean up status file on error
        try:
            project_dir = get_project_manager().get_project_dir(project_id)
            status_file = project_dir / '.gamma_generation_status.json'
            if status_file.exists():
                status_file.unlink()
        except:
            pass

        log_error(e, f"Gamma presentation generation failed for project {project_id}")
        return jsonify({
            'success': False,
            'error': f'Gamma presentation error: {str(e)}'
        }), 500


@app.route('/api/projects/<project_id>/gamma/progress', methods=['GET'])
def get_gamma_generation_progress(project_id):
    """Get real-time Gamma generation progress"""
    try:
        # Check if progress status file exists
        project_dir = get_project_manager().get_project_dir(project_id)
        status_file = project_dir / '.gamma_generation_status.json'

        if status_file.exists():
            progress = read_json(status_file)
            return jsonify(progress)
        else:
            # No active generation
            return jsonify({
                'stage': 'idle',
                'message': '',
                'progress': 0
            })

    except Exception as e:
        return jsonify({
            'stage': 'error',
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>/gamma', methods=['DELETE'])
def delete_gamma_presentation(project_id):
    """Delete Gamma AI presentation files"""
    try:
        project_dir = get_project_manager().get_project_dir(project_id)

        # Delete presentation files
        gamma_json = project_dir / 'gamma_presentation.json'
        gamma_pdf = project_dir / 'gamma_presentation.pdf'
        gamma_pptx = project_dir / 'gamma_presentation.pptx'

        deleted_files = []
        for file in [gamma_json, gamma_pdf, gamma_pptx]:
            if file.exists():
                file.unlink()
                deleted_files.append(file.name)

        return jsonify({
            'success': True,
            'deleted_files': deleted_files,
            'message': f'Deleted {len(deleted_files)} file(s)'
        })
    except Exception as e:
        log_error(e, f"Failed to delete Gamma presentation for project {project_id}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>/gamma/refresh', methods=['POST'])
def refresh_gamma_files(project_id):
    """Re-fetch Gamma presentation files from server"""
    try:
        data = request.json or {}
        gamma_url = data.get('gamma_url')

        if not gamma_url:
            return jsonify({
                'success': False,
                'error': 'Gamma URL is required'
            }), 400

        # Load existing metadata to get generation_id
        project_dir = get_project_manager().get_project_dir(project_id)
        metadata_path = project_dir / 'gamma_presentation.json'

        if not metadata_path.exists():
            return jsonify({
                'success': False,
                'error': 'No existing Gamma presentation found'
            }), 404

        metadata = read_json(metadata_path)
        generation_id = metadata.get('generation_id')

        if not generation_id:
            return jsonify({
                'success': False,
                'error': 'Generation ID not found in metadata'
            }), 400

        # Poll Gamma API to get fresh export URLs
        result = get_gamma_generator()._poll_generation_status(
            generation_id=generation_id,
            timeout_minutes=1  # Short timeout since it should already be complete
        )

        if not result.get('success'):
            return jsonify({
                'success': False,
                'error': 'Failed to fetch fresh export URLs from Gamma API'
            }), 500

        # Download fresh exports
        export_files = get_gamma_generator()._download_exports(
            project_dir=project_dir,
            pdf_url=result.get('pdf_url'),
            pptx_url=result.get('pptx_url')
        )

        return jsonify({
            'success': True,
            'refreshed_files': export_files,
            'message': f'Refreshed {len(export_files)} file(s)'
        })
    except Exception as e:
        log_error(e, f"Failed to refresh Gamma files for project {project_id}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================================================
# API ENDPOINTS - Prerequisites
# ============================================================================

@app.route('/api/projects/<project_id>/prerequisites', methods=['GET'])
def get_prerequisites(project_id):
    """Get pre-requisites for a project"""
    try:
        prerequisites_data = get_prerequisites_extractor().get_prerequisites(project_id)
        return jsonify({
            'success': True,
            'prerequisites': prerequisites_data.get('prerequisites', []),
            'metadata': {
                'extracted_at': prerequisites_data.get('extracted_at'),
                'project_title': prerequisites_data.get('project_title')
            }
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>/prerequisites', methods=['POST'])
def extract_prerequisites(project_id):
    """Extract pre-requisites from script using AI"""
    try:
        data = request.get_json(silent=True) or {}
        custom_instructions = data.get('custom_instructions')

        # Validate project exists
        project = get_project_manager().get_project(project_id)
        if not project:
            return jsonify({
                'success': False,
                'error': 'Project not found'
            }), 404

        # Check if script exists (required for prerequisites extraction)
        project_dir = get_project_manager().get_project_dir(project_id)
        script_path = project_dir / 'script.md'
        if not script_path.exists():
            return jsonify({
                'success': False,
                'error': 'Script file not found. Please generate a script first before extracting prerequisites.'
            }), 400

        # Extract prerequisites
        success = get_prerequisites_extractor().extract_prerequisites(
            project_id=project_id,
            custom_instructions=custom_instructions
        )

        if success:
            # Get count of extracted prerequisites for success message
            prereqs_data = get_prerequisites_extractor().get_prerequisites(project_id)
            prereqs_count = len(prereqs_data.get('prerequisites', []))

            return jsonify({
                'success': True,
                'message': f'Successfully extracted {prereqs_count} prerequisite{"s" if prereqs_count != 1 else ""}!',
                'count': prereqs_count
            })
        else:
            return jsonify({
                'success': False,
                'error': 'No prerequisites found in script. The AI did not identify any prerequisites. You can add them manually or try regenerating the script with more specific instructions about what tools, accounts, or setup steps are needed.'
            }), 400

    except Exception as e:
        log_error(e, f"Prerequisites extraction failed for project {project_id}")
        return jsonify({
            'success': False,
            'error': f'Prerequisites extraction error: {str(e)}'
        }), 500


@app.route('/api/projects/<project_id>/prerequisites/stream', methods=['POST'])
def start_prerequisites_stream(project_id):
    """Start prerequisites extraction with SSE progress streaming"""
    try:
        data = request.get_json(silent=True) or {}
        custom_instructions = data.get('custom_instructions')

        print(f"[Prerequisites SSE] Starting extraction stream for project: {project_id}")

        # Generate unique task ID
        task_id = str(uuid.uuid4())

        # Create progress queue for this task
        progress_queue = queue.Queue()
        progress_streams[task_id] = {
            'queue': progress_queue,
            'result': None,
            'completed': False,
            'project_id': project_id
        }

        # Progress callback function
        def progress_callback(progress, message):
            """Called by prerequisites extractor to report progress"""
            progress_queue.put({
                'progress': progress,
                'message': message,
                'type': 'progress'
            })

        # Start prerequisites extraction in background thread
        def run_prerequisites_extraction():
            try:
                print(f"[Prerequisites SSE] Background thread started for task: {task_id}")

                success = get_prerequisites_extractor().extract_prerequisites(
                    project_id=project_id,
                    custom_instructions=custom_instructions,
                    progress_callback=progress_callback
                )

                # Store result
                progress_streams[task_id]['result'] = success
                progress_streams[task_id]['completed'] = True

                # Send completion event
                if success:
                    prereqs_data = get_prerequisites_extractor().get_prerequisites(project_id)
                    prereqs_count = len(prereqs_data.get('prerequisites', []))

                    progress_queue.put({
                        'type': 'complete',
                        'success': True,
                        'message': f'Successfully extracted {prereqs_count} prerequisite{"s" if prereqs_count != 1 else ""}!',
                        'count': prereqs_count
                    })
                    print(f"[Prerequisites SSE] Task {task_id} completed successfully")
                else:
                    progress_queue.put({
                        'type': 'error',
                        'error': 'No prerequisites found in script. The AI did not identify any prerequisites.'
                    })
                    print(f"[Prerequisites SSE] Task {task_id} failed - no prerequisites found")

            except Exception as e:
                print(f"[Prerequisites SSE ERROR] Task {task_id} exception: {e}")
                import traceback
                traceback.print_exc()

                progress_streams[task_id]['completed'] = True
                progress_queue.put({
                    'type': 'error',
                    'error': str(e)
                })

        # Start background thread
        thread = threading.Thread(target=run_prerequisites_extraction, daemon=True)
        thread.start()

        print(f"[Prerequisites SSE] Task created: {task_id}")
        return jsonify({
            'success': True,
            'task_id': task_id
        })

    except Exception as e:
        print(f"[Prerequisites SSE ERROR] Failed to start task: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>/prerequisites/progress/<task_id>')
def prerequisites_progress(project_id, task_id):
    """SSE endpoint for streaming prerequisites progress"""

    # Verify task exists
    if task_id not in progress_streams:
        return jsonify({
            'error': 'Task not found'
        }), 404

    def generate():
        """Generator function for SSE streaming"""
        progress_queue = progress_streams[task_id]['queue']

        print(f"[Prerequisites SSE] Client connected to progress stream: {task_id}")

        while True:
            try:
                # Get next progress update (blocking with timeout)
                update = progress_queue.get(timeout=1)

                # Send SSE event
                yield f"data: {json.dumps(update)}\n\n"

                # If completed or error, stop streaming
                if update['type'] in ['complete', 'error']:
                    print(f"[Prerequisites SSE] Stream ending for task {task_id}: {update['type']}")
                    break

            except queue.Empty:
                # Send heartbeat to keep connection alive
                yield ": heartbeat\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'  # Disable nginx buffering
        }
    )


@app.route('/api/projects/<project_id>/prerequisites/add', methods=['POST'])
def add_prerequisite(project_id):
    """Manually add a pre-requisite"""
    try:
        data = request.json

        success = get_prerequisites_extractor().add_prerequisite(
            project_id=project_id,
            category=data['category'],
            title=data['title'],
            description=data.get('description', ''),
            linked_section=data.get('linked_section', ''),
            timestamp=data.get('timestamp', ''),
            required=data.get('required', True)
        )

        return jsonify({
            'success': success
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>/prerequisites/<int:prereq_index>', methods=['PUT'])
def update_prerequisite(project_id, prereq_index):
    """Update a pre-requisite"""
    try:
        data = request.json

        success = get_prerequisites_extractor().update_prerequisite(
            project_id=project_id,
            prereq_index=prereq_index,
            updates=data
        )

        return jsonify({
            'success': success
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>/prerequisites/<int:prereq_index>', methods=['DELETE'])
def delete_prerequisite(project_id, prereq_index):
    """Delete a pre-requisite"""
    try:
        success = get_prerequisites_extractor().delete_prerequisite(
            project_id=project_id,
            prereq_index=prereq_index
        )

        return jsonify({
            'success': success
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================================================
# API ENDPOINTS - File Editing
# ============================================================================

@app.route('/api/projects/<project_id>/research', methods=['PUT'])
def update_research(project_id):
    """Update research content"""
    try:
        data = request.json
        content = data.get('content', '')

        project_dir = get_project_manager().get_project_dir(project_id)
        research_path = project_dir / 'research.md'

        success = write_markdown(research_path, content)

        return jsonify({
            'success': success
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/projects/<project_id>/script', methods=['PUT'])
def update_script(project_id):
    """Update script content"""
    try:
        data = request.json
        content = data.get('content', '')

        project_dir = get_project_manager().get_project_dir(project_id)
        script_path = project_dir / 'script.md'

        success = write_markdown(script_path, content)

        return jsonify({
            'success': success
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================================================
# API ENDPOINTS - Clusters
# ============================================================================

@app.route('/api/clusters', methods=['GET'])
def get_clusters():
    """Get all keyword clusters with pagination"""
    try:
        # Get query parameters
        search = request.args.get('search', '').strip()
        priority = request.args.get('priority', '').strip()
        video_type = request.args.get('video_type', '').strip()
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        include_hidden = request.args.get('include_hidden', 'false').lower() == 'true'

        # Get clusters with include_hidden parameter
        if search:
            clusters = get_cluster_manager().search_clusters(search)
        elif priority:
            clusters = get_cluster_manager().filter_by_priority(priority)
        elif video_type:
            clusters = get_cluster_manager().filter_by_video_type(video_type)
        else:
            clusters = get_cluster_manager().get_all_clusters(include_hidden=include_hidden)

        # Get statistics
        stats = get_cluster_manager().get_statistics()

        # Paginate results
        paginated = paginate(clusters, page=page, per_page=per_page)

        return jsonify({
            'success': True,
            'clusters': paginated['items'],
            'pagination': paginated['pagination'],
            'statistics': stats
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/clusters/<cluster_id>', methods=['GET'])
def get_cluster(cluster_id):
    """Get specific cluster details"""
    try:
        cluster = get_cluster_manager().get_cluster_by_id(cluster_id)

        if not cluster:
            return jsonify({
                'success': False,
                'error': 'Cluster not found'
            }), 404

        # Get topics for this cluster
        topics = get_topics_manager().get_topics_by_cluster(cluster_id)

        return jsonify({
            'success': True,
            'cluster': cluster,
            'topics': topics
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/clusters/<cluster_id>/hide', methods=['POST'])
def hide_cluster(cluster_id):
    """Hide a cluster"""
    try:
        success = get_cluster_manager().hide_cluster(cluster_id)

        if not success:
            return jsonify({
                'success': False,
                'error': 'Failed to hide cluster'
            }), 500

        return jsonify({
            'success': True,
            'message': f'Cluster {cluster_id} hidden successfully'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/clusters/<cluster_id>/show', methods=['POST'])
def show_cluster(cluster_id):
    """Show (unhide) a cluster"""
    try:
        success = get_cluster_manager().show_cluster(cluster_id)

        if not success:
            return jsonify({
                'success': False,
                'error': 'Failed to show cluster'
            }), 500

        return jsonify({
            'success': True,
            'message': f'Cluster {cluster_id} shown successfully'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/clusters/<cluster_id>', methods=['DELETE'])
def delete_cluster(cluster_id):
    """
    Permanently delete a cluster and all associated data.
    WARNING: This will cascade delete:
    - All topics associated with this cluster
    - All projects created from those topics
    - All research, scripts, and files for those projects
    This operation cannot be undone.
    """
    try:
        # Get cluster to verify it exists
        cluster = get_cluster_manager().get_cluster_by_id(cluster_id)
        if not cluster:
            return jsonify({
                'success': False,
                'error': 'Cluster not found'
            }), 404

        # Get all topics for this cluster
        topics = get_topics_manager().get_topics_by_cluster(cluster_id)

        # Delete all associated projects first
        deleted_projects_count = 0
        for topic in topics:
            if topic.get('project_id'):
                # Delete the project (archives it)
                get_project_manager().archive_project(topic['project_id'], 'Cluster deletion cascade')
                deleted_projects_count += 1

        # Delete all topics for this cluster
        deleted_topics_count = 0
        for topic in topics:
            get_topics_manager().delete_topic(topic['id'])
            deleted_topics_count += 1

        # Finally, delete the cluster itself
        success = get_cluster_manager().delete_cluster(cluster_id)

        if not success:
            return jsonify({
                'success': False,
                'error': 'Failed to delete cluster'
            }), 500

        return jsonify({
            'success': True,
            'message': f'Cluster deleted successfully',
            'cascade_deleted': {
                'topics': deleted_topics_count,
                'projects': deleted_projects_count
            }
        })
    except Exception as e:
        log_error(e, f"Failed to delete cluster {cluster_id}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/clusters/generate', methods=['POST'])
def generate_clusters():
    """Generate clusters from keywords using AI research"""
    try:
        data = request.json

        # Get keywords from request
        keywords_input = data.get('keywords', '')
        custom_instructions = data.get('custom_instructions')

        if not keywords_input:
            return jsonify({
                'success': False,
                'error': 'No keywords provided'
            }), 400

        # Parse keywords (comma-separated or line-separated)
        if isinstance(keywords_input, list):
            keywords = keywords_input
        else:
            # Split by newlines first, then commas
            lines = keywords_input.split('\n')
            keywords = []
            for line in lines:
                if ',' in line:
                    keywords.extend([k.strip() for k in line.split(',') if k.strip()])
                else:
                    keyword = line.strip()
                    if keyword:
                        keywords.append(keyword)

        # Remove duplicates while preserving order
        keywords = list(dict.fromkeys(keywords))

        # Validate keyword count
        if len(keywords) == 0:
            return jsonify({
                'success': False,
                'error': 'No valid keywords provided'
            }), 400

        if len(keywords) > 150:
            return jsonify({
                'success': False,
                'error': f'Maximum 150 keywords allowed. You provided {len(keywords)}.'
            }), 400

        print(f"[API] Generating clusters from {len(keywords)} keywords: {keywords}")
        if custom_instructions:
            print(f"[API] Using custom instructions: {custom_instructions[:100]}...")

        # Generate clusters using AI with optional custom instructions
        result = get_cluster_generator().generate_clusters_from_keywords(
            keywords,
            custom_instructions=custom_instructions
        )

        # Enhanced generator returns a dict with success, clusters, youtube_data, errors
        if not result or not result.get('success'):
            error_msg = result.get('error', 'Failed to generate clusters') if result else 'Failed to generate clusters'
            return jsonify({
                'success': False,
                'error': error_msg
            }), 500

        clusters = result.get('clusters', [])
        youtube_data = result.get('youtube_data', {})

        return jsonify({
            'success': True,
            'clusters': clusters,
            'youtube_data': youtube_data,
            'message': f'Successfully generated {len(clusters)} clusters from {len(keywords)} keywords'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================================================
# API ENDPOINTS - Topics
# ============================================================================

@app.route('/api/topics', methods=['GET'])
def get_topics():
    """Get all topics with pagination"""
    try:
        # Get query parameters
        status = request.args.get('status', '').strip()
        cluster_id = request.args.get('cluster_id', '').strip()
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)

        # Get topics
        if status:
            topics = get_topics_manager().get_topics_by_status(status)
        elif cluster_id:
            topics = get_topics_manager().get_topics_by_cluster(cluster_id)
        else:
            topics = get_topics_manager().get_all_topics()

        # Get statistics
        stats = get_topics_manager().get_statistics()

        # Paginate results
        paginated = paginate(topics, page=page, per_page=per_page)

        return jsonify({
            'success': True,
            'topics': paginated['items'],
            'pagination': paginated['pagination'],
            'statistics': stats
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/topics/<topic_id>', methods=['GET'])
def get_topic(topic_id):
    """Get specific topic details"""
    try:
        topic = get_topics_manager().get_topic_by_id(topic_id)

        if not topic:
            return jsonify({
                'success': False,
                'error': 'Topic not found'
            }), 404

        return jsonify({
            'success': True,
            'topic': topic
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/clusters/<cluster_id>/topics', methods=['POST'])
def create_topic(cluster_id):
    """Create a new topic for a cluster"""
    try:
        data = request.json

        # Get cluster details
        cluster = get_cluster_manager().get_cluster_by_id(cluster_id)
        if not cluster:
            return jsonify({
                'success': False,
                'error': 'Cluster not found'
            }), 404

        # Check if AI generation or manual
        if data.get('generate_ai', False):
            # AI generation
            count = data.get('count', 5)
            custom_instructions = data.get('custom_instructions')

            if custom_instructions:
                print(f"[API] Generating topics with custom instructions: {custom_instructions[:100]}...")

            topics = get_topics_manager().generate_topics_from_cluster(
                cluster_id=cluster_id,
                cluster_name=cluster.get('cluster_name', 'Unknown'),
                cluster_keywords=cluster.get('keywords', []),
                count=count,
                custom_instructions=custom_instructions
            )

            return jsonify({
                'success': True,
                'topics': topics,
                'message': f'Generated {len(topics)} topics'
            })
        else:
            # Manual creation
            topic = get_topics_manager().create_topic(
                cluster_id=cluster_id,
                cluster_name=cluster.get('cluster_name', 'Unknown'),
                title=data['title'],
                description=data.get('description', ''),
                source='manual'
            )

            return jsonify({
                'success': True,
                'topic': topic
            })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/topics/<topic_id>', methods=['PUT'])
def update_topic(topic_id):
    """Update topic details"""
    try:
        data = request.json
        success = get_topics_manager().update_topic(topic_id, data)

        if not success:
            return jsonify({
                'success': False,
                'error': 'Topic not found'
            }), 404

        return jsonify({
            'success': True
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/topics/<topic_id>/approve', methods=['POST'])
def approve_topic(topic_id):
    """Approve topic and create project"""
    try:
        # Get topic
        topic = get_topics_manager().get_topic_by_id(topic_id)
        if not topic:
            return jsonify({
                'success': False,
                'error': 'Topic not found'
            }), 404

        # Get cluster details
        cluster = get_cluster_manager().get_cluster_by_id(topic['cluster_id'])
        if not cluster:
            return jsonify({
                'success': False,
                'error': 'Cluster not found'
            }), 404

        # Create project from topic
        project = get_project_manager().create_project(
            title=topic['title'],
            video_type=cluster.get('video_type', 'tutorial'),
            priority=cluster.get('priority', 'MEDIUM'),
            keywords=cluster.get('keywords', [])[:20],  # Use first 20 keywords from cluster
            cluster_name=cluster.get('cluster_name', '')
        )

        # Extract project ID from returned project object
        project_id_str = project.get('id') if isinstance(project, dict) else project

        # Update topic with project ID and approve
        success = get_topics_manager().approve_topic(topic_id, project_id_str)

        return jsonify({
            'success': success,
            'project_id': project_id_str  # Return just the ID string, not the full object
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/topics/<topic_id>/archive', methods=['POST'])
def archive_topic(topic_id):
    """Archive a topic"""
    try:
        success = get_topics_manager().archive_topic(topic_id)

        if not success:
            return jsonify({
                'success': False,
                'error': 'Topic not found'
            }), 404

        return jsonify({
            'success': True
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/topics/<topic_id>', methods=['DELETE'])
def delete_topic(topic_id):
    """Permanently delete a topic"""
    try:
        success = get_topics_manager().delete_topic(topic_id)

        if not success:
            return jsonify({
                'success': False,
                'error': 'Topic not found'
            }), 404

        return jsonify({
            'success': True
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================================================
# API ENDPOINTS - Settings
# ============================================================================

@app.route('/api/settings/api-config', methods=['GET'])
def get_api_config():
    """Get OpenRouter API configuration for active workspace"""
    try:
        from scripts.config import get_workspace_config_path

        # Get active workspace config path
        config_path = get_workspace_config_path('openrouter-config.json')
        config = read_json(config_path, default={})

        return jsonify({
            'success': True,
            'config': {
                'api_key': config.get('api_key', ''),
                'model': config.get('model', 'anthropic/claude-sonnet-4'),
                'max_tokens': config.get('max_tokens', 3000),
                'temperature': config.get('temperature', 0.7),
                'rate_limit': config.get('rate_limit', 10)
            }
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/api-config', methods=['POST'])
def save_api_config():
    """Save OpenRouter API configuration for active workspace"""
    try:
        from scripts.config import get_workspace_config_path
        from scripts.utils import write_json

        data = request.json

        config = {
            'api_key': data.get('api_key', ''),
            'model': data.get('model', 'anthropic/claude-sonnet-4'),
            'max_tokens': data.get('max_tokens', 3000),
            'temperature': data.get('temperature', 0.7),
            'rate_limit': data.get('rate_limit', 10)
        }

        # Save to active workspace config
        config_path = get_workspace_config_path('openrouter-config.json')
        success = write_json(config_path, config)

        if success:
            return jsonify({
                'success': True,
                'message': 'API configuration saved successfully'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to save configuration'
            }), 500

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/test-api', methods=['POST'])
def test_api():
    """Test OpenRouter API connection"""
    try:
        from scripts.api_client import OpenRouterClient

        data = request.json
        api_key = data.get('api_key', '')

        if not api_key:
            return jsonify({
                'success': False,
                'error': 'API key is required'
            }), 400

        # Create temporary client with provided API key
        client = OpenRouterClient()
        client.api_key = api_key

        # Test with simple prompt
        try:
            response = client.generate(
                prompt="Say 'API connection successful!' and nothing else.",
                max_tokens=50,
                temperature=0
            )

            if response and len(response) > 0:
                return jsonify({
                    'success': True,
                    'message': 'API connection successful!'
                })
            else:
                return jsonify({
                    'success': False,
                    'error': 'API returned empty response'
                }), 400

        except Exception as api_error:
            return jsonify({
                'success': False,
                'error': f'API connection failed: {str(api_error)}'
            }), 400

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/prompts', methods=['GET'])
def get_prompts():
    """Get all prompts for active workspace"""
    try:
        from scripts.config import PROMPTS_DIR, get_workspace_config_dir
        import shutil

        prompt_files = [
            # === PHASE 1: TREND DISCOVERY & TOPIC SELECTION ===
            {
                'name': 'Video Analysis (Trends)',
                'file': 'video_analysis_prompt.md',
                'variables': ['VIDEO_COUNT', 'FOCUS', 'USER_CONTEXT', 'VIDEO_DATA_JSON'],
                'category': 'Phase 1: Trend Discovery',
                'phase': 1,
                'order': 1,
                'description': 'Analyzes trending YouTube videos to identify copyable topics with high view potential',
                'when_used': 'Automatically called when you discover trends in the Trends page',
                'model': 'claude-sonnet-4.5',
                'temperature': 0.3,
                'max_tokens': 8000,
                'required_placeholders': ['VIDEO_COUNT', 'FOCUS', 'USER_CONTEXT', 'VIDEO_DATA_JSON'],
                'optional_placeholders': []
            },
            {
                'name': 'Topics Generation',
                'file': 'topics_generation_prompt.md',
                'variables': ['CURRENT_DATE', 'CLUSTER_NAME', 'CLUSTER_KEYWORDS', 'COUNT', 'CUSTOM_INSTRUCTIONS'],
                'category': 'Phase 1: Trend Discovery',
                'phase': 1,
                'order': 2,
                'description': 'Generates specific, clickable video topic ideas from keyword clusters',
                'when_used': 'When you generate topics from a keyword cluster',
                'model': 'claude-sonnet-4.5',
                'temperature': 0.8,
                'max_tokens': 2000,
                'required_placeholders': ['CURRENT_DATE', 'CLUSTER_NAME', 'CLUSTER_KEYWORDS', 'COUNT'],
                'optional_placeholders': ['CUSTOM_INSTRUCTIONS']
            },

            # === PHASE 2: KEYWORD RESEARCH & CLUSTERING ===
            {
                'name': 'Keyword Research',
                'file': 'keyword_research_prompt.md',
                'variables': ['KEYWORDS'],
                'category': 'Phase 2: Keywords & Clustering',
                'phase': 2,
                'order': 1,
                'description': 'Expands seed keywords using AI research to discover related search terms',
                'when_used': 'First step of cluster generation (OLD simple method)',
                'model': 'claude-haiku',
                'temperature': 0.5,
                'max_tokens': 1000,
                'required_placeholders': ['KEYWORDS'],
                'optional_placeholders': []
            },
            {
                'name': 'Cluster Generation (Simple)',
                'file': 'cluster_generation_prompt.md',
                'variables': ['KEYWORDS_JSON'],
                'category': 'Phase 2: Keywords & Clustering',
                'phase': 2,
                'order': 2,
                'description': 'Groups keywords into thematic clusters (OLD simple method)',
                'when_used': 'Second step of cluster generation (OLD simple method)',
                'model': 'claude-haiku',
                'temperature': 0.6,
                'max_tokens': 2000,
                'required_placeholders': ['KEYWORDS_JSON'],
                'optional_placeholders': []
            },
            {
                'name': 'Enhanced Cluster Generation',
                'file': 'enhanced_cluster_generation_prompt.md',
                'variables': ['SEED_KEYWORDS', 'YOUTUBE_TITLES', 'YOUTUBE_TAGS', 'AI_RESEARCH_KEYWORDS', 'CUSTOM_INSTRUCTIONS'],
                'category': 'Phase 2: Keywords & Clustering',
                'phase': 2,
                'order': 3,
                'description': 'Advanced clustering using YouTube data + Perplexity research + Claude synthesis',
                'when_used': 'When you use Enhanced Cluster Generator (recommended method)',
                'model': 'claude-sonnet-4.5',
                'temperature': 0.4,
                'max_tokens': 3000,
                'required_placeholders': ['SEED_KEYWORDS', 'YOUTUBE_TITLES', 'YOUTUBE_TAGS', 'AI_RESEARCH_KEYWORDS'],
                'optional_placeholders': ['CUSTOM_INSTRUCTIONS']
            },

            # === PHASE 3: CONTENT RESEARCH & PLANNING ===
            {
                'name': 'Research Prompt (Simple)',
                'file': 'research_prompt.md',
                'variables': ['TOPIC', 'KEYWORDS', 'EXCLUSIONS'],
                'category': 'Phase 3: Research & Planning',
                'phase': 3,
                'order': 1,
                'description': 'Generates basic research document (OLD simple method - single AI call)',
                'when_used': 'When you click "Generate Research" with simple research engine',
                'model': 'claude-sonnet-3.5',
                'temperature': 0.5,
                'max_tokens': 4000,
                'required_placeholders': ['TOPIC', 'KEYWORDS'],
                'optional_placeholders': ['EXCLUSIONS']
            },
            {
                'name': 'Research Synthesis (Enhanced)',
                'file': 'research_synthesis_prompt.md',
                'variables': ['TOPIC', 'KEYWORDS', 'CLUSTER_KEYWORDS', 'PERPLEXITY_CONTENT', 'SCRAPED_CONTENT', 'M', 'N'],
                'category': 'Phase 3: Research & Planning',
                'phase': 3,
                'order': 2,
                'description': 'Synthesizes Perplexity research + scraped web content into comprehensive research doc',
                'when_used': 'Final step of Enhanced Research Engine (recommended method)',
                'model': 'claude-sonnet-4.5',
                'temperature': 0.3,
                'max_tokens': 8000,
                'required_placeholders': ['TOPIC', 'KEYWORDS', 'PERPLEXITY_CONTENT', 'SCRAPED_CONTENT'],
                'optional_placeholders': ['CLUSTER_KEYWORDS', 'M', 'N']
            },

            # === PHASE 4: CONTENT CREATION ===
            {
                'name': 'Script Generation',
                'file': 'script_tutorial_prompt.md',
                'variables': ['TOPIC', 'DURATION', 'RESEARCH', 'KEYWORDS'],
                'category': 'Phase 4: Content Creation',
                'phase': 4,
                'order': 1,
                'description': 'Generates YouTube video script with timestamps from research',
                'when_used': 'When you click "Generate Script" in a project',
                'model': 'claude-sonnet-4.5',
                'temperature': 0.7,
                'max_tokens': 8000,
                'required_placeholders': ['TOPIC', 'DURATION', 'RESEARCH', 'KEYWORDS'],
                'optional_placeholders': []
            },
            {
                'name': 'Metadata Generation',
                'file': 'metadata_prompt.md',
                'variables': ['TITLE', 'SCRIPT', 'KEYWORDS'],
                'category': 'Phase 4: Content Creation',
                'phase': 4,
                'order': 2,
                'description': 'Generates YouTube title, description, and tags optimized for SEO',
                'when_used': 'When you click "Generate Metadata" in a project',
                'model': 'claude-sonnet-3.5',
                'temperature': 0.8,
                'max_tokens': 2000,
                'required_placeholders': ['TITLE', 'SCRIPT', 'KEYWORDS'],
                'optional_placeholders': []
            },
            {
                'name': 'Prerequisites Extraction',
                'file': 'prerequisites_prompt.md',
                'variables': ['SCRIPT'],
                'category': 'Phase 4: Content Creation',
                'phase': 4,
                'order': 3,
                'description': 'Extracts software/tools/knowledge prerequisites from script',
                'when_used': 'When you click "Extract Prerequisites" in a project',
                'model': 'claude-haiku',
                'temperature': 0.3,
                'max_tokens': 1000,
                'required_placeholders': ['SCRIPT'],
                'optional_placeholders': []
            },

            # === PHASE 5: PRESENTATION & HTML ===
            {
                'name': 'Gamma Presentation Planning',
                'file': 'gamma_presentation_planning_prompt.md',
                'variables': ['PROJECT_TITLE', 'SCRIPT_CONTENT', 'MAX_CARDS', 'IMAGE_MODEL', 'CUSTOM_INSTRUCTIONS', 'PRESENTATION_LENGTH', 'IS_MULTIPART', 'PART_NUMBER', 'TOTAL_PARTS'],
                'category': 'Phase 5: Presentation & HTML',
                'phase': 5,
                'order': 1,
                'description': 'Plans Gamma.app presentation slides from video script',
                'when_used': 'When you click "Generate Gamma Presentation" in a project',
                'model': 'claude-sonnet-4.5',
                'temperature': 0.7,
                'max_tokens': 3000,
                'required_placeholders': ['PROJECT_TITLE', 'SCRIPT_CONTENT', 'MAX_CARDS', 'IMAGE_MODEL', 'PRESENTATION_LENGTH'],
                'optional_placeholders': ['CUSTOM_INSTRUCTIONS', 'IS_MULTIPART', 'PART_NUMBER', 'TOTAL_PARTS']
            },
            {
                'name': 'HTML Master Planning',
                'file': 'html_master_planning_prompt.md',
                'variables': ['TITLE', 'PROJECT_ID', 'SCRIPT_CONTENT', 'SCRIPT_LENGTH', 'SECTION_COUNT', 'AVAILABLE_CLASSES', 'CSS_VARS'],
                'category': 'Phase 5: Presentation & HTML',
                'phase': 5,
                'order': 2,
                'description': 'Analyzes script and creates complete HTML generation plan (sidebar, popups, presentation)',
                'when_used': 'First step when you click "Generate HTML" in a project',
                'model': 'claude-sonnet-3.5',
                'temperature': 0.3,
                'max_tokens': 4000,
                'required_placeholders': ['TITLE', 'PROJECT_ID', 'SCRIPT_CONTENT', 'SCRIPT_LENGTH', 'SECTION_COUNT', 'AVAILABLE_CLASSES', 'CSS_VARS'],
                'optional_placeholders': []
            },
            {
                'name': 'HTML Popup Generation',
                'file': 'html_popup_generation_prompt.md',
                'variables': ['POPUP_TYPE', 'POPUP_TITLE', 'CONTENT_SUMMARY', 'ESTIMATED_WIDTH', 'SOURCE_JSON'],
                'category': 'Phase 5: Presentation & HTML',
                'phase': 5,
                'order': 3,
                'description': 'Generates HTML content for popup reference windows (tables, checklists, tips, etc.)',
                'when_used': 'During HTML generation - creates draggable popup windows',
                'model': 'claude-sonnet-3.5',
                'temperature': 0.4,
                'max_tokens': 2000,
                'required_placeholders': ['POPUP_TYPE', 'POPUP_TITLE', 'CONTENT_SUMMARY', 'ESTIMATED_WIDTH', 'SOURCE_JSON'],
                'optional_placeholders': []
            },
            {
                'name': 'HTML Sidebar Chunk',
                'file': 'html_sidebar_chunk_prompt.md',
                'variables': ['SECTION_COUNT', 'SECTIONS_JSON', 'POPUP_REFERENCES', 'AVAILABLE_CLASSES'],
                'category': 'Phase 5: Presentation & HTML',
                'phase': 5,
                'order': 4,
                'description': 'Generates HTML recording guide sidebar with script sections and talking points',
                'when_used': 'During HTML generation - creates the main recording guide sidebar',
                'model': 'claude-sonnet-3.5',
                'temperature': 0.5,
                'max_tokens': 3000,
                'required_placeholders': ['SECTION_COUNT', 'SECTIONS_JSON', 'POPUP_REFERENCES', 'AVAILABLE_CLASSES'],
                'optional_placeholders': []
            }
        ]

        # Get workspace-specific prompts directory
        workspace_config_dir = get_workspace_config_dir()
        workspace_prompts_dir = workspace_config_dir / 'prompts'
        workspace_prompts_dir.mkdir(parents=True, exist_ok=True)

        prompts = []
        for prompt_info in prompt_files:
            # Try workspace-specific prompt first
            workspace_prompt_path = workspace_prompts_dir / prompt_info['file']

            # If workspace prompt doesn't exist, copy from global default
            if not workspace_prompt_path.exists():
                global_prompt_path = PROMPTS_DIR / prompt_info['file']
                if global_prompt_path.exists():
                    shutil.copy(global_prompt_path, workspace_prompt_path)

            # Read from workspace prompt
            if workspace_prompt_path.exists():
                content = read_markdown(workspace_prompt_path)
                prompts.append({
                    'name': prompt_info['name'],
                    'file': prompt_info['file'],
                    'content': content,
                    'variables': prompt_info['variables']
                })

        return jsonify({
            'success': True,
            'prompts': prompts
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


def get_prompt_metadata(file_name, prompt_files_list):
    """Helper function to get metadata for a prompt file"""
    for prompt in prompt_files_list:
        if prompt['file'] == file_name:
            return prompt
    return None


@app.route('/api/settings/prompts', methods=['POST'])
def save_prompt():
    """Save a prompt with validation"""
    try:
        from scripts.config import get_workspace_config_dir, PROMPTS_DIR
        import re
        import shutil

        data = request.json
        file_name = data.get('file', '')
        content = data.get('content', '')

        if not file_name or not content:
            return jsonify({
                'success': False,
                'error': 'File name and content are required'
            }), 400

        # Get prompt metadata from the prompt_files array
        # We need to reconstruct it here since it's defined in get_prompts()
        prompt_files = [
            {'file': 'video_analysis_prompt.md', 'required_placeholders': ['VIDEO_COUNT', 'FOCUS', 'USER_CONTEXT', 'VIDEO_DATA_JSON'], 'optional_placeholders': []},
            {'file': 'topics_generation_prompt.md', 'required_placeholders': ['CURRENT_DATE', 'CLUSTER_NAME', 'CLUSTER_KEYWORDS', 'COUNT'], 'optional_placeholders': ['CUSTOM_INSTRUCTIONS']},
            {'file': 'keyword_research_prompt.md', 'required_placeholders': ['KEYWORDS'], 'optional_placeholders': []},
            {'file': 'cluster_generation_prompt.md', 'required_placeholders': ['KEYWORDS_JSON'], 'optional_placeholders': []},
            {'file': 'enhanced_cluster_generation_prompt.md', 'required_placeholders': ['SEED_KEYWORDS', 'YOUTUBE_TITLES', 'YOUTUBE_TAGS', 'AI_RESEARCH_KEYWORDS'], 'optional_placeholders': ['CUSTOM_INSTRUCTIONS']},
            {'file': 'research_prompt.md', 'required_placeholders': ['TOPIC', 'KEYWORDS'], 'optional_placeholders': ['EXCLUSIONS']},
            {'file': 'research_synthesis_prompt.md', 'required_placeholders': ['TOPIC', 'KEYWORDS', 'PERPLEXITY_CONTENT', 'SCRAPED_CONTENT'], 'optional_placeholders': ['CLUSTER_KEYWORDS', 'M', 'N']},
            {'file': 'script_tutorial_prompt.md', 'required_placeholders': ['TOPIC', 'DURATION', 'RESEARCH', 'KEYWORDS'], 'optional_placeholders': []},
            {'file': 'metadata_prompt.md', 'required_placeholders': ['TITLE', 'SCRIPT', 'KEYWORDS'], 'optional_placeholders': []},
            {'file': 'prerequisites_prompt.md', 'required_placeholders': ['SCRIPT'], 'optional_placeholders': []},
            {'file': 'gamma_presentation_planning_prompt.md', 'required_placeholders': ['PROJECT_TITLE', 'SCRIPT_CONTENT', 'MAX_CARDS', 'IMAGE_MODEL', 'PRESENTATION_LENGTH'], 'optional_placeholders': ['CUSTOM_INSTRUCTIONS', 'IS_MULTIPART', 'PART_NUMBER', 'TOTAL_PARTS']},
            {'file': 'html_master_planning_prompt.md', 'required_placeholders': ['TITLE', 'PROJECT_ID', 'SCRIPT_CONTENT', 'SCRIPT_LENGTH', 'SECTION_COUNT', 'AVAILABLE_CLASSES', 'CSS_VARS'], 'optional_placeholders': []},
            {'file': 'html_popup_generation_prompt.md', 'required_placeholders': ['POPUP_TYPE', 'POPUP_TITLE', 'CONTENT_SUMMARY', 'ESTIMATED_WIDTH', 'SOURCE_JSON'], 'optional_placeholders': []},
            {'file': 'html_sidebar_chunk_prompt.md', 'required_placeholders': ['SECTION_COUNT', 'SECTIONS_JSON', 'POPUP_REFERENCES', 'AVAILABLE_CLASSES'], 'optional_placeholders': []}
        ]

        # Get metadata for this prompt
        prompt_metadata = get_prompt_metadata(file_name, prompt_files)
        if not prompt_metadata:
            return jsonify({
                'success': False,
                'error': f'Unknown prompt file: {file_name}'
            }), 400

        required_placeholders = prompt_metadata.get('required_placeholders', [])
        optional_placeholders = prompt_metadata.get('optional_placeholders', [])

        # Find all placeholders in content
        found_placeholders = set(re.findall(r'\{([A-Z_]+)\}', content))

        # Check for missing required placeholders
        missing = set(required_placeholders) - found_placeholders
        if missing:
            return jsonify({
                'success': False,
                'error': 'Missing required placeholders',
                'missing_placeholders': list(missing),
                'help': f'Your prompt must include these placeholders: {", ".join(f"{{{p}}}" for p in missing)}'
            }), 400

        # Warn about extra placeholders (not required or optional)
        all_valid = set(required_placeholders + optional_placeholders)
        extra = found_placeholders - all_valid
        warnings = []
        if extra:
            warnings.append(f'Unknown placeholders detected: {", ".join(f"{{{p}}}" for p in extra)}. These may not be replaced by the system.')

        # Save to workspace-specific prompts directory
        workspace_config_dir = get_workspace_config_dir()
        workspace_prompts_dir = workspace_config_dir / 'prompts'
        workspace_prompts_dir.mkdir(parents=True, exist_ok=True)

        # Create backup before overwriting
        prompt_path = workspace_prompts_dir / file_name
        if prompt_path.exists():
            backup_path = workspace_prompts_dir / f'{file_name}.backup'
            shutil.copy2(prompt_path, backup_path)

        # Write new content
        success = write_markdown(prompt_path, content)

        if success:
            response = {
                'success': True,
                'message': f'Prompt {file_name} saved successfully',
                'validation': {
                    'required_found': list(set(required_placeholders) & found_placeholders),
                    'optional_found': list(set(optional_placeholders) & found_placeholders),
                    'extra_found': list(extra)
                }
            }
            if warnings:
                response['warnings'] = warnings
            return jsonify(response)
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to save prompt'
            }), 500

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/prompts/reset', methods=['POST'])
def reset_prompt():
    """Reset a prompt to global default"""
    try:
        from scripts.config import get_workspace_config_dir, PROMPTS_DIR
        import shutil

        data = request.json
        file_name = data.get('file', '')

        if not file_name:
            return jsonify({
                'success': False,
                'error': 'File name is required'
            }), 400

        # Get paths
        workspace_config_dir = get_workspace_config_dir()
        workspace_prompts_dir = workspace_config_dir / 'prompts'
        workspace_prompt_path = workspace_prompts_dir / file_name
        global_prompt_path = PROMPTS_DIR / file_name

        # Check if global default exists
        if not global_prompt_path.exists():
            return jsonify({
                'success': False,
                'error': f'Global default for {file_name} not found'
            }), 404

        # Create backup of current version before reset
        if workspace_prompt_path.exists():
            backup_path = workspace_prompts_dir / f'{file_name}.backup'
            shutil.copy2(workspace_prompt_path, backup_path)

        # Copy from global default
        workspace_prompts_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(global_prompt_path, workspace_prompt_path)

        # Read and return new content
        content = read_markdown(workspace_prompt_path)

        return jsonify({
            'success': True,
            'message': f'Prompt {file_name} reset to default',
            'content': content
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/prompts/validate', methods=['POST'])
def validate_prompt():
    """Validate a prompt without saving"""
    try:
        import re

        data = request.json
        file_name = data.get('file', '')
        content = data.get('content', '')

        if not file_name or not content:
            return jsonify({
                'success': False,
                'error': 'File name and content are required'
            }), 400

        # Get prompt metadata
        prompt_files = [
            {'file': 'video_analysis_prompt.md', 'required_placeholders': ['VIDEO_COUNT', 'FOCUS', 'USER_CONTEXT', 'VIDEO_DATA_JSON'], 'optional_placeholders': []},
            {'file': 'topics_generation_prompt.md', 'required_placeholders': ['CURRENT_DATE', 'CLUSTER_NAME', 'CLUSTER_KEYWORDS', 'COUNT'], 'optional_placeholders': ['CUSTOM_INSTRUCTIONS']},
            {'file': 'keyword_research_prompt.md', 'required_placeholders': ['KEYWORDS'], 'optional_placeholders': []},
            {'file': 'cluster_generation_prompt.md', 'required_placeholders': ['KEYWORDS_JSON'], 'optional_placeholders': []},
            {'file': 'enhanced_cluster_generation_prompt.md', 'required_placeholders': ['SEED_KEYWORDS', 'YOUTUBE_TITLES', 'YOUTUBE_TAGS', 'AI_RESEARCH_KEYWORDS'], 'optional_placeholders': ['CUSTOM_INSTRUCTIONS']},
            {'file': 'research_prompt.md', 'required_placeholders': ['TOPIC', 'KEYWORDS'], 'optional_placeholders': ['EXCLUSIONS']},
            {'file': 'research_synthesis_prompt.md', 'required_placeholders': ['TOPIC', 'KEYWORDS', 'PERPLEXITY_CONTENT', 'SCRAPED_CONTENT'], 'optional_placeholders': ['CLUSTER_KEYWORDS', 'M', 'N']},
            {'file': 'script_tutorial_prompt.md', 'required_placeholders': ['TOPIC', 'DURATION', 'RESEARCH', 'KEYWORDS'], 'optional_placeholders': []},
            {'file': 'metadata_prompt.md', 'required_placeholders': ['TITLE', 'SCRIPT', 'KEYWORDS'], 'optional_placeholders': []},
            {'file': 'prerequisites_prompt.md', 'required_placeholders': ['SCRIPT'], 'optional_placeholders': []},
            {'file': 'gamma_presentation_planning_prompt.md', 'required_placeholders': ['PROJECT_TITLE', 'SCRIPT_CONTENT', 'MAX_CARDS', 'IMAGE_MODEL', 'PRESENTATION_LENGTH'], 'optional_placeholders': ['CUSTOM_INSTRUCTIONS', 'IS_MULTIPART', 'PART_NUMBER', 'TOTAL_PARTS']},
            {'file': 'html_master_planning_prompt.md', 'required_placeholders': ['TITLE', 'PROJECT_ID', 'SCRIPT_CONTENT', 'SCRIPT_LENGTH', 'SECTION_COUNT', 'AVAILABLE_CLASSES', 'CSS_VARS'], 'optional_placeholders': []},
            {'file': 'html_popup_generation_prompt.md', 'required_placeholders': ['POPUP_TYPE', 'POPUP_TITLE', 'CONTENT_SUMMARY', 'ESTIMATED_WIDTH', 'SOURCE_JSON'], 'optional_placeholders': []},
            {'file': 'html_sidebar_chunk_prompt.md', 'required_placeholders': ['SECTION_COUNT', 'SECTIONS_JSON', 'POPUP_REFERENCES', 'AVAILABLE_CLASSES'], 'optional_placeholders': []}
        ]

        prompt_metadata = get_prompt_metadata(file_name, prompt_files)
        if not prompt_metadata:
            return jsonify({
                'success': False,
                'error': f'Unknown prompt file: {file_name}'
            }), 400

        required_placeholders = prompt_metadata.get('required_placeholders', [])
        optional_placeholders = prompt_metadata.get('optional_placeholders', [])

        # Find all placeholders in content
        found_placeholders = set(re.findall(r'\{([A-Z_]+)\}', content))

        # Check for missing required placeholders
        missing = set(required_placeholders) - found_placeholders

        # Check for extra placeholders
        all_valid = set(required_placeholders + optional_placeholders)
        extra = found_placeholders - all_valid

        # Build result
        is_valid = len(missing) == 0
        warnings = []
        errors = []

        if missing:
            errors.append(f'Missing required placeholders: {", ".join(f"{{{p}}}" for p in missing)}')

        if extra:
            warnings.append(f'Unknown placeholders detected: {", ".join(f"{{{p}}}" for p in extra)}. These may not be replaced by the system.')

        return jsonify({
            'success': True,
            'valid': is_valid,
            'validation': {
                'required_found': list(set(required_placeholders) & found_placeholders),
                'required_missing': list(missing),
                'optional_found': list(set(optional_placeholders) & found_placeholders),
                'extra_found': list(extra)
            },
            'errors': errors,
            'warnings': warnings,
            'message': 'Validation complete' if is_valid else 'Validation failed - missing required placeholders'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/channel-preset', methods=['GET'])
def get_channel_preset():
    """Get channel preset for active workspace"""
    try:
        from scripts.config import get_workspace_config_path

        # Get workspace-specific channel preset
        config_path = get_workspace_config_path('channel-preset.json')
        preset = read_json(config_path, default={})

        return jsonify({
            'success': True,
            'preset': {
                'channel_name': preset.get('channel_name', ''),
                'tagline': preset.get('tagline', ''),
                'cta': preset.get('cta', ''),
                'website': preset.get('website', ''),
                'social_links': preset.get('social_links', ''),
                'disclaimer': preset.get('disclaimer', ''),
                'affiliate_disclosure': preset.get('affiliate_disclosure', '')
            }
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/channel-preset', methods=['POST'])
def save_channel_preset():
    """Save channel preset for active workspace"""
    try:
        from scripts.config import get_workspace_config_path
        from scripts.utils import write_json

        data = request.json

        preset = {
            'channel_name': data.get('channel_name', ''),
            'tagline': data.get('tagline', ''),
            'cta': data.get('cta', ''),
            'website': data.get('website', ''),
            'social_links': data.get('social_links', ''),
            'disclaimer': data.get('disclaimer', ''),
            'affiliate_disclosure': data.get('affiliate_disclosure', '')
        }

        # Save to workspace-specific config
        config_path = get_workspace_config_path('channel-preset.json')
        success = write_json(config_path, preset)

        if success:
            return jsonify({
                'success': True,
                'message': 'Channel preset saved successfully'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to save channel preset'
            }), 500

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/exclusions', methods=['GET'])
def get_exclusions():
    """Get global exclusions for active workspace"""
    try:
        from scripts.config import get_workspace_config_path

        # Get workspace-specific exclusions
        config_path = get_workspace_config_path('exclusions.json')
        exclusions = read_json(config_path, default={})

        return jsonify({
            'success': True,
            'exclusions': {
                'topics': exclusions.get('topics', []),
                'tools': exclusions.get('tools', []),
                'keywords': exclusions.get('keywords', [])
            }
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/exclusions', methods=['POST'])
def save_exclusions():
    """Save global exclusions for active workspace"""
    try:
        from scripts.config import get_workspace_config_path
        from scripts.utils import write_json

        data = request.json

        exclusions = {
            'topics': data.get('topics', []),
            'tools': data.get('tools', []),
            'keywords': data.get('keywords', [])
        }

        # Save to workspace-specific config
        config_path = get_workspace_config_path('exclusions.json')
        success = write_json(config_path, exclusions)

        if success:
            return jsonify({
                'success': True,
                'message': 'Exclusions saved successfully'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to save exclusions'
            }), 500

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/export', methods=['GET'])
def export_configuration():
    """Export all configuration as JSON for active workspace"""
    try:
        from scripts.config import get_workspace_config_path, get_workspace_config_dir

        # Get workspace-specific config paths
        api_config_path = get_workspace_config_path('openrouter-config.json')
        channel_preset_path = get_workspace_config_path('channel-preset.json')
        exclusions_path = get_workspace_config_path('exclusions.json')

        configuration = {
            'version': '1.0',
            'exported_at': datetime.now().isoformat(),
            'api_config': read_json(api_config_path, default={}),
            'channel_preset': read_json(channel_preset_path, default={}),
            'exclusions': read_json(exclusions_path, default={}),
            'prompts': {}
        }

        # Export workspace-specific prompts
        workspace_config_dir = get_workspace_config_dir()
        workspace_prompts_dir = workspace_config_dir / 'prompts'
        if workspace_prompts_dir.exists():
            for prompt_file in workspace_prompts_dir.glob('*.md'):
                if prompt_file.name != 'README.md':
                    configuration['prompts'][prompt_file.name] = read_markdown(prompt_file)

        return jsonify({
            'success': True,
            'configuration': configuration
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/import', methods=['POST'])
def import_configuration():
    """Import configuration from JSON to active workspace"""
    try:
        from scripts.config import get_workspace_config_path, get_workspace_config_dir
        from scripts.utils import write_json

        config_data = request.json

        # Validate structure
        if 'version' not in config_data:
            return jsonify({
                'success': False,
                'error': 'Invalid configuration file'
            }), 400

        # Import API config to workspace
        if 'api_config' in config_data:
            api_config_path = get_workspace_config_path('openrouter-config.json')
            write_json(api_config_path, config_data['api_config'])

        # Import channel preset to workspace
        if 'channel_preset' in config_data:
            channel_preset_path = get_workspace_config_path('channel-preset.json')
            write_json(channel_preset_path, config_data['channel_preset'])

        # Import exclusions to workspace
        if 'exclusions' in config_data:
            exclusions_path = get_workspace_config_path('exclusions.json')
            write_json(exclusions_path, config_data['exclusions'])

        # Import prompts to workspace
        if 'prompts' in config_data:
            workspace_config_dir = get_workspace_config_dir()
            workspace_prompts_dir = workspace_config_dir / 'prompts'
            workspace_prompts_dir.mkdir(parents=True, exist_ok=True)

            for file_name, content in config_data['prompts'].items():
                prompt_path = workspace_prompts_dir / file_name
                write_markdown(prompt_path, content)

        return jsonify({
            'success': True,
            'message': 'Configuration imported successfully'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/gamma', methods=['GET'])
def get_gamma_config():
    """Get Gamma API configuration for active workspace"""
    try:
        from scripts.config import get_workspace_config_path

        # Get workspace-specific Gamma config
        config_path = get_workspace_config_path('gamma-config.json')
        config = read_json(config_path, default={})

        return jsonify({
            'success': True,
            'config': {
                'api_key': config.get('api_key', ''),
                'subscription': config.get('subscription', 'pro'),
                'image_model': config.get('image_model', 'flux-1-pro'),
                'export_pdf': config.get('export_pdf', True),
                'export_pptx': config.get('export_pptx', True)
            }
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/gamma', methods=['POST'])
def save_gamma_config():
    """Save Gamma API configuration for active workspace"""
    try:
        from scripts.config import get_workspace_config_path
        from scripts.utils import write_json

        data = request.json

        config = {
            'api_key': data.get('api_key', ''),
            'subscription': data.get('subscription', 'pro'),
            'image_model': data.get('image_model', 'flux-1-pro'),
            'export_pdf': data.get('export_pdf', True),
            'export_pptx': data.get('export_pptx', True)
        }

        # Save to workspace-specific config
        config_path = get_workspace_config_path('gamma-config.json')
        success = write_json(config_path, config)

        if success:
            return jsonify({
                'success': True,
                'message': 'Gamma API configuration saved successfully'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to save Gamma configuration'
            }), 500

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/gamma/test', methods=['POST'])
def test_gamma_connection():
    """Test Gamma API connection by making a simple API call"""
    try:
        import requests

        data = request.json
        api_key = data.get('api_key', '')

        if not api_key:
            return jsonify({
                'success': False,
                'error': 'Gamma API key is required'
            }), 400

        # Test connection with Gamma API
        # We'll make a simple request to verify the API key is valid
        headers = {
            'X-API-KEY': api_key,
            'Content-Type': 'application/json'
        }

        # Use a minimal test request to Gamma API
        # According to docs, we can check if the key is valid by attempting to create a generation
        # with minimal parameters and checking the response
        test_url = 'https://public-api.gamma.app/v0.2/generations'

        # Make a very minimal request just to test authentication
        # Note: This might start a generation, but we'll use minimal content
        test_payload = {
            'inputText': 'Test connection',
            'numCards': 1
        }

        try:
            response = requests.post(
                test_url,
                headers=headers,
                json=test_payload,
                timeout=10
            )

            # Check if we got a valid response
            if response.status_code == 200 or response.status_code == 201:
                # Valid API key - generation started
                return jsonify({
                    'success': True,
                    'message': 'Gamma API connection successful!'
                })
            elif response.status_code == 401:
                return jsonify({
                    'success': False,
                    'error': 'Invalid API key. Please check your Gamma API key.'
                }), 401
            elif response.status_code == 429:
                # Rate limited but key is valid
                return jsonify({
                    'success': True,
                    'message': 'Gamma API key is valid (rate limit reached, but authentication successful)'
                })
            else:
                return jsonify({
                    'success': False,
                    'error': f'Gamma API returned status {response.status_code}: {response.text}'
                }), response.status_code

        except requests.exceptions.Timeout:
            return jsonify({
                'success': False,
                'error': 'Connection timeout. Please check your internet connection.'
            }), 408
        except requests.exceptions.ConnectionError:
            return jsonify({
                'success': False,
                'error': 'Could not connect to Gamma API. Please check your internet connection.'
            }), 503
        except Exception as api_error:
            return jsonify({
                'success': False,
                'error': f'Gamma API connection failed: {str(api_error)}'
            }), 400

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/gamma/usage', methods=['GET'])
def get_gamma_usage():
    """Get Gamma usage statistics for active workspace"""
    try:
        from scripts.config import get_workspace_config_path

        # Get workspace-specific usage stats
        usage_path = get_workspace_config_path('gamma-usage.json')
        usage = read_json(usage_path, default={})

        return jsonify({
            'success': True,
            'usage': {
                'total_generations': usage.get('total_generations', 0),
                'total_credits': usage.get('total_credits', 0),
                'last_generation': usage.get('last_generation'),
                'history': usage.get('history', [])
            }
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================================================
# API ENDPOINTS - YouTube Data API v3 Configuration
# ============================================================================

@app.route('/api/settings/youtube-config', methods=['GET'])
def get_youtube_config():
    """Get YouTube API configuration for active workspace"""
    try:
        from scripts.config import get_workspace_config_path

        # Get workspace-specific YouTube config
        config_path = get_workspace_config_path('youtube-config.json')
        config = read_json(config_path, default={})

        # Return config (safely handle both old single-key and new multi-key format)
        api_keys = []
        if 'api_keys' in config:
            api_keys = config['api_keys']
        elif 'api_key' in config and config['api_key']:
            api_keys = [config['api_key']]

        return jsonify({
            'success': True,
            'config': {
                'api_keys': api_keys,
                'quota_limit': config.get('quota_limit', 10000),
                'rate_limit_rpm': config.get('rate_limit_rpm', 100)
            }
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/youtube-config', methods=['POST'])
def save_youtube_config():
    """Save YouTube API configuration for active workspace"""
    try:
        from scripts.config import get_workspace_config_path

        data = request.json
        api_keys = data.get('api_keys', [])
        quota_limit = data.get('quota_limit', 10000)
        rate_limit_rpm = data.get('rate_limit_rpm', 100)

        if not api_keys or len(api_keys) == 0:
            return jsonify({
                'success': False,
                'error': 'At least one API key is required'
            }), 400

        # Save config
        config_path = get_workspace_config_path('youtube-config.json')
        config = {
            'api_key': api_keys[0],  # Keep backward compatibility
            'api_keys': api_keys,
            'quota_limit': quota_limit,
            'rate_limit_rpm': rate_limit_rpm
        }
        write_json(config_path, config)

        # Also update the backup file for multi-key rotation
        backup_path = get_workspace_config_path('youtube-api-keys-backup.md')
        backup_content = "# YouTube API Keys Backup\n\n"
        backup_content += "Multiple API keys for automatic rotation when quota is exhausted.\n\n"
        for i, key in enumerate(api_keys, 1):
            backup_content += f"**Key**: `{key}`\n\n"

        write_markdown(backup_path, backup_content)

        # Reset TrendFinder to pick up new config
        global trend_finder
        trend_finder = None

        return jsonify({
            'success': True,
            'message': f'YouTube configuration saved with {len(api_keys)} API key(s)'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/youtube-config/test', methods=['POST'])
def test_youtube_connection():
    """Test YouTube API connection by making a simple API call"""
    try:
        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError

        data = request.json
        api_key = data.get('api_key', '')

        if not api_key:
            return jsonify({
                'success': False,
                'error': 'YouTube API key is required'
            }), 400

        try:
            # Build YouTube API client
            youtube = build('youtube', 'v3', developerKey=api_key)

            # Make a simple request to test the API key
            # We'll search for a single video to verify quota and authentication
            request_obj = youtube.search().list(
                part='snippet',
                q='test',
                maxResults=1,
                type='video'
            )
            response = request_obj.execute()

            # If we get here, the API key is valid
            # Try to get quota information (this is approximate)
            return jsonify({
                'success': True,
                'message': 'YouTube API connection successful!',
                'quota_remaining': 'Available (exact quota not accessible via API)'
            })

        except HttpError as e:
            if e.resp.status == 400:
                error_content = json.loads(e.content.decode('utf-8'))
                error_reason = error_content.get('error', {}).get('errors', [{}])[0].get('reason', 'unknown')

                if error_reason == 'keyInvalid':
                    return jsonify({
                        'success': False,
                        'error': 'Invalid API key. Please check your YouTube API key.'
                    }), 401
                elif error_reason == 'quotaExceeded':
                    return jsonify({
                        'success': False,
                        'error': 'API key is valid but quota exceeded for today.'
                    }), 429
                else:
                    return jsonify({
                        'success': False,
                        'error': f'YouTube API error: {error_reason}'
                    }), 400
            elif e.resp.status == 403:
                return jsonify({
                    'success': False,
                    'error': 'YouTube Data API v3 is not enabled for this API key. Enable it in Google Cloud Console.'
                }), 403
            else:
                return jsonify({
                    'success': False,
                    'error': f'YouTube API returned status {e.resp.status}'
                }), e.resp.status

        except Exception as api_error:
            return jsonify({
                'success': False,
                'error': f'YouTube API connection failed: {str(api_error)}'
            }), 400

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/settings/youtube-config/quota', methods=['GET'])
def get_youtube_quota_usage():
    """Get YouTube API quota usage for active workspace"""
    try:
        from scripts.config import get_workspace_config_path

        # Get workspace-specific quota tracking
        quota_path = get_workspace_config_path('youtube-quota.json')
        quota_data = read_json(quota_path, default={})

        # Check if quota data is from today
        today = datetime.now().strftime('%Y-%m-%d')
        if quota_data.get('date') != today:
            # Reset quota for new day
            quota_data = {
                'date': today,
                'quota_used': 0,
                'requests_made': 0
            }

        return jsonify({
            'success': True,
            'quota_used': quota_data.get('quota_used', 0),
            'requests_made': quota_data.get('requests_made', 0),
            'date': quota_data.get('date', today)
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================================================
# API ENDPOINTS - Workspaces
# ============================================================================

@app.route('/api/workspaces', methods=['GET'])
def get_workspaces():
    """Get all workspaces"""
    try:
        workspaces = workspace_manager.get_all_workspaces()
        active_workspace = workspace_manager.get_active_workspace()

        # Get statistics for each workspace
        for workspace in workspaces:
            stats = workspace_manager.get_statistics(workspace['id'])
            workspace['statistics'] = stats

        return jsonify({
            'success': True,
            'workspaces': workspaces,
            'active_workspace': active_workspace
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/workspaces/active', methods=['GET'])
def get_active_workspace():
    """Get active workspace details"""
    try:
        workspace_id = workspace_manager.get_active_workspace()
        workspace = workspace_manager.get_workspace(workspace_id)

        if not workspace:
            return jsonify({
                'success': False,
                'error': 'Active workspace not found'
            }), 404

        # Add statistics
        workspace['statistics'] = workspace_manager.get_statistics(workspace_id)

        return jsonify({
            'success': True,
            'workspace': workspace
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/workspaces', methods=['POST'])
def create_workspace():
    """Create new workspace"""
    try:
        data = request.json

        # Validate required fields
        if not data.get('name'):
            return jsonify({
                'success': False,
                'error': 'Workspace name is required'
            }), 400

        workspace = workspace_manager.create_workspace(
            name=data['name'],
            description=data.get('description', ''),
            color=data.get('color', '#3B82F6'),
            icon=data.get('icon', '🚀')
        )

        if not workspace:
            return jsonify({
                'success': False,
                'error': 'Failed to create workspace'
            }), 500

        return jsonify({
            'success': True,
            'workspace': workspace
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/workspaces/<workspace_id>', methods=['GET'])
def get_workspace_details(workspace_id):
    """Get specific workspace details"""
    try:
        workspace = workspace_manager.get_workspace(workspace_id)

        if not workspace:
            return jsonify({
                'success': False,
                'error': 'Workspace not found'
            }), 404

        # Add statistics
        workspace['statistics'] = workspace_manager.get_statistics(workspace_id)

        return jsonify({
            'success': True,
            'workspace': workspace
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/workspaces/<workspace_id>', methods=['PUT'])
def update_workspace(workspace_id):
    """Update workspace details"""
    try:
        data = request.json

        success = workspace_manager.update_workspace(workspace_id, data)

        if not success:
            return jsonify({
                'success': False,
                'error': 'Workspace not found'
            }), 404

        return jsonify({
            'success': True,
            'message': 'Workspace updated successfully'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/workspaces/<workspace_id>', methods=['DELETE'])
def delete_workspace(workspace_id):
    """Delete workspace"""
    try:
        # Prevent deleting active workspace
        active_workspace = workspace_manager.get_active_workspace()
        if workspace_id == active_workspace:
            return jsonify({
                'success': False,
                'error': 'Cannot delete active workspace. Please switch to another workspace first.'
            }), 400

        success = workspace_manager.delete_workspace(workspace_id)

        if not success:
            return jsonify({
                'success': False,
                'error': 'Workspace not found'
            }), 404

        return jsonify({
            'success': True,
            'message': 'Workspace deleted successfully'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/workspaces/<workspace_id>/activate', methods=['POST'])
def activate_workspace(workspace_id):
    """Switch active workspace"""
    try:
        success = workspace_manager.set_active_workspace(workspace_id)

        if not success:
            return jsonify({
                'success': False,
                'error': 'Workspace not found'
            }), 404

        # Reinitialize managers with new workspace
        global project_manager, cluster_manager, topics_manager
        project_manager = ProjectManager()
        cluster_manager = ClusterManager()
        topics_manager = TopicsManager()

        return jsonify({
            'success': True,
            'message': f'Switched to workspace: {workspace_id}'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/workspaces/<workspace_id>/export', methods=['GET'])
def export_workspace(workspace_id):
    """Export workspace data"""
    try:
        export_data = workspace_manager.export_workspace(workspace_id)

        if not export_data:
            return jsonify({
                'success': False,
                'error': 'Failed to export workspace'
            }), 500

        return jsonify({
            'success': True,
            'export': export_data
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/workspaces/import', methods=['POST'])
def import_workspace():
    """Import workspace from export data"""
    try:
        data = request.json

        if not data.get('export_data'):
            return jsonify({
                'success': False,
                'error': 'Export data is required'
            }), 400

        workspace = workspace_manager.import_workspace(data['export_data'])

        if not workspace:
            return jsonify({
                'success': False,
                'error': 'Failed to import workspace'
            }), 500

        return jsonify({
            'success': True,
            'workspace': workspace,
            'message': 'Workspace imported successfully'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================================================
# Static File Serving
# ============================================================================

@app.route('/projects/<project_id>/<path:filename>')
def serve_project_file(project_id, filename):
    """Serve project files (HTML, screenshots, etc.)"""
    project_dir = get_project_manager().get_project_dir(project_id)
    return send_from_directory(project_dir, filename)


# ============================================================================
# TREND FINDER
# ============================================================================

@app.route('/trends')
def trends_page():
    """Render Trend Finder page"""
    return render_template('trends_v2.html')


@app.route('/api/trends/scan', methods=['POST'])
def scan_trends():
    """
    Scan for trending videos using TrendFinder (dual-mode)

    Request body:
    {
        "keyword": "ai tools",      // Optional - if empty, uses discovery mode
        "timeframe": "7d",          // 24h, 7d, or 30d
        "max_videos": 300           // Number of videos to fetch
    }

    TWO MODES:
    1. Keyword mode: Provide keyword to search for specific topic
    2. Discovery mode: Leave keyword empty to search across "Things I Like" topics
    """
    try:
        finder = get_trend_finder()
        data = request.json
        keyword = data.get('keyword', '').strip()

        timeframe = data.get('timeframe', '7d')
        max_videos = data.get('max_videos', 300)

        mode = "Discovery" if not keyword else f"Keyword: {keyword}"
        main_logger.info(f"[Trends] Scan starting - Mode: {mode}, Timeframe: {timeframe}")

        result = finder.find_trends_simple(
            keyword=keyword if keyword else None,
            timeframe=timeframe,
            max_videos=max_videos
        )

        if result.get('success'):
            main_logger.info(f"[Trends] Scan complete: {result.get('total_videos', 0)} videos found")
            return jsonify({'success': True, 'result': result})
        else:
            error_logger.error(f"[Trends] Scan failed: {result.get('error')}")
            return jsonify({'success': False, 'error': result.get('error')}), 500

    except ValueError as e:
        # YouTube API key not configured
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        log_error(e, "[Trends] Scan failed with exception")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/trends/favorites', methods=['GET'])
def get_favorites():
    """Get all favorited videos"""
    try:
        finder = get_trend_finder()
        favorites = finder.get_favorites()
        return jsonify({'success': True, 'favorites': favorites})
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        log_error(e, "[Trends] Failed to get favorites")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/trends/favorites', methods=['POST'])
def add_favorite():
    """
    Add/remove a video to favorites

    Request body:
    {
        "video": {
            "video_id": "xyz123",
            "title": "...",
            "channel": "...",
            "views": 100000,
            "published": "2 days ago",
            "url": "https://..."
        },
        "action": "add" or "remove"
    }
    """
    try:
        finder = get_trend_finder()
        data = request.json
        video = data.get('video')
        action = data.get('action', 'add')

        if not video:
            return jsonify({'success': False, 'error': 'Video data required'}), 400

        if action == 'add':
            finder.add_favorite(video)
            return jsonify({'success': True, 'message': 'Added to favorites'})
        elif action == 'remove':
            finder.remove_favorite(video.get('video_id'))
            return jsonify({'success': True, 'message': 'Removed from favorites'})
        else:
            return jsonify({'success': False, 'error': 'Invalid action'}), 400

    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        log_error(e, "[Trends] Failed to update favorites")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/trends/discover-topics', methods=['GET'])
def get_discovered_topics():
    """Get the last discovered topics from saved file"""
    try:
        finder = get_trend_finder()
        result = finder.get_last_discovered_topics()

        if result.get('success'):
            return jsonify(result)
        else:
            return jsonify(result), 404
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        log_error(e, "[Trends] Failed to get discovered topics")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/trends/discover-topics', methods=['POST'])
def discover_topics():
    """
    Discover trending topics using Perplexity AI

    Request body:
    {
        "interests": ["AI", "automation", "productivity"],  // Optional custom interests
        "use_things_i_like": true  // Optional: use saved preferences
    }
    """
    try:
        finder = get_trend_finder()
        data = request.json or {}

        # Get custom interests or use saved preferences
        interests = data.get('interests', [])
        use_things_i_like = data.get('use_things_i_like', False)

        # If use_things_i_like is enabled, load preferences and extract interests
        if use_things_i_like and not interests:
            things_i_like = finder.get_things_i_like()
            if things_i_like:
                # TODO: Parse interests from "Things I Like" text
                # For now, just use defaults
                main_logger.info(f"[Trends] Using 'Things I Like' preferences for discovery")
            else:
                main_logger.info(f"[Trends] No 'Things I Like' preferences found, using defaults")

        main_logger.info(f"[Trends] Discovering topics for interests: {interests if interests else 'defaults'}")

        result = finder.discover_trending_topics(interests=interests)

        if result.get('success'):
            main_logger.info(f"[Trends] Topic discovery complete: {result.get('topics_returned')} unique topics from {result.get('successful_searches')}/{result.get('total_searches')} searches")
            return jsonify(result)  # Return full result with all stats
        else:
            error_logger.error(f"[Trends] Topic discovery failed: {result.get('error')}")
            return jsonify({'success': False, 'error': result.get('error')}), 500

    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        log_error(e, "[Trends] Topic discovery failed with exception")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/trends/favorite-topics', methods=['GET'])
def get_favorite_topics():
    """Get all favorited topics"""
    try:
        finder = get_trend_finder()
        favorite_topics = finder.get_favorite_topics()
        return jsonify({'success': True, 'topics': favorite_topics, 'favorites': favorite_topics})  # Return both for compatibility
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        log_error(e, "[Trends] Failed to get favorite topics")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/trends/favorite-topics', methods=['POST'])
def manage_favorite_topic():
    """
    Add/remove a topic to favorites

    Request body:
    {
        "topic": {
            "keyword": "AI video editing tools",
            "description": "...",
            "confidence": "high"
        },
        "action": "add" or "remove"
    }
    """
    try:
        finder = get_trend_finder()
        data = request.json
        topic = data.get('topic')
        action = data.get('action', 'add')

        if not topic:
            return jsonify({'success': False, 'error': 'Topic data required'}), 400

        if action == 'add':
            finder.add_favorite_topic(topic)
            return jsonify({'success': True, 'message': 'Topic added to favorites'})
        elif action == 'remove':
            finder.remove_favorite_topic(topic.get('keyword'))
            return jsonify({'success': True, 'message': 'Topic removed from favorites'})
        else:
            return jsonify({'success': False, 'error': 'Invalid action'}), 400

    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        log_error(e, "[Trends] Failed to manage favorite topics")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/settings/things-i-like', methods=['GET'])
def get_things_i_like():
    """Get 'Things I Like' preferences for Claude AI filtering"""
    try:
        finder = get_trend_finder()
        config = finder.get_things_i_like_config()
        return jsonify({'success': True, 'config': config})
    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        log_error(e, "[Trends] Failed to get Things I Like settings")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/settings/things-i-like', methods=['POST'])
def save_things_i_like():
    """
    Save 'Things I Like' preferences

    Request body:
    {
        "keywords": ["AI tools", "marketing automation", ...],
        "content_style": "tutorials",
        "audience_level": "intermediate",
        "notes": "Marketing agency owner..."
    }
    """
    try:
        data = request.json

        # Validate data
        if not isinstance(data.get('keywords'), list):
            return jsonify({'success': False, 'error': 'Keywords must be a list'}), 400

        # Save to JSON config file
        config_path = Path(f"workspaces/default/config/things-i-like.json")
        config_path.parent.mkdir(parents=True, exist_ok=True)

        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)

        main_logger.info(f"[Settings] Saved Things I Like config: {len(data.get('keywords', []))} keywords")
        return jsonify({'success': True, 'message': 'Preferences saved'})

    except ValueError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        log_error(e, "[Trends] Failed to save Things I Like settings")
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# Error Handlers
# ============================================================================

@app.errorhandler(404)
def not_found(e):
    return jsonify({
        'success': False,
        'error': 'Not found'
    }), 404


@app.errorhandler(500)
def server_error(e):
    return jsonify({
        'success': False,
        'error': 'Internal server error'
    }), 500


# ============================================================================
# Main
# ============================================================================

if __name__ == '__main__':
    from scripts.logger import LOGS_DIR

    today = datetime.now().strftime("%Y-%m-%d")

    print("\n" + "="*60)
    print("YouTube Video Pipeline Engine - Dashboard")
    print("="*60)
    print("\nStarting server...")
    print("Dashboard URL: http://localhost:5000")
    print(f"\nLogs Directory: {LOGS_DIR.absolute()}")
    print(f"API Logs: {LOGS_DIR / 'api.log'}")
    print(f"Error Logs: {LOGS_DIR / 'errors.log'}")
    print(f"Main Logs: {LOGS_DIR / f'app_{today}.log'}")
    print("\nPress Ctrl+C to stop\n")

    main_logger.info("Server starting...")

    app.run(debug=True, host='0.0.0.0', port=5000)
