"""
Extract All Prompts Script

Reads all template prompts and hardcoded prompts from Python files,
then updates PROMPT_INVENTORY_COMPLETE.md with the actual prompt text.
"""

import re
import sys
import io
from pathlib import Path

# Force UTF-8 encoding for console output (fixes Windows emoji issues)
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    except:
        pass

def extract_hardcoded_prompt_from_file(file_path, start_line, end_line=None, method_name=None):
    """Extract hardcoded prompt from a Python file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        # If method_name provided, find the method
        if method_name:
            in_method = False
            prompt_lines = []
            indent_level = None

            for i, line in enumerate(lines, 1):
                # Find method definition
                if f'def {method_name}(' in line:
                    in_method = True
                    indent_level = len(line) - len(line.lstrip())
                    continue

                if in_method:
                    # Check if we've exited the method (dedented to same or less)
                    if line.strip() and not line.strip().startswith('#'):
                        current_indent = len(line) - len(line.lstrip())
                        if current_indent <= indent_level:
                            break

                    prompt_lines.append(line)

            # Find the prompt string in the method
            content = ''.join(prompt_lines)

            # Look for f-strings or multi-line strings
            # Match prompt = f"""...""" or prompt = """..."""
            patterns = [
                r'prompt\s*=\s*f?"""(.*?)"""',
                r'prompt\s*=\s*f?\'\'\'(.*?)\'\'\'',
                r'return\s*f?"""(.*?)"""',
                r'return\s*f?\'\'\'(.*?)\'\'\'',
            ]

            for pattern in patterns:
                match = re.search(pattern, content, re.DOTALL)
                if match:
                    return match.group(1).strip()

            return None

        # Otherwise use line numbers
        if end_line:
            relevant_lines = lines[start_line-1:end_line]
        else:
            relevant_lines = lines[start_line-1:]

        content = ''.join(relevant_lines)

        # Extract prompt from multi-line string
        patterns = [
            r'prompt\s*=\s*f?"""(.*?)"""',
            r'prompt\s*=\s*f?\'\'\'(.*?)\'\'\'',
            r'return\s*f?"""(.*?)"""',
            r'return\s*f?\'\'\'(.*?)\'\'\'',
        ]

        for pattern in patterns:
            match = re.search(pattern, content, re.DOTALL)
            if match:
                return match.group(1).strip()

        return None

    except Exception as e:
        print(f"Error extracting from {file_path}: {e}")
        return None

def main():
    root_dir = Path(__file__).parent.parent
    prompts_dir = root_dir / "workspaces" / "default" / "config" / "prompts"
    scripts_dir = root_dir / "scripts"
    inventory_file = root_dir / "PROMPT_INVENTORY_COMPLETE.md"

    print("Extracting all prompts...")

    # Read existing inventory
    with open(inventory_file, 'r', encoding='utf-8') as f:
        inventory_content = f.read()

    # Section 1: Template-based prompts
    print("\nSection 1: Template-based prompts")

    template_prompts = {
        "keyword_research_prompt.md": "1.1 Cluster Generation Prompts",
        "cluster_generation_prompt.md": "1.1 Cluster Generation Prompts",
        "research_prompt.md": "1.2 Research Engine Prompt",
        "script_tutorial_prompt.md": "1.3 Script Generation Prompt",
        "prerequisites_prompt.md": "1.4 Prerequisites Extraction Prompt",
        "metadata_prompt.md": "1.5 Metadata Generation Prompt"
    }

    for filename, section in template_prompts.items():
        file_path = prompts_dir / filename
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                prompt_text = f.read()

            # Find the section in inventory and add prompt
            section_pattern = f"### {section}.*?(?=###|\\Z)"
            match = re.search(section_pattern, inventory_content, re.DOTALL)

            if match:
                section_text = match.group(0)
                # Check if prompt already added
                if "## ACTUAL PROMPT:" not in section_text:
                    # Add prompt before the next section
                    insertion_point = match.end() - 4  # Before the ---

                    prompt_block = f"\n\n## ACTUAL PROMPT:\n\n```markdown\n{prompt_text}\n```\n\n---"

                    inventory_content = (
                        inventory_content[:insertion_point] +
                        prompt_block +
                        inventory_content[insertion_point:]
                    )
                    print(f"  OK Added {filename}")
                else:
                    print(f"  WARN {filename} already in inventory")

    # Section 2: Hardcoded prompts
    print("\nSection 2: Hardcoded prompts")

    hardcoded_prompts = {
        "video_analysis_prompt.md": {
            "file": scripts_dir / "video_analyzer.py",
            "method": "_create_analysis_prompt",
            "section": "2.1 Video Analysis Prompt"
        },
        "topics_generation_prompt.md": {
            "file": scripts_dir / "topics_manager.py",
            "method": "generate_topics_from_cluster",
            "section": "2.2 Topics Generation Prompt"
        },
        "gamma_presentation_planning_prompt.md": {
            "file": scripts_dir / "gamma_presentation_generator.py",
            "method": "_build_planning_prompt",
            "section": "2.3 Gamma Presentation Planning Prompt"
        },
        "html_structure_analysis_prompt.md": {
            "file": scripts_dir / "html_analyzer.py",
            "method": "_build_analysis_prompt",
            "section": "2.4 HTML Structure Analysis Prompt"
        },
        "html_master_planning_prompt.md": {
            "file": scripts_dir / "html_generator.py",
            "method": "analyze_and_plan",
            "section": "2.5 HTML Master Planning Prompt"
        },
        "html_popup_generation_prompt.md": {
            "file": scripts_dir / "html_generator.py",
            "method": "generate_popup_content",
            "section": "2.6 HTML Popup Content Prompt"
        },
        "html_sidebar_chunk_prompt.md": {
            "file": scripts_dir / "html_generator.py",
            "method": "generate_section_chunk",
            "section": "2.7 HTML Sidebar Chunk Prompt"
        },
        "html_navigation_prompt.md": {
            "file": scripts_dir / "html_generator.py",
            "method": "generate_header_footer",
            "section": "2.8 HTML Navigation Prompt"
        },
        "html_slide_generation_prompt.md": {
            "file": scripts_dir / "html_generator.py",
            "method": "generate_slide_chunk",
            "section": "2.9 HTML Slide Generation Prompt"
        }
    }

    for prompt_name, info in hardcoded_prompts.items():
        if info["file"].exists():
            prompt_text = extract_hardcoded_prompt_from_file(
                info["file"],
                start_line=1,
                method_name=info["method"]
            )

            if prompt_text:
                # Find the section in inventory
                section_pattern = f"### {info['section']}.*?(?=###|\\Z)"
                match = re.search(section_pattern, inventory_content, re.DOTALL)

                if match:
                    section_text = match.group(0)
                    # Check if prompt already added
                    if "## ACTUAL PROMPT:" not in section_text:
                        # Add prompt before the next section
                        insertion_point = match.end() - 4  # Before the ---

                        prompt_block = f"\n\n## ACTUAL PROMPT:\n\n```python\n{prompt_text}\n```\n\n---"

                        inventory_content = (
                            inventory_content[:insertion_point] +
                            prompt_block +
                            inventory_content[insertion_point:]
                        )
                        print(f"  OK Extracted {prompt_name} from {info['file'].name}")
                    else:
                        print(f"  WARN {prompt_name} already in inventory")
                else:
                    print(f"  ERR Section not found: {info['section']}")
            else:
                print(f"  ERR Could not extract prompt from {info['file'].name}::{info['method']}")
        else:
            print(f"  ERR File not found: {info['file']}")

    # Write updated inventory
    with open(inventory_file, 'w', encoding='utf-8') as f:
        f.write(inventory_content)

    print(f"\nUpdated {inventory_file}")
    print("\nNow you can review all prompts in PROMPT_INVENTORY_COMPLETE.md!")

if __name__ == "__main__":
    main()
