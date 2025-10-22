"""
Configuration Manager for YouTube Video Pipeline Engine
Handles environment variables, paths, and settings for both local and Railway deployment
"""

import os
import json
from pathlib import Path

# Base directory (works locally AND on Railway)
BASE_DIR = Path(__file__).resolve().parent.parent

# Workspaces
WORKSPACES_DIR = BASE_DIR / 'workspaces'
WORKSPACE_REGISTRY_PATH = WORKSPACES_DIR / 'workspace-registry.json'

# Legacy directory paths (for backwards compatibility)
PROJECTS_DIR = BASE_DIR / 'projects'
PROJECTS_ARCHIVED_DIR = PROJECTS_DIR / '_archived'
TEMPLATES_DIR = BASE_DIR / 'templates'
CONFIG_DIR = BASE_DIR / 'config'
KEYWORD_RESEARCH_DIR = BASE_DIR / 'keyword-research'
KEYWORDS_DIR = KEYWORD_RESEARCH_DIR  # Alias for compatibility
APP_DIR = BASE_DIR / 'app'
SCRIPTS_DIR = BASE_DIR / 'scripts'
PROMPTS_DIR = BASE_DIR / 'prompts'
TOPICS_DIR = BASE_DIR / 'topics'

# Ensure critical directories exist
WORKSPACES_DIR.mkdir(parents=True, exist_ok=True)
for directory in [TEMPLATES_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# Legacy config file paths (kept for backwards compatibility)
PROJECT_REGISTRY_PATH = PROJECTS_DIR / 'project-registry.json'
OPENROUTER_CONFIG_PATH = CONFIG_DIR / 'openrouter-config.json'
OPENROUTER_CONFIG_FILE = OPENROUTER_CONFIG_PATH  # Alias
CHANNEL_PRESET_PATH = CONFIG_DIR / 'channel-preset.json'
CHANNEL_PRESET_FILE = CHANNEL_PRESET_PATH  # Alias
EXCLUSIONS_PATH = CONFIG_DIR / 'exclusions.json'
EXCLUSIONS_FILE = EXCLUSIONS_PATH  # Alias
TOPICS_FILE = TOPICS_DIR / 'topics.json'


# ============================================================================
# WORKSPACE-AWARE CONFIGURATION
# ============================================================================

def get_active_workspace_id() -> str:
    """
    Get the currently active workspace ID.

    Returns:
        str: Active workspace ID (defaults to 'default')
    """
    if not WORKSPACE_REGISTRY_PATH.exists():
        return 'default'

    try:
        with open(WORKSPACE_REGISTRY_PATH, 'r', encoding='utf-8') as f:
            registry = json.load(f)
            return registry.get('active_workspace', 'default')
    except Exception as e:
        print(f"[WARNING] Failed to read workspace registry: {e}")
        return 'default'


def get_workspace_dir(workspace_id: str = None) -> Path:
    """
    Get the directory for a specific workspace.

    Args:
        workspace_id: Workspace ID (uses active workspace if None)

    Returns:
        Path: Workspace directory
    """
    if workspace_id is None:
        workspace_id = get_active_workspace_id()

    workspace_dir = WORKSPACES_DIR / workspace_id
    workspace_dir.mkdir(parents=True, exist_ok=True)
    return workspace_dir


def get_workspace_projects_dir(workspace_id: str = None) -> Path:
    """Get projects directory for workspace"""
    workspace_dir = get_workspace_dir(workspace_id)
    projects_dir = workspace_dir / 'projects'
    projects_dir.mkdir(parents=True, exist_ok=True)
    (projects_dir / '_archived').mkdir(parents=True, exist_ok=True)
    return projects_dir


def get_workspace_config_dir(workspace_id: str = None) -> Path:
    """Get config directory for workspace"""
    workspace_dir = get_workspace_dir(workspace_id)
    config_dir = workspace_dir / 'config'
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


def get_workspace_config_path(config_file: str, workspace_id: str = None) -> Path:
    """
    Get path to a config file in workspace.

    Args:
        config_file: Config filename (e.g., 'openrouter-config.json')
        workspace_id: Workspace ID (uses active if None)

    Returns:
        Path: Full path to config file
    """
    config_dir = get_workspace_config_dir(workspace_id)
    return config_dir / config_file


def get_workspace_project_registry_path(workspace_id: str = None) -> Path:
    """Get project registry path for workspace"""
    return get_workspace_dir(workspace_id) / 'project-registry.json'


def get_workspace_clusters_path(workspace_id: str = None) -> Path:
    """Get clusters.json path for workspace"""
    return get_workspace_dir(workspace_id) / 'clusters.json'


def get_workspace_topics_path(workspace_id: str = None) -> Path:
    """Get topics-registry.json path for workspace"""
    return get_workspace_dir(workspace_id) / 'topics-registry.json'

# Template file paths
MAIN_STYLE_CSS_PATH = TEMPLATES_DIR / 'main-style.css'
SIDEBAR_TEMPLATE_PATH = TEMPLATES_DIR / 'sidebar-template.html'
PRESENTATION_TEMPLATE_PATH = TEMPLATES_DIR / 'presentation-template.html'


def load_json_config(file_path, default=None):
    """
    Load JSON configuration file with error handling.

    Args:
        file_path: Path to JSON file
        default: Default value if file doesn't exist or has errors

    Returns:
        Parsed JSON data or default value
    """
    try:
        if not file_path.exists():
            if default is not None:
                return default
            raise FileNotFoundError(f"Config file not found: {file_path}")

        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"[ERROR] Failed to parse JSON from {file_path}: {e}")
        if default is not None:
            return default
        raise
    except Exception as e:
        print(f"[ERROR] Failed to load config from {file_path}: {e}")
        if default is not None:
            return default
        raise


def save_json_config(file_path, data):
    """
    Save JSON configuration file with error handling.

    Args:
        file_path: Path to JSON file
        data: Data to save (will be JSON serialized)

    Returns:
        bool: True if successful, False otherwise
    """
    try:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"[ERROR] Failed to save config to {file_path}: {e}")
        return False


# OpenRouter API Configuration
def get_openrouter_config(workspace_id: str = None):
    """
    Get OpenRouter API configuration for workspace.
    Prioritizes environment variable over config file (for Railway deployment).

    Args:
        workspace_id: Workspace ID (uses active workspace if None)

    Returns:
        dict: OpenRouter configuration
    """
    config_path = get_workspace_config_path('openrouter-config.json', workspace_id)
    config = load_json_config(config_path, default={})

    # Override with environment variables if present (Railway deployment)
    # Use config directly (flat structure) instead of nested 'api' key
    return {
        'api_key': os.getenv('OPENROUTER_API_KEY', config.get('api_key', '')),
        'base_url': os.getenv('OPENROUTER_BASE_URL', config.get('base_url', 'https://openrouter.ai/api/v1')),
        'model': os.getenv('OPENROUTER_MODEL', config.get('model', 'anthropic/claude-sonnet-4.5')),
        'max_tokens': int(os.getenv('OPENROUTER_MAX_TOKENS', config.get('max_tokens', 4000))),
        'temperature': float(os.getenv('OPENROUTER_TEMPERATURE', config.get('temperature', 0.7))),
    }


def get_rate_limiting_config(workspace_id: str = None):
    """
    Get rate limiting configuration for workspace.

    Args:
        workspace_id: Workspace ID (uses active workspace if None)

    Returns:
        dict: Rate limiting settings
    """
    config_path = get_workspace_config_path('openrouter-config.json', workspace_id)
    config = load_json_config(config_path, default={})
    rate_limiting = config.get('rate_limiting', {})

    return {
        'requests_per_minute': int(os.getenv('RATE_LIMIT_RPM', rate_limiting.get('requests_per_minute', 10))),
        'retry_attempts': int(os.getenv('RETRY_ATTEMPTS', rate_limiting.get('retry_attempts', 3))),
        'retry_delay_seconds': int(os.getenv('RETRY_DELAY', rate_limiting.get('retry_delay_seconds', 2))),
    }


def get_channel_preset(workspace_id: str = None):
    """
    Get YouTube channel preset configuration for workspace.

    Args:
        workspace_id: Workspace ID (uses active workspace if None)

    Returns:
        dict: Channel preset data
    """
    config_path = get_workspace_config_path('channel-preset.json', workspace_id)
    config = load_json_config(config_path, default={})
    return config.get('channel', {})


def get_exclusions(workspace_id: str = None):
    """
    Get global and project-specific exclusions for workspace.

    Args:
        workspace_id: Workspace ID (uses active workspace if None)

    Returns:
        dict: Exclusions configuration
    """
    config_path = get_workspace_config_path('exclusions.json', workspace_id)
    return load_json_config(config_path, default={
        'global_exclusions': {
            'tools': [],
            'topics': [],
            'keywords': []
        },
        'project_specific': {}
    })


def get_environment():
    """
    Get current environment (local or production).

    Returns:
        str: 'local' or 'production'
    """
    return os.getenv('ENVIRONMENT', 'local')


def is_production():
    """
    Check if running in production environment (Railway).

    Returns:
        bool: True if production, False if local
    """
    return get_environment() == 'production'


# Validation
def validate_config():
    """
    Validate configuration files and environment.

    Returns:
        tuple: (bool: is_valid, list: error_messages)
    """
    errors = []

    # Check critical directories
    if not PROJECTS_DIR.exists():
        errors.append(f"Projects directory missing: {PROJECTS_DIR}")

    if not TEMPLATES_DIR.exists():
        errors.append(f"Templates directory missing: {TEMPLATES_DIR}")

    # Check OpenRouter API key
    openrouter_config = get_openrouter_config()
    if not openrouter_config.get('api_key'):
        errors.append("OpenRouter API key not configured. Set OPENROUTER_API_KEY environment variable or update config/openrouter-config.json")

    # Check template files exist
    if not SIDEBAR_TEMPLATE_PATH.exists():
        errors.append(f"Sidebar template missing: {SIDEBAR_TEMPLATE_PATH}")

    if not PRESENTATION_TEMPLATE_PATH.exists():
        errors.append(f"Presentation template missing: {PRESENTATION_TEMPLATE_PATH}")

    # Check project registry exists
    if not PROJECT_REGISTRY_PATH.exists():
        # Create default registry if missing
        default_registry = {
            "version": "1.0",
            "last_updated": "",
            "projects": []
        }
        save_json_config(PROJECT_REGISTRY_PATH, default_registry)
        print(f"[INFO] Created default project registry at {PROJECT_REGISTRY_PATH}")

    return (len(errors) == 0, errors)


# Print configuration summary (for debugging)
def print_config_summary():
    """
    Print configuration summary for debugging.
    """
    print("\n" + "="*60)
    print("YouTube Pipeline Engine - Configuration Summary")
    print("="*60)
    print(f"Environment: {get_environment()}")
    print(f"Base Directory: {BASE_DIR}")
    print(f"Projects Directory: {PROJECTS_DIR}")
    print(f"Templates Directory: {TEMPLATES_DIR}")
    print("")

    openrouter_config = get_openrouter_config()
    print("OpenRouter API:")
    print(f"  Model: {openrouter_config['model']}")
    print(f"  API Key: {'*' * 20 + openrouter_config['api_key'][-8:] if openrouter_config['api_key'] else 'NOT SET'}")
    print(f"  Base URL: {openrouter_config['base_url']}")
    print("")

    rate_config = get_rate_limiting_config()
    print("Rate Limiting:")
    print(f"  Requests/min: {rate_config['requests_per_minute']}")
    print(f"  Retry attempts: {rate_config['retry_attempts']}")
    print("")

    is_valid, errors = validate_config()
    if is_valid:
        print("[OK] Configuration is valid!")
    else:
        print("[ERROR] Configuration errors:")
        for error in errors:
            print(f"  - {error}")

    print("="*60 + "\n")


# Run validation on import (optional - can be disabled for production)
if __name__ == '__main__':
    # Only run when executed directly
    print_config_summary()
