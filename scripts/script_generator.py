"""
Script Generator for YouTube Video Pipeline Engine
Generates video scripts from research using AI
"""

from pathlib import Path
from typing import Optional, List, Dict, Any
import re

from scripts.config import get_exclusions
from scripts.api_client import OpenRouterClient
from scripts.project_manager import ProjectManager
from scripts.utils import write_markdown, backup_file, get_date, read_markdown


class ScriptGenerator:
    """
    Generates video scripts from research using AI.
    Supports multiple video types: tutorial, review, comparison, listicle.
    """

    # Video type to prompt template mapping
    PROMPT_TEMPLATES = {
        'tutorial': 'script_tutorial_prompt',
        'review': 'script_review_prompt',
        'comparison': 'script_comparison_prompt',
        'listicle': 'script_listicle_prompt'
    }

    def __init__(self):
        """Initialize script generator"""
        self.api_client = OpenRouterClient(require_api_key=False)
        self.project_manager = ProjectManager()
        self.exclusions = get_exclusions()

        print("[OK] Script generator initialized")

    def generate_script(
        self,
        project_id: str,
        video_type: Optional[str] = None,
        duration: str = "15-20 minutes",
        negative_prompts: Optional[List[str]] = None,
        locked_sections: Optional[Dict[str, str]] = None,
        progress_callback: Optional[callable] = None
    ) -> bool:
        """
        Generate a video script from research.

        Args:
            project_id: Project ID
            video_type: Video type (tutorial, review, comparison, listicle) - defaults to project config
            duration: Target video duration (e.g., "15-20 minutes")
            negative_prompts: List of things to avoid mentioning
            locked_sections: Dict of section names to locked content (won't be regenerated)
            progress_callback: Optional callback for SSE progress updates (progress, message)

        Returns:
            bool: True if successful

        Example:
            >>> generator = ScriptGenerator()
            >>> generator.generate_script(
            ...     project_id="sora-ai-guide-v1",
            ...     video_type="tutorial",
            ...     duration="15-20 minutes",
            ...     negative_prompts=["ChatGPT", "MidJourney"]
            ... )
        """
        print(f"\n{'='*60}")
        print(f"Generating Script: {project_id}")
        print(f"{'='*60}\n")

        # Progress: Starting
        if progress_callback:
            progress_callback(0, "Starting script generation...")

        # Load project
        project_data = self.project_manager.get_project(project_id)
        if not project_data:
            print(f"[ERROR] Project not found: {project_id}")
            return False

        # Get video type from project if not specified
        if not video_type:
            video_type = project_data.get('video_type', 'tutorial')

        # Validate video type
        if video_type not in self.PROMPT_TEMPLATES:
            print(f"[ERROR] Invalid video type: {video_type}")
            print(f"[INFO] Supported types: {', '.join(self.PROMPT_TEMPLATES.keys())}")
            return False

        # Check if research exists
        project_dir = self.project_manager.get_project_dir(project_id)
        research_path = project_dir / 'research.md'

        if not research_path.exists():
            print(f"[ERROR] Research file not found. Generate research first:")
            print(f"  python -m scripts.research_engine --project-id {project_id}")
            return False

        # Update project status
        self.project_manager.update_project_status(project_id, "script", "scripting")

        # Progress: Loading research
        if progress_callback:
            progress_callback(25, "Loading research data...")

        # Load research
        research_content = read_markdown(research_path)

        # Prepare negative prompts
        all_negative_prompts = []

        # Get global exclusions
        global_exclusions = self.exclusions.get('global_exclusions', {})
        all_negative_prompts.extend(global_exclusions.get('topics', []))
        all_negative_prompts.extend(global_exclusions.get('tools', []))

        # Get project-specific exclusions
        project_exclusions = self.exclusions.get('project_exclusions', {}).get(project_id, {})
        all_negative_prompts.extend(project_exclusions.get('topics', []))
        all_negative_prompts.extend(project_exclusions.get('tools', []))

        # Add custom negative prompts
        if negative_prompts:
            all_negative_prompts.extend(negative_prompts)

        negative_prompts_str = ', '.join(all_negative_prompts) if all_negative_prompts else "None"

        # Build prompt variables
        topic = project_data['title']
        prompt_variables = {
            'TOPIC': topic,
            'RESEARCH': research_content,
            'DURATION': duration,
            'NEGATIVE_PROMPTS': negative_prompts_str
        }

        print(f"[OK] Topic: {topic}")
        print(f"[OK] Video Type: {video_type}")
        print(f"[OK] Duration: {duration}")
        print(f"[OK] Negative Prompts: {negative_prompts_str}")

        if locked_sections:
            print(f"[OK] Locked Sections: {len(locked_sections)} sections will be preserved")

        # Progress: Calling Claude API
        if progress_callback:
            progress_callback(50, "Calling Claude API for script generation (2-3 minutes)...")

        print("\n[API] Generating script (this may take 2-3 minutes)...\n")

        try:
            # Get prompt template name
            prompt_name = self.PROMPT_TEMPLATES[video_type]

            # Check if prompt template exists (fallback to tutorial if custom prompt doesn't exist)
            prompt_path = Path('prompts') / f'{prompt_name}.md'
            if not prompt_path.exists() and video_type != 'tutorial':
                print(f"[INFO] Prompt template not found: {prompt_name}.md")
                print(f"[INFO] Falling back to tutorial template")
                prompt_name = 'script_tutorial_prompt'

            # Generate script using custom prompt template
            script_content = self.api_client.generate_with_prompt_template(
                prompt_name=prompt_name,
                variables=prompt_variables,
                max_tokens=6000,  # Longer than research for detailed scripts
                temperature=0.7
            )

            # Progress: Processing response
            if progress_callback:
                progress_callback(90, "Processing script response...")

            # Add header with metadata
            header = f"""# Video Script: {topic}

**Generated:** {get_date()}
**Video Type:** {video_type}
**Target Duration:** {duration}
**Project ID:** {project_id}

---

"""

            full_script = header + script_content

            # Handle locked sections (merge with generated script)
            if locked_sections:
                full_script = self._merge_locked_sections(full_script, locked_sections)
                print(f"[OK] Merged {len(locked_sections)} locked sections")

            # Add footer for manual notes
            footer = """

---

## Script Notes & Revisions

[You can add manual notes, revisions, or alternative takes here]

"""
            full_script += footer

            # Save script to project folder
            script_path = project_dir / 'script.md'

            # Backup existing script if it exists
            if script_path.exists():
                backup_file(script_path)

            # Write new script
            success = write_markdown(script_path, full_script)

            if not success:
                print("[ERROR] Failed to save script file")
                return False

            # Extract and validate timestamps
            timestamps = self._extract_timestamps(full_script)
            estimated_duration = self._calculate_total_duration(timestamps)

            # Update project metadata
            project_data['files']['script'] = str(script_path)
            project_data['stage'] = 'script_complete'
            project_data['estimated_duration'] = estimated_duration if estimated_duration else duration
            self.project_manager.save_project(project_data)

            # Print success message
            print("\n" + "="*60)
            print("[OK] Script Generated Successfully!")
            print("="*60)
            print(f"File: {script_path}")
            print(f"Size: {len(full_script)} characters")
            print(f"Sections: {full_script.count('##')} headers")
            if timestamps:
                print(f"Timestamps: {len(timestamps)} sections")
                if estimated_duration:
                    print(f"Calculated Duration: {estimated_duration}")
            print("="*60 + "\n")

            # Print API usage stats
            self.api_client.print_usage_stats()

            return True

        except Exception as e:
            print(f"\n[ERROR] Script generation failed: {e}")
            self.project_manager.update_project_status(project_id, "research", "error")
            return False

    def _extract_timestamps(self, script: str) -> List[Dict[str, Any]]:
        """
        Extract timestamps from script.

        Args:
            script: Script content

        Returns:
            List of timestamp dicts with section names and times
        """
        # Pattern: ## [00:00] SECTION NAME
        pattern = r'##\s*\[(\d{2}:\d{2})\]\s*(.+?)(?=\n|$)'
        matches = re.findall(pattern, script)

        timestamps = []
        for time_str, section_name in matches:
            # Convert to seconds
            minutes, seconds = map(int, time_str.split(':'))
            total_seconds = minutes * 60 + seconds

            timestamps.append({
                'time': time_str,
                'seconds': total_seconds,
                'section': section_name.strip()
            })

        return timestamps

    def _calculate_total_duration(self, timestamps: List[Dict[str, Any]]) -> Optional[str]:
        """
        Calculate total video duration from timestamps.

        Args:
            timestamps: List of timestamp dicts

        Returns:
            Duration string (e.g., "15 minutes 30 seconds") or None
        """
        if not timestamps:
            return None

        # Get last timestamp and add ~1 minute for outro
        last_timestamp = timestamps[-1]['seconds']
        total_seconds = last_timestamp + 60  # Add 1 minute buffer

        minutes = total_seconds // 60
        seconds = total_seconds % 60

        if seconds > 0:
            return f"{minutes} minutes {seconds} seconds"
        else:
            return f"{minutes} minutes"

    def _merge_locked_sections(self, generated_script: str, locked_sections: Dict[str, str]) -> str:
        """
        Merge locked sections with generated script.

        Args:
            generated_script: Newly generated script
            locked_sections: Dict of section names to locked content

        Returns:
            Merged script with locked sections preserved
        """
        # For each locked section, find the corresponding section in generated script
        # and replace it with the locked content

        merged_script = generated_script

        for section_name, locked_content in locked_sections.items():
            # Pattern to find section: ## [timestamp] SECTION_NAME ... until next ##
            pattern = rf'(##\s*\[\d{{2}}:\d{{2}}\]\s*{re.escape(section_name)}.*?)(?=##|\Z)'

            # Replace with locked content
            merged_script = re.sub(
                pattern,
                locked_content,
                merged_script,
                flags=re.DOTALL
            )

        return merged_script

    def lock_section(
        self,
        project_id: str,
        section_name: str
    ) -> bool:
        """
        Lock a section in the script to prevent regeneration.

        Args:
            project_id: Project ID
            section_name: Name of section to lock (e.g., "INTRO")

        Returns:
            bool: True if successful
        """
        project_dir = self.project_manager.get_project_dir(project_id)
        script_path = project_dir / 'script.md'

        if not script_path.exists():
            print(f"[ERROR] Script file not found. Generate script first.")
            return False

        # Read current script
        script_content = read_markdown(script_path)

        # Extract the section content
        pattern = rf'(##\s*\[\d{{2}}:\d{{2}}\]\s*{re.escape(section_name)}.*?)(?=##|\Z)'
        match = re.search(pattern, script_content, flags=re.DOTALL)

        if not match:
            print(f"[ERROR] Section not found: {section_name}")
            return False

        section_content = match.group(1)

        # Save to locked_sections.json
        locked_sections_path = project_dir / 'locked_sections.json'

        from scripts.utils import read_json, write_json
        locked_sections = read_json(locked_sections_path, default={})
        locked_sections[section_name] = section_content

        success = write_json(locked_sections_path, locked_sections)

        if success:
            print(f"[OK] Section locked: {section_name}")
            print(f"[INFO] This section will be preserved on script regeneration")
            return True
        else:
            print(f"[ERROR] Failed to lock section")
            return False

    def unlock_section(
        self,
        project_id: str,
        section_name: str
    ) -> bool:
        """
        Unlock a section to allow regeneration.

        Args:
            project_id: Project ID
            section_name: Name of section to unlock

        Returns:
            bool: True if successful
        """
        project_dir = self.project_manager.get_project_dir(project_id)
        locked_sections_path = project_dir / 'locked_sections.json'

        if not locked_sections_path.exists():
            print(f"[INFO] No locked sections found")
            return True

        from scripts.utils import read_json, write_json
        locked_sections = read_json(locked_sections_path, default={})

        if section_name not in locked_sections:
            print(f"[INFO] Section not locked: {section_name}")
            return True

        del locked_sections[section_name]
        success = write_json(locked_sections_path, locked_sections)

        if success:
            print(f"[OK] Section unlocked: {section_name}")
            return True
        else:
            print(f"[ERROR] Failed to unlock section")
            return False

    def list_locked_sections(self, project_id: str) -> List[str]:
        """
        List all locked sections for a project.

        Args:
            project_id: Project ID

        Returns:
            List of locked section names
        """
        project_dir = self.project_manager.get_project_dir(project_id)
        locked_sections_path = project_dir / 'locked_sections.json'

        if not locked_sections_path.exists():
            return []

        from scripts.utils import read_json
        locked_sections = read_json(locked_sections_path, default={})

        return list(locked_sections.keys())


# CLI interface for running script generation
def run_script_cli():
    """
    Command-line interface for generating scripts.
    """
    import argparse

    parser = argparse.ArgumentParser(description='Generate video script from research')
    parser.add_argument('--project-id', required=True, help='Project ID (e.g., sora-ai-guide-v1)')
    parser.add_argument('--type', choices=['tutorial', 'review', 'comparison', 'listicle'],
                       help='Video type (defaults to project config)')
    parser.add_argument('--duration', default='15-20 minutes', help='Target duration (e.g., "15-20 minutes")')
    parser.add_argument('--negative-prompts', help='Things to avoid mentioning (comma-separated)')
    parser.add_argument('--lock-section', help='Lock a section to prevent regeneration')
    parser.add_argument('--unlock-section', help='Unlock a section')
    parser.add_argument('--list-locked', action='store_true', help='List locked sections')

    args = parser.parse_args()

    # Initialize generator
    generator = ScriptGenerator()

    # Handle section locking commands
    if args.list_locked:
        locked = generator.list_locked_sections(args.project_id)
        if locked:
            print(f"\n[OK] Locked sections for {args.project_id}:")
            for section in locked:
                print(f"  - {section}")
        else:
            print(f"[INFO] No locked sections found")
        return 0

    if args.lock_section:
        success = generator.lock_section(args.project_id, args.lock_section)
        return 0 if success else 1

    if args.unlock_section:
        success = generator.unlock_section(args.project_id, args.unlock_section)
        return 0 if success else 1

    # Parse negative prompts
    negative_prompts = None
    if args.negative_prompts:
        negative_prompts = [p.strip() for p in args.negative_prompts.split(',')]

    # Load locked sections if they exist
    project_dir = generator.project_manager.get_project_dir(args.project_id)
    locked_sections_path = project_dir / 'locked_sections.json'
    locked_sections = None

    if locked_sections_path.exists():
        from scripts.utils import read_json
        locked_sections = read_json(locked_sections_path, default={})
        if locked_sections:
            print(f"[INFO] Found {len(locked_sections)} locked sections")

    # Generate script
    success = generator.generate_script(
        project_id=args.project_id,
        video_type=args.type,
        duration=args.duration,
        negative_prompts=negative_prompts,
        locked_sections=locked_sections
    )

    if success:
        print("\n[OK] Script generation complete!")
        print(f"[OK] Next step: Review and edit script.md")
        print(f"[OK] Location: projects/{args.project_id}/script.md")
        print(f"\n[INFO] To lock a section: python -m scripts.script_generator --project-id {args.project_id} --lock-section INTRO")
        return 0
    else:
        print("\n[ERROR] Script generation failed")
        return 1


# Test script generator
if __name__ == '__main__':
    import sys

    # Check if running as CLI
    if len(sys.argv) > 1:
        sys.exit(run_script_cli())
    else:
        # Test mode
        print("Testing Script Generator...\n")

        # Initialize
        generator = ScriptGenerator()

        # Check if test project exists
        pm = ProjectManager()
        test_project = pm.get_project("sora-ai-complete-guide-v1")

        if test_project:
            print(f"[OK] Found test project: {test_project['id']}")

            # Check if research exists
            project_dir = pm.get_project_dir(test_project['id'])
            research_path = project_dir / 'research.md'

            if research_path.exists():
                print(f"[OK] Research found: {research_path}")
                print("\nTo generate script, run:")
                print(f"  python -m scripts.script_generator --project-id {test_project['id']} --type tutorial --duration '15-20 minutes'")
            else:
                print("[INFO] No research found. Generate research first:")
                print(f"  python -m scripts.research_engine --project-id {test_project['id']}")
        else:
            print("[INFO] No test project found. Create one first:")
            print("  python -m scripts.project_manager")

        print("\n[OK] Script generator ready!")
