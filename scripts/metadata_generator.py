"""
Metadata Generator for YouTube Video Pipeline Engine
Generates YouTube metadata (title, description, tags) using AI
"""

from pathlib import Path
from typing import Optional, Dict, Any, List
import json
import re

from scripts.config import get_channel_preset
from scripts.api_client import OpenRouterClient
from scripts.project_manager import ProjectManager
from scripts.utils import read_markdown, write_json, backup_file, get_date


class MetadataGenerator:
    """
    Generates YouTube metadata using AI and channel presets.
    """

    def __init__(self):
        """Initialize metadata generator"""
        self.api_client = OpenRouterClient(require_api_key=False)
        self.project_manager = ProjectManager()
        self.channel_preset = get_channel_preset()

        print("[OK] Metadata generator initialized")

    def generate_metadata(
        self,
        project_id: str,
        custom_instructions: Optional[str] = None
    ) -> bool:
        """
        Generate YouTube metadata from script.

        Args:
            project_id: Project ID
            custom_instructions: Additional instructions for metadata generation

        Returns:
            bool: True if successful
        """
        print(f"\n{'='*60}")
        print(f"Generating YouTube Metadata: {project_id}")
        print(f"{'='*60}\n")

        # Load project
        project_data = self.project_manager.get_project(project_id)
        if not project_data:
            print(f"[ERROR] Project not found: {project_id}")
            return False

        # Check if script exists
        project_dir = self.project_manager.get_project_dir(project_id)
        script_path = project_dir / 'script.md'

        if not script_path.exists():
            print(f"[ERROR] Script file not found. Generate script first:")
            print(f"  python -m scripts.script_generator --project-id {project_id}")
            return False

        # Load script
        script_content = read_markdown(script_path)

        # Prepare channel info
        channel_info = self._format_channel_info()

        # Build prompt variables
        topic = project_data['title']
        prompt_variables = {
            'TOPIC': topic,
            'SCRIPT': script_content[:10000],  # Limit to 10k chars to avoid token limits
            'CHANNEL_INFO': channel_info
        }

        if custom_instructions:
            prompt_variables['CUSTOM_INSTRUCTIONS'] = custom_instructions

        print(f"[OK] Topic: {topic}")
        print(f"[OK] Script length: {len(script_content)} characters")
        print(f"[OK] Channel: {self.channel_preset.get('name', 'AI Freedom Club')}")

        print("\n[API] Generating metadata (this may take 1-2 minutes)...\n")

        try:
            # Generate metadata using custom prompt template
            metadata_response = self.api_client.generate_with_prompt_template(
                prompt_name='metadata_prompt',
                variables=prompt_variables,
                max_tokens=2000,
                temperature=0.7
            )

            # Parse JSON response
            metadata = self._parse_metadata_response(metadata_response)

            if not metadata:
                print(f"[ERROR] Failed to parse metadata response")
                return False

            # Add generation metadata
            metadata['generated_date'] = get_date()
            metadata['project_id'] = project_id

            # Extract timestamps from script
            timestamps = self._extract_timestamps(script_content)
            metadata['timestamps'] = timestamps

            # Save metadata to project folder
            metadata_path = project_dir / 'metadata.json'

            # Backup existing metadata if it exists
            if metadata_path.exists():
                backup_file(metadata_path)

            # Write metadata
            success = write_json(metadata_path, metadata)

            if not success:
                print("[ERROR] Failed to save metadata file")
                return False

            # Also save as markdown for easy viewing
            metadata_md = self._format_metadata_as_markdown(metadata)
            metadata_md_path = project_dir / 'metadata.md'
            metadata_md_path.write_text(metadata_md, encoding='utf-8')

            # Update project metadata
            project_data['files']['metadata'] = str(metadata_path)
            project_data['stage'] = 'ready_to_film'
            self.project_manager.save_project(project_data)

            # Print success message
            print("\n" + "="*60)
            print("[OK] YouTube Metadata Generated Successfully!")
            print("="*60)
            print(f"JSON File: {metadata_path}")
            print(f"Markdown File: {metadata_md_path}")
            print(f"\nTitle: {metadata['title']}")
            print(f"Tags: {len(metadata['tags'])} tags")
            print(f"Description: {len(metadata['description'])} characters")
            print(f"Timestamps: {len(timestamps)} sections")
            print("="*60 + "\n")

            # Print API usage stats
            self.api_client.print_usage_stats()

            return True

        except Exception as e:
            print(f"\n[ERROR] Metadata generation failed: {e}")
            return False

    def _format_channel_info(self) -> str:
        """Format channel preset as text for prompt."""
        channel = self.channel_preset

        info = f"""
Channel Name: {channel.get('name', 'AI Freedom Club')}
Tagline: {channel.get('tagline', '')}

Affiliate Links:
"""
        for name, url in channel.get('affiliate_links', {}).items():
            info += f"- {name}: {url}\n"

        info += "\nStandard Tags:\n"
        for tag in channel.get('standard_tags', []):
            info += f"- {tag}\n"

        return info

    def _extract_timestamps(self, script_content: str) -> List[Dict[str, str]]:
        """Extract timestamps from script."""
        timestamps = []

        # Pattern: ## [00:00] SECTION NAME
        pattern = r'##\s*\[(\d{2}:\d{2})\]\s*(.+?)(?=\n|$)'
        matches = re.findall(pattern, script_content)

        for time_str, section_name in matches:
            timestamps.append({
                'time': time_str,
                'section': section_name.strip()
            })

        return timestamps

    def _parse_metadata_response(self, response: str) -> Optional[Dict[str, Any]]:
        """Parse JSON response from AI."""
        try:
            # Try to find JSON in response
            json_match = re.search(r'\{[\s\S]+\}', response)
            if json_match:
                json_str = json_match.group(0)
                metadata = json.loads(json_str)

                # Validate required fields
                if 'title' in metadata and 'description' in metadata and 'tags' in metadata:
                    return metadata

            # If JSON parsing failed, try to extract manually
            print("[INFO] JSON parsing failed, attempting manual extraction...")
            return self._manual_parse_metadata(response)

        except json.JSONDecodeError as e:
            print(f"[ERROR] JSON decode error: {e}")
            return self._manual_parse_metadata(response)

    def _manual_parse_metadata(self, response: str) -> Optional[Dict[str, Any]]:
        """Manually parse metadata if JSON parsing fails."""
        metadata = {}

        # Extract title
        title_match = re.search(r'"title":\s*"(.+?)"', response)
        if title_match:
            metadata['title'] = title_match.group(1)

        # Extract description
        desc_match = re.search(r'"description":\s*"([\s\S]+?)"(?=,\s*"tags")', response)
        if desc_match:
            metadata['description'] = desc_match.group(1).replace('\\n', '\n')

        # Extract tags
        tags_match = re.search(r'"tags":\s*\[([\s\S]+?)\]', response)
        if tags_match:
            tags_str = tags_match.group(1)
            tags = re.findall(r'"([^"]+)"', tags_str)
            metadata['tags'] = tags

        # Extract thumbnail suggestions
        thumb_match = re.search(r'"thumbnail_text_suggestions":\s*\[([\s\S]+?)\]', response)
        if thumb_match:
            thumb_str = thumb_match.group(1)
            thumbnails = re.findall(r'"([^"]+)"', thumb_str)
            metadata['thumbnail_text_suggestions'] = thumbnails

        # Extract SEO notes
        seo_match = re.search(r'"seo_notes":\s*"(.+?)"', response)
        if seo_match:
            metadata['seo_notes'] = seo_match.group(1)

        if 'title' in metadata and 'description' in metadata and 'tags' in metadata:
            print("[OK] Manual parsing successful")
            return metadata

        return None

    def _format_metadata_as_markdown(self, metadata: Dict[str, Any]) -> str:
        """Format metadata as markdown for easy viewing."""
        md = f"""# YouTube Metadata: {metadata.get('project_id', '')}

**Generated:** {metadata.get('generated_date', '')}

---

## Title

{metadata['title']}

---

## Description

{metadata['description']}

---

## Tags

{', '.join(metadata['tags'])}

---

## Timestamps

"""
        for ts in metadata.get('timestamps', []):
            md += f"{ts['time']} - {ts['section']}\n"

        if 'thumbnail_text_suggestions' in metadata:
            md += "\n---\n\n## Thumbnail Text Suggestions\n\n"
            for i, suggestion in enumerate(metadata['thumbnail_text_suggestions'], 1):
                md += f"{i}. {suggestion}\n"

        if 'seo_notes' in metadata:
            md += f"\n---\n\n## SEO Notes\n\n{metadata['seo_notes']}\n"

        return md


# CLI interface
def run_metadata_cli():
    """Command-line interface for generating metadata."""
    import argparse

    parser = argparse.ArgumentParser(description='Generate YouTube metadata from script')
    parser.add_argument('--project-id', required=True, help='Project ID')
    parser.add_argument('--custom-instructions', help='Custom instructions for metadata generation')

    args = parser.parse_args()

    # Initialize generator
    generator = MetadataGenerator()

    # Generate metadata
    success = generator.generate_metadata(
        project_id=args.project_id,
        custom_instructions=args.custom_instructions
    )

    if success:
        print("\n[OK] Metadata generation complete!")
        print(f"[OK] Files saved to: projects/{args.project_id}/")
        print(f"[OK] Next step: Review metadata.md and start filming!")
        return 0
    else:
        print("\n[ERROR] Metadata generation failed")
        return 1


# Test metadata generator
if __name__ == '__main__':
    import sys

    # Check if running as CLI
    if len(sys.argv) > 1:
        sys.exit(run_metadata_cli())
    else:
        # Test mode
        print("Testing Metadata Generator...\n")

        # Initialize
        generator = MetadataGenerator()

        # Check if test project exists
        pm = ProjectManager()
        test_project = pm.get_project("sora-ai-complete-guide-v1")

        if test_project:
            print(f"[OK] Found test project: {test_project['id']}")

            # Check if script exists
            project_dir = pm.get_project_dir(test_project['id'])
            script_path = project_dir / 'script.md'

            if script_path.exists():
                print(f"[OK] Script found: {script_path}")
                print("\nTo generate metadata, run:")
                print(f"  python -m scripts.metadata_generator --project-id {test_project['id']}")
            else:
                print("[INFO] No script found. Generate script first:")
                print(f"  python -m scripts.script_generator --project-id {test_project['id']}")
        else:
            print("[INFO] No test project found. Create one first:")
            print("  python -m scripts.project_manager")

        print("\n[OK] Metadata generator ready!")
