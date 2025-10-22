"""
Utility Functions for YouTube Video Pipeline Engine
File I/O, backups, validation, and helper functions
"""

import os
import json
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List
import shutil


def slugify(text: str) -> str:
    """
    Convert text to URL-friendly slug.

    Args:
        text: Text to convert

    Returns:
        Slugified text (lowercase, hyphens, no special chars)

    Example:
        >>> slugify("Sora AI Complete Guide")
        'sora-ai-complete-guide'
    """
    # Convert to lowercase
    text = text.lower()
    # Remove special characters
    text = re.sub(r'[^\w\s-]', '', text)
    # Replace spaces and underscores with hyphens
    text = re.sub(r'[-\s]+', '-', text)
    # Remove leading/trailing hyphens
    text = text.strip('-')
    return text


def get_timestamp() -> str:
    """
    Get current timestamp in YYYY-MM-DD_HH-MM-SS format.

    Returns:
        Formatted timestamp string
    """
    return datetime.now().strftime('%Y-%m-%d_%H-%M-%S')


def get_date() -> str:
    """
    Get current date in YYYY-MM-DD format.

    Returns:
        Formatted date string
    """
    return datetime.now().strftime('%Y-%m-%d')


def read_json(file_path: Path, default: Any = None) -> Any:
    """
    Read JSON file with error handling.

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
            raise FileNotFoundError(f"File not found: {file_path}")

        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"[ERROR] Failed to parse JSON from {file_path}: {e}")
        if default is not None:
            return default
        raise
    except Exception as e:
        print(f"[ERROR] Failed to read file {file_path}: {e}")
        if default is not None:
            return default
        raise


def write_json(file_path: Path, data: Any, indent: int = 2) -> bool:
    """
    Write JSON file with error handling.

    Args:
        file_path: Path to JSON file
        data: Data to write (will be JSON serialized)
        indent: JSON indentation (default: 2)

    Returns:
        bool: True if successful, False otherwise
    """
    try:
        # Ensure parent directory exists
        file_path.parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"[ERROR] Failed to write JSON to {file_path}: {e}")
        return False


def read_markdown(file_path: Path, default: str = "") -> str:
    """
    Read markdown file with error handling.

    Args:
        file_path: Path to markdown file
        default: Default value if file doesn't exist

    Returns:
        File contents as string
    """
    try:
        if not file_path.exists():
            return default

        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        print(f"[ERROR] Failed to read markdown from {file_path}: {e}")
        return default


def write_markdown(file_path: Path, content: str) -> bool:
    """
    Write markdown file with error handling.

    Args:
        file_path: Path to markdown file
        content: Markdown content to write

    Returns:
        bool: True if successful, False otherwise
    """
    try:
        # Ensure parent directory exists
        file_path.parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return True
    except Exception as e:
        print(f"[ERROR] Failed to write markdown to {file_path}: {e}")
        return False


def backup_file(file_path: Path, backup_dir: Optional[Path] = None) -> Optional[Path]:
    """
    Create a timestamped backup of a file.

    Args:
        file_path: Path to file to backup
        backup_dir: Directory to store backups (default: same dir as file)

    Returns:
        Path to backup file if successful, None otherwise
    """
    try:
        if not file_path.exists():
            print(f"[WARNING] Cannot backup non-existent file: {file_path}")
            return None

        # Determine backup directory
        if backup_dir is None:
            backup_dir = file_path.parent / 'backups'

        # Ensure backup directory exists
        backup_dir.mkdir(parents=True, exist_ok=True)

        # Create backup filename with timestamp
        timestamp = get_timestamp()
        backup_filename = f"{file_path.stem}_{timestamp}{file_path.suffix}"
        backup_path = backup_dir / backup_filename

        # Copy file to backup location
        shutil.copy2(file_path, backup_path)

        print(f"[OK] Backup created: {backup_path}")
        return backup_path

    except Exception as e:
        print(f"[ERROR] Failed to backup {file_path}: {e}")
        return None


def load_prompt_template(prompt_name: str, variables: Optional[Dict[str, str]] = None) -> str:
    """
    Load a prompt template from the prompts/ folder and replace variables.

    Args:
        prompt_name: Name of prompt file (e.g., "research_prompt")
        variables: Dictionary of variables to replace (e.g., {"TOPIC": "Sora AI"})

    Returns:
        Processed prompt string with variables replaced

    Example:
        >>> prompt = load_prompt_template("research_prompt", {"TOPIC": "Sora AI", "KEYWORDS": "ai video"})
    """
    from scripts.config import BASE_DIR

    # Build path to prompt file
    prompt_path = BASE_DIR / 'prompts' / f'{prompt_name}.md'

    # Read prompt template
    prompt_template = read_markdown(prompt_path)

    if not prompt_template:
        raise FileNotFoundError(f"Prompt template not found: {prompt_path}")

    # Prepend current date context to help AI with temporal awareness
    current_date = datetime.now().strftime('%B %d, %Y')  # e.g., "October 12, 2025"
    date_context = f"IMPORTANT: Today's date is {current_date}. Use this date for all temporal references, trends, and recent events.\n\n"
    prompt_template = date_context + prompt_template

    # Replace variables if provided
    if variables:
        for key, value in variables.items():
            placeholder = f'{{{key}}}'  # {VARIABLE}
            prompt_template = prompt_template.replace(placeholder, str(value))

    return prompt_template


def clean_backups(backup_dir: Path, keep_count: int = 5) -> int:
    """
    Clean old backups, keeping only the most recent N files.

    Args:
        backup_dir: Directory containing backups
        keep_count: Number of recent backups to keep (default: 5)

    Returns:
        Number of backups deleted
    """
    try:
        if not backup_dir.exists():
            return 0

        # Get all files in backup directory
        backups = list(backup_dir.glob('*'))

        if len(backups) <= keep_count:
            return 0

        # Sort by modification time (newest first)
        backups.sort(key=lambda p: p.stat().st_mtime, reverse=True)

        # Delete old backups (keep only keep_count newest)
        deleted_count = 0
        for backup_path in backups[keep_count:]:
            backup_path.unlink()
            deleted_count += 1

        print(f"[OK] Cleaned {deleted_count} old backups from {backup_dir}")
        return deleted_count

    except Exception as e:
        print(f"[ERROR] Failed to clean backups in {backup_dir}: {e}")
        return 0


def validate_file_structure(project_dir: Path) -> tuple[bool, List[str]]:
    """
    Validate that a project directory has the expected structure.

    Args:
        project_dir: Path to project directory

    Returns:
        tuple: (is_valid: bool, errors: List[str])
    """
    errors = []

    # Check if project directory exists
    if not project_dir.exists():
        errors.append(f"Project directory does not exist: {project_dir}")
        return (False, errors)

    # Expected files
    expected_files = ['config.json']

    for filename in expected_files:
        file_path = project_dir / filename
        if not file_path.exists():
            errors.append(f"Missing file: {filename}")

    # Expected subdirectories
    expected_dirs = ['screenshots', 'assets', 'backups']

    for dirname in expected_dirs:
        dir_path = project_dir / dirname
        if not dir_path.exists():
            # Create missing directories automatically
            dir_path.mkdir(parents=True, exist_ok=True)
            print(f"[OK] Created missing directory: {dirname}")

    return (len(errors) == 0, errors)


def calculate_duration_minutes(script_content: str) -> Optional[float]:
    """
    Estimate video duration from script content.
    Assumes average speaking speed of 150 words per minute.

    Args:
        script_content: Full script text

    Returns:
        Estimated duration in minutes, or None if unable to calculate
    """
    try:
        # Count words
        word_count = len(script_content.split())

        # Calculate duration (150 words per minute)
        duration_minutes = word_count / 150

        return round(duration_minutes, 1)

    except Exception as e:
        print(f"[ERROR] Failed to calculate duration: {e}")
        return None


def format_duration(minutes: float) -> str:
    """
    Format duration in minutes to human-readable string.

    Args:
        minutes: Duration in minutes

    Returns:
        Formatted string (e.g., "5-10 minutes", "30 minutes")
    """
    if minutes < 5:
        return "Under 5 minutes"
    elif minutes < 10:
        return "5-10 minutes"
    elif minutes < 15:
        return "10-15 minutes"
    elif minutes < 20:
        return "15-20 minutes"
    elif minutes < 30:
        return "20-30 minutes"
    else:
        return f"{int(minutes)} minutes"


def extract_timestamps_from_script(script_content: str) -> List[Dict[str, str]]:
    """
    Extract timestamps and section names from script.

    Args:
        script_content: Full script markdown content

    Returns:
        List of dicts with 'timestamp' and 'title' keys

    Example:
        >>> timestamps = extract_timestamps_from_script(script)
        [{'timestamp': '00:00', 'title': 'Intro'}, {'timestamp': '02:30', 'title': 'Features'}]
    """
    timestamps = []

    # Pattern: ## [00:00] Section Title
    pattern = r'##\s*\[(\d{2}:\d{2})\]\s*(.+?)(?:\s*\(.*?\))?$'

    for line in script_content.split('\n'):
        match = re.match(pattern, line.strip())
        if match:
            timestamp = match.group(1)
            title = match.group(2).strip()
            timestamps.append({
                'timestamp': timestamp,
                'title': title
            })

    return timestamps


def ensure_directory(dir_path: Path) -> bool:
    """
    Ensure a directory exists, create if it doesn't.

    Args:
        dir_path: Path to directory

    Returns:
        bool: True if directory exists or was created successfully
    """
    try:
        dir_path.mkdir(parents=True, exist_ok=True)
        return True
    except Exception as e:
        print(f"[ERROR] Failed to create directory {dir_path}: {e}")
        return False


# Test utility functions
if __name__ == '__main__':
    print("Testing utility functions...")
    print(f"Slug: {slugify('Sora AI Complete Guide')}")
    print(f"Timestamp: {get_timestamp()}")
    print(f"Date: {get_date()}")
    print(f"Duration format: {format_duration(17.5)}")
    print("\n[OK] Utility functions working!")
