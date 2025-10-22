"""
AI-First HTML Generator for YouTube Video Pipeline Engine
Generates sidebar and presentation HTML using AI for all logical decisions
"""

from pathlib import Path
from typing import Optional, List, Dict, Any, Callable
import re
import json
import time
import os
from functools import wraps

from scripts.config import TEMPLATES_DIR
from scripts.project_manager import ProjectManager
from scripts.utils import read_markdown, backup_file, load_prompt_template


# ========================================
# CSS CONTENT FOR AI CONTEXT
# ========================================

# Read CSS files to provide context to AI
CSS_VARS = """
--bg-primary: #0a0a0f; --bg-secondary: #13131a; --bg-tertiary: #1a1a24;
--accent-cyan: #00d4ff; --accent-purple: #7b2ff7; --accent-pink: #ff2e97;
--text-primary: #ffffff; --text-secondary: #b8b8c8; --text-muted: #6e6e82;
--success: #00ff88; --warning: #ffaa00; --error: #ff3366;
"""

AVAILABLE_CLASSES = """
LAYOUT: .glass-card, .flex, .flex-between, .flex-center, .flex-column, .gap-sm, .gap-md, .gap-lg
BUTTONS: .btn, .btn-primary, .btn-secondary, .btn-success, .btn-warning, .btn-error, .btn-small, .btn-large
BADGES: .badge, .badge-high, .badge-medium, .badge-low, .badge-status
TYPOGRAPHY: h1 (gradient cyan-purple), h2 (cyan), h3, p, strong (emphasis), em (highlight)
SIDEBAR: .script-section, .section-timestamp, .section-title, .script-starter, .talking-points, .on-screen (can be used for reactions too!), .script-text, .action-items
TABLES: <table> (with <thead>, <tbody>, <th>, <td>) - automatically styled with gradient headers, hover effects
PRESENTATION: .slide, .title-slide, .content-slide, .comparison-slide, .pros-cons-slide, .cta-slide, .tool-showcase-slide, .image-slide
ANIMATIONS: .animate-fade-in, .animate-slide-in-up, .animate-pulse, .animate-glow
"""


# ========================================
# PROGRESS TRACKER
# ========================================

class ProgressTracker:
    """Tracks progress and provides status updates for frontend"""

    def __init__(self, project_id: str):
        self.project_id = project_id
        self.current_step = ""
        self.total_steps = 0
        self.completed_steps = 0
        self.status = "pending"  # pending, in_progress, completed, failed
        self.substeps = []

    def set_total_steps(self, total: int):
        self.total_steps = total
        self._update_status()

    def start_step(self, step_name: str):
        self.current_step = step_name
        self.status = "in_progress"
        print(f"\n[PROGRESS] {step_name}...")
        self._update_status()

    def complete_step(self, step_name: str = None):
        if step_name:
            print(f"[PROGRESS] ✓ {step_name}")
        self.completed_steps += 1
        self._update_status()

    def add_substep(self, substep: str):
        self.substeps.append(substep)
        print(f"  └─ {substep}")

    def _update_status(self):
        """Update status file for frontend polling"""
        status_data = {
            "current_step": self.current_step,
            "total_steps": self.total_steps,
            "completed_steps": self.completed_steps,
            "progress_percent": int((self.completed_steps / self.total_steps * 100)) if self.total_steps > 0 else 0,
            "status": self.status,
            "substeps": self.substeps[-5:]  # Keep last 5 substeps
        }

        # Write to temp status file
        pm = ProjectManager()
        project_dir = pm.get_project_dir(self.project_id)
        status_file = project_dir / '.html_generation_status.json'

        try:
            status_file.write_text(json.dumps(status_data, indent=2), encoding='utf-8')
        except Exception as e:
            print(f"[WARNING] Could not update status file: {e}")


# ========================================
# RETRY DECORATOR FOR AI CALLS
# ========================================

def retry_on_failure(max_retries=3, delay=2):
    """Decorator to retry AI calls on failure"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(1, max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    if attempt < max_retries:
                        print(f"[RETRY] Attempt {attempt}/{max_retries} failed: {str(e)}")
                        print(f"[RETRY] Waiting {delay}s before retry...")
                        time.sleep(delay)
                    else:
                        print(f"[ERROR] All {max_retries} attempts failed")
            raise last_error
        return wrapper
    return decorator


# ========================================
# MASTER PLANNER - AI CALL 1
# ========================================

class MasterPlanner:
    """
    Master planner that analyzes script and makes all high-level decisions using AI.
    This is the FIRST AI call - it decides everything about the generation.
    """

    def __init__(self, api_key: str):
        self.api_key = api_key

    @retry_on_failure(max_retries=3, delay=2)
    def analyze_and_plan(
        self,
        project_id: str,
        title: str,
        script_content: str,
        progress: ProgressTracker
    ) -> Dict[str, Any]:
        """
        Master AI call that analyzes script and creates complete generation plan.

        Returns JSON with:
        - needs_sidebar: bool
        - needs_presentation: bool
        - video_type: str
        - sidebar_plan: {chunks: [...], popups: [...]}
        - presentation_plan: {chunks: [...], slides: [...]}
        """
        from openai import OpenAI

        progress.start_step("🧠 Master AI Analysis - Analyzing entire script...")

        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=self.api_key,
        )

        # Count script sections
        section_pattern = r'##\s*\[(\d{2}:\d{2})\]\s*(.+?)(?=\n|$)'
        sections = list(re.finditer(section_pattern, script_content))

        progress.add_substep(f"Found {len(sections)} script sections")
        progress.add_substep(f"Script length: {len(script_content)} characters")

        prompt = load_prompt_template('html_master_planning_prompt', {
            'TITLE': title,
            'PROJECT_ID': project_id,
            'SCRIPT_CONTENT': script_content,
            'SCRIPT_LENGTH': str(len(script_content)),
            'SECTION_COUNT': str(len(sections)),
            'AVAILABLE_CLASSES': AVAILABLE_CLASSES,
            'CSS_VARS': CSS_VARS
        })

        progress.add_substep("Sending master analysis request to AI...")

        response = client.chat.completions.create(
            extra_headers={
                "HTTP-Referer": "https://github.com/anthropics/ai-freedom-club-youtube",
                "X-Title": "AI Freedom Club YouTube Pipeline",
            },
            model="anthropic/claude-3.5-sonnet",
            messages=[
                {
                    "role": "system",
                    "content": "You are a master HTML generation planner. Analyze scripts and create optimal generation strategies. Always respond with valid JSON only. Never use mechanical programming - all decisions must be AI-driven."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.3,
            max_tokens=3000
        )

        response_text = response.choices[0].message.content.strip()
        progress.add_substep(f"Received response ({len(response_text)} chars)")

        # Parse JSON
        json_match = re.search(r'\{[\s\S]*\}', response_text)
        if not json_match:
            raise ValueError("No valid JSON in master planner response")

        plan = json.loads(json_match.group(0))

        progress.add_substep(f"✓ Video type: {plan.get('video_type', 'unknown')}")
        progress.add_substep(f"✓ Generating recording guide (sidebar)")

        if plan.get('sidebar_plan'):
            sidebar_chunks = len(plan['sidebar_plan'].get('chunks', []))
            sidebar_popups = len(plan['sidebar_plan'].get('popups', []))
            progress.add_substep(f"✓ Plan: {sidebar_chunks} chunks, {sidebar_popups} popups")

        progress.complete_step("Master AI Analysis")

        return plan


# ========================================
# SIDEBAR GENERATOR - AI-POWERED
# ========================================

class SidebarGenerator:
    """Generates sidebar HTML using AI for all content decisions"""

    def __init__(self, api_key: str, project_id: str, progress: ProgressTracker):
        self.api_key = api_key
        self.project_id = project_id
        self.progress = progress

    @retry_on_failure(max_retries=3, delay=2)
    def generate_popup_content(
        self,
        popup_data: Dict[str, Any],
        script_sections: List[Dict[str, Any]]
    ) -> str:
        """
        AI call to generate HTML content for a popup reference window.
        Returns complete popup HTML string with position memory JavaScript.
        """
        from openai import OpenAI

        popup_title = popup_data['popup_title']
        popup_type = popup_data['popup_type']
        section_index = popup_data['section_index']
        content_summary = popup_data.get('content_summary', '')
        estimated_width = popup_data.get('estimated_width', 900)

        self.progress.add_substep(f"Generating popup: {popup_title}...")

        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=self.api_key,
        )

        # Get source section content
        source_section = script_sections[section_index] if section_index < len(script_sections) else {}
        source_json = json.dumps(source_section, indent=2)

        prompt = load_prompt_template('html_popup_generation_prompt', {
            'POPUP_TYPE': popup_type,
            'POPUP_TITLE': popup_title,
            'CONTENT_SUMMARY': content_summary,
            'ESTIMATED_WIDTH': str(estimated_width),
            'SOURCE_JSON': source_json
        })

        response = client.chat.completions.create(
            extra_headers={
                "HTTP-Referer": "https://github.com/anthropics/ai-freedom-club-youtube",
                "X-Title": "AI Freedom Club YouTube Pipeline",
            },
            model="anthropic/claude-3.5-sonnet",
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert HTML generator for popup reference windows. Generate clean, semantic HTML using only provided CSS classes. Always respond with valid JSON only."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.4,
            max_tokens=2000
        )

        response_text = response.choices[0].message.content.strip()

        # Extract JSON from response
        json_match = re.search(r'\{[\s\S]*\}', response_text)
        if not json_match:
            raise ValueError(f"No valid JSON in popup generation response for {popup_title}")

        result = json.loads(json_match.group(0))
        popup_content = result['popup_content_html']

        # Wrap in complete HTML structure with position memory and Twemoji
        popup_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{popup_title}</title>
  <link rel="stylesheet" href="/static/popup-style.css">
  <style>
    .content-card {{
      max-width: {estimated_width}px;
    }}

    /* Twemoji emoji sizing - inline with text */
    img.emoji {{
      height: 1.2em;
      width: 1.2em;
      margin: 0 0.05em 0 0.1em;
      vertical-align: -0.1em;
      display: inline-block;
    }}

    /* Larger emojis in headings */
    h1 img.emoji, h2 img.emoji {{
      height: 1.1em;
      width: 1.1em;
    }}
  </style>
</head>
<body>
  <div class="content-card">
    {popup_content}
  </div>

  <!-- Twemoji CDN for high-quality emoji rendering -->
  <script src="https://cdn.jsdelivr.net/npm/twemoji@latest/dist/twemoji.min.js" crossorigin="anonymous"></script>
  <script>
    // Parse emojis with Twemoji for consistent cross-platform rendering
    window.addEventListener('DOMContentLoaded', () => {{
      twemoji.parse(document.body, {{
        folder: 'svg',
        ext: '.svg'
      }});
    }});

    // Save position and size when window closes (shared across all popups)
    window.addEventListener('beforeunload', () => {{
      localStorage.setItem('popoutWindowPos', JSON.stringify({{
        x: window.screenX,
        y: window.screenY,
        width: window.outerWidth,
        height: window.outerHeight
      }}));
    }});
  </script>
</body>
</html>"""

        self.progress.add_substep(f"✓ Popup generated: {popup_title}")

        return popup_html

    @retry_on_failure(max_retries=3, delay=2)
    def generate_section_chunk(
        self,
        chunk_id: int,
        sections_data: List[Dict[str, Any]],
        popup_markers: List[Dict[str, Any]] = None
    ) -> str:
        """
        AI call to generate HTML for a chunk of 3-4 script sections.
        Returns HTML string.
        """
        from openai import OpenAI

        self.progress.add_substep(f"Generating chunk {chunk_id} ({len(sections_data)} sections)...")

        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=self.api_key,
        )

        sections_json = json.dumps(sections_data, indent=2)

        # Prepare popup markers info
        popup_markers_json = "null"
        if popup_markers:
            # Create a mapping of section indices to popup info
            popup_map = {}
            for popup in popup_markers:
                section_idx = popup.get('section_index')
                # Find the section index within this chunk
                for i, section in enumerate(sections_data):
                    if section.get('index') == section_idx:
                        popup_map[i] = {
                            'popup_id': popup['popup_id'],
                            'popup_title': popup['popup_title']
                        }
            if popup_map:
                popup_markers_json = json.dumps(popup_map, indent=2)

        prompt = load_prompt_template('html_sidebar_chunk_prompt', {
            'SECTION_COUNT': str(len(sections_data)),
            'SECTIONS_JSON': sections_json,
            'POPUP_REFERENCES': popup_markers_json,
            'AVAILABLE_CLASSES': AVAILABLE_CLASSES
        })

        response = client.chat.completions.create(
            extra_headers={
                "HTTP-Referer": "https://github.com/anthropics/ai-freedom-club-youtube",
                "X-Title": "AI Freedom Club YouTube Pipeline",
            },
            model="anthropic/claude-3.5-sonnet",
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert HTML generator for video recording guides. Generate semantic HTML using only provided CSS classes. IMPORTANT: Always respond with valid, properly-escaped JSON. Use \\n for newlines, \\t for tabs, and \\\\ for backslashes in HTML strings. Never include literal control characters in JSON strings."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.4,
            max_tokens=2000
        )

        response_text = response.choices[0].message.content.strip()

        # Extract JSON from response
        json_match = re.search(r'\{[\s\S]*\}', response_text)
        if not json_match:
            print(f"[ERROR] No JSON found in AI response:")
            print(f"Response: {response_text[:500]}...")
            raise ValueError("No valid JSON in section chunk response")

        json_str = json_match.group(0)

        # Try to parse JSON with better error handling
        try:
            result = json.loads(json_str, strict=False)
        except json.JSONDecodeError as e:
            print(f"[ERROR] JSON parsing failed at line {e.lineno}, column {e.colno}")
            print(f"[ERROR] Message: {e.msg}")
            print(f"[ERROR] Problematic JSON snippet:")
            # Show context around the error
            lines = json_str.split('\n')
            start = max(0, e.lineno - 3)
            end = min(len(lines), e.lineno + 2)
            for i in range(start, end):
                marker = ">>> " if i == e.lineno - 1 else "    "
                print(f"{marker}{i+1}: {lines[i]}")

            # Try to fix common issues
            print(f"[RETRY] Attempting to fix JSON...")
            # Replace literal newlines with \n
            json_str_fixed = json_str.replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')

            try:
                result = json.loads(json_str_fixed, strict=False)
                print(f"[SUCCESS] JSON fixed and parsed successfully")
            except json.JSONDecodeError as e2:
                print(f"[ERROR] Still failed after fix attempt: {e2}")
                raise ValueError(f"Invalid JSON from AI response: {e}")

        self.progress.add_substep(f"✓ Chunk {chunk_id} generated")

        return result['sections_html']

    def generate_complete_sidebar(
        self,
        title: str,
        video_type: str,
        estimated_duration: str,
        sidebar_plan: Dict[str, Any],
        script_sections: List[Dict[str, Any]]
    ) -> str:
        """
        Generate complete sidebar HTML by:
        1. Generating popup HTML files (if any)
        2. Generating each section chunk with popup buttons
        3. Assembling with template
        """
        self.progress.start_step("🔨 Building Complete Sidebar HTML...")

        # Step 1: Generate popup HTML files
        popups = sidebar_plan.get('popups', [])
        popup_files_created = []

        if popups:
            self.progress.add_substep(f"Generating {len(popups)} popup windows...")

            from scripts.project_manager import ProjectManager
            pm = ProjectManager()
            project_dir = pm.get_project_dir(self.project_id)

            for popup_data in popups:
                popup_id = popup_data['popup_id']
                popup_html = self.generate_popup_content(popup_data, script_sections)

                # Save popup HTML file
                popup_filename = f"popup_{popup_id}.html"
                popup_path = project_dir / popup_filename
                popup_path.write_text(popup_html, encoding='utf-8')

                popup_files_created.append(popup_filename)
                self.progress.add_substep(f"✓ Saved: {popup_filename}")

        # Step 2: Generate section chunks with popup markers
        chunks_html = []
        for chunk_info in sidebar_plan['chunks']:
            chunk_id = chunk_info['chunk_id']
            section_indices = chunk_info['section_indices']

            # Get section data for this chunk, adding index for popup matching
            chunk_sections = []
            for i in section_indices:
                if i < len(script_sections):
                    section_data = script_sections[i].copy()
                    section_data['index'] = i  # Add index for popup matching
                    chunk_sections.append(section_data)

            # Pass popup markers to section chunk generator
            chunk_html = self.generate_section_chunk(chunk_id, chunk_sections, popups)
            chunks_html.append(chunk_html)

        # Step 3: Assemble complete HTML
        self.progress.add_substep("Assembling final sidebar HTML...")

        # Load base template
        template_path = TEMPLATES_DIR / 'sidebar-template.html'
        if template_path.exists():
            template = read_markdown(template_path)

            # Replace placeholders
            sidebar_html = template.replace('{{SECTIONS}}', '\n'.join(chunks_html))
            sidebar_html = sidebar_html.replace('{{PROJECT_TITLE}}', title)
        else:
            # Fallback: create from scratch
            sidebar_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} - Recording Guide</title>
  <link rel="stylesheet" href="/static/main-style.css">
  <link rel="stylesheet" href="/static/sidebar-style.css">
</head>
<body>
  <div class="sidebar-container">
    <header class="sidebar-header">
      <h1 class="sidebar-title">{title}</h1>
    </header>
    <main class="script-content">
      {chr(10).join(chunks_html)}
    </main>
  </div>
  <script>
    function openPopup(popupFile) {{
      // Get saved position or use defaults
      const savedPos = localStorage.getItem('popoutWindowPos');
      let windowParams;

      if (savedPos) {{
        const pos = JSON.parse(savedPos);
        windowParams = `width=${{pos.width}},height=${{pos.height}},left=${{pos.x}},top=${{pos.y}},resizable=yes`;
      }} else {{
        // Default: right half of screen
        const halfWidth = screen.width / 2;
        windowParams = `width=${{halfWidth}},height=${{screen.height}},left=${{halfWidth}},top=0,resizable=yes`;
      }}

      window.open(popupFile, popupFile.replace('.html', ''), windowParams);
    }}
  </script>
</body>
</html>"""

        self.progress.complete_step("Complete Sidebar HTML Built")

        return sidebar_html


# ========================================
# PRESENTATION GENERATOR - AI-POWERED
# ========================================

class PresentationGenerator:
    """Generates presentation HTML using AI for all content decisions"""

    def __init__(self, api_key: str, project_id: str, progress: ProgressTracker):
        self.api_key = api_key
        self.project_id = project_id
        self.progress = progress

    @retry_on_failure(max_retries=3, delay=2)
    def generate_header_footer(self, title: str, total_slides: int) -> tuple:
        """
        AI call to generate presentation header and footer HTML.
        Returns (header_html, footer_html)
        """
        from openai import OpenAI

        self.progress.start_step("🎬 Generating Presentation Header/Footer with AI...")

        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=self.api_key,
        )

        prompt = f"""Generate HTML header and footer for a presentation with vertical scrolling slides.

PROJECT: {title}
TOTAL_SLIDES: {total_slides}

AVAILABLE CSS CLASSES:
{AVAILABLE_CLASSES}

REQUIREMENTS:
- Header should have slide indicator (current/total)
- Navigation controls (prev/next arrows)
- Minimal, non-intrusive design
- Use ONLY preset CSS classes
- Smooth scroll behavior

Respond with ONLY valid JSON:
{{
  "header_html": "<div class='slide-indicator'>...</div>",
  "footer_html": "<nav class='nav-controls'>...</nav>"
}}"""

        response = client.chat.completions.create(
            extra_headers={
                "HTTP-Referer": "https://github.com/anthropics/ai-freedom-club-youtube",
                "X-Title": "AI Freedom Club YouTube Pipeline",
            },
            model="anthropic/claude-3.5-sonnet",
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert presentation HTML generator. Generate clean navigation HTML using only provided CSS classes. Always respond with valid JSON only."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.4,
            max_tokens=1000
        )

        response_text = response.choices[0].message.content.strip()
        json_match = re.search(r'\{[\s\S]*\}', response_text)
        if not json_match:
            raise ValueError("No valid JSON in presentation header/footer response")

        result = json.loads(json_match.group(0))

        self.progress.add_substep("✓ Header HTML generated")
        self.progress.add_substep("✓ Footer HTML generated")
        self.progress.complete_step("Presentation Header/Footer")

        return result['header_html'], result['footer_html']

    @retry_on_failure(max_retries=3, delay=2)
    def generate_slide_chunk(
        self,
        chunk_id: int,
        slides_plan: List[Dict[str, Any]],
        script_sections: List[Dict[str, Any]]
    ) -> str:
        """
        AI call to generate HTML for a chunk of 3-4 slides.
        Returns HTML string.
        """
        from openai import OpenAI

        self.progress.add_substep(f"Generating slide chunk {chunk_id} ({len(slides_plan)} slides)...")

        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=self.api_key,
        )

        # Prepare slide specifications with script content
        slides_with_content = []
        for slide_spec in slides_plan:
            slide_data = slide_spec.copy()

            # Add script content from source sections
            source_indices = slide_spec.get('source_sections', [])
            if source_indices:
                source_content = []
                for idx in source_indices:
                    if idx < len(script_sections):
                        section = script_sections[idx]
                        source_content.append({
                            'title': section.get('title', ''),
                            'script': section.get('script_text', ''),
                            'on_screen': section.get('on_screen', '')
                        })
                slide_data['source_content'] = source_content

            slides_with_content.append(slide_data)

        slides_json = json.dumps(slides_with_content, indent=2)

        prompt = f"""Generate HTML for {len(slides_plan)} presentation slides.

SLIDES SPECIFICATIONS:
{slides_json}

AVAILABLE CSS CLASSES:
{AVAILABLE_CLASSES}

SLIDE TYPE CLASSES:
- .title-slide (intro slide with big title)
- .content-slide (bullet points or paragraphs)
- .comparison-slide (tables for comparisons)
- .pros-cons-slide (split view with pros/cons)
- .feature-slide (showcase features)
- .demo-slide (demo screenshots or videos)
- .cta-slide (call to action, subscribe)

REQUIREMENTS:
- Each slide wrapped in <section class="slide [type]-slide">
- Use .slide-content wrapper inside each slide
- Content should be concise (3-6 points max)
- Use provided script content to generate slide text
- Beautiful visual hierarchy
- Use ONLY preset CSS classes

Respond with ONLY valid JSON:
{{
  "slides_html": "<section class='slide'>...</section>..."
}}"""

        response = client.chat.completions.create(
            extra_headers={
                "HTTP-Referer": "https://github.com/anthropics/ai-freedom-club-youtube",
                "X-Title": "AI Freedom Club YouTube Pipeline",
            },
            model="anthropic/claude-3.5-sonnet",
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert presentation designer. Generate beautiful, concise slide HTML using only provided CSS classes. Always respond with valid JSON only."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.6,
            max_tokens=2500
        )

        response_text = response.choices[0].message.content.strip()
        json_match = re.search(r'\{[\s\S]*\}', response_text)
        if not json_match:
            raise ValueError("No valid JSON in slide chunk response")

        result = json.loads(json_match.group(0))

        self.progress.add_substep(f"✓ Slide chunk {chunk_id} generated")

        return result['slides_html']

    def generate_complete_presentation(
        self,
        title: str,
        presentation_plan: Dict[str, Any],
        script_sections: List[Dict[str, Any]]
    ) -> str:
        """
        Generate complete presentation HTML by:
        1. Generating header/footer
        2. Generating each slide chunk
        3. Assembling everything
        """
        self.progress.start_step("🎥 Building Complete Presentation HTML...")

        # Step 1: Generate header and footer
        total_slides = presentation_plan['total_slides']
        header_html, footer_html = self.generate_header_footer(title, total_slides)

        # Step 2: Generate slide chunks
        slides_html = []
        for chunk_info in presentation_plan['chunks']:
            chunk_id = chunk_info['chunk_id']
            slides_plan = chunk_info['slides']

            chunk_html = self.generate_slide_chunk(chunk_id, slides_plan, script_sections)
            slides_html.append(chunk_html)

        # Step 3: Assemble complete HTML
        self.progress.add_substep("Assembling final presentation HTML...")

        # Load base template
        template_path = TEMPLATES_DIR / 'presentation-template.html'
        if template_path.exists():
            template = read_markdown(template_path)

            # Replace placeholders
            presentation_html = template.replace('{{HEADER}}', header_html)
            presentation_html = presentation_html.replace('{{SLIDES}}', '\n'.join(slides_html))
            presentation_html = presentation_html.replace('{{FOOTER}}', footer_html)
            presentation_html = presentation_html.replace('{{PROJECT_TITLE}}', title)
        else:
            # Fallback: create from scratch
            presentation_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} - Presentation</title>
  <link rel="stylesheet" href="/static/main-style.css">
  <link rel="stylesheet" href="/templates/presentation-style.css">
</head>
<body>
  {header_html}
  <div class="presentation-container">
    {chr(10).join(slides_html)}
  </div>
  {footer_html}
  <script src="/static/presentation-navigation.js"></script>
</body>
</html>"""

        self.progress.complete_step("Complete Presentation HTML Built")

        return presentation_html


# ========================================
# MAIN HTML GENERATOR - ORCHESTRATOR
# ========================================

class HTMLGenerator:
    """
    Main HTML Generator class that orchestrates the entire AI-first generation process.
    All logical decisions are made by AI, not mechanical programming.
    """

    def __init__(self):
        self.project_manager = ProjectManager()

        # Load API key from workspace config first, then environment variable
        from scripts.config import get_workspace_config_path
        from scripts.utils import read_json

        config_path = get_workspace_config_path('openrouter-config.json')
        config = read_json(config_path, default={})
        self.api_key = config.get('api_key', '') or os.getenv('OPENROUTER_API_KEY')

        if not self.api_key:
            print("[WARNING] No OpenRouter API key found - HTML generation will fail")
            print("[WARNING] Set API key in Settings or set environment variable: OPENROUTER_API_KEY=your_key")

    def generate_all(self, project_id: str, force_skip_presentation: bool = False) -> Dict[str, Any]:
        """
        Generate both sidebar and presentation HTML using AI-first approach.

        Flow:
        1. Master Planner AI analyzes entire script
        2. Generate sidebar in chunks if needed
        3. Generate presentation in chunks if needed
        4. Return results with progress tracking

        Args:
            project_id: The project ID to generate HTML for
            force_skip_presentation: If True, skip presentation generation even if AI recommends it

        Returns:
            dict: {success: bool, sidebar_path: str, presentation_path: str, plan: dict}
        """
        try:
            print(f"\n{'='*70}")
            print(f"AI-FIRST HTML GENERATION")
            print(f"Project: {project_id}")
            print(f"{'='*70}\n")

            # Initialize progress tracker
            progress = ProgressTracker(project_id)
            progress.set_total_steps(10)  # Will adjust based on plan

            # Load project
            progress.start_step("📁 Loading project data...")
            project_data = self.project_manager.get_project(project_id)
            if not project_data:
                raise ValueError(f"Project not found: {project_id}")

            title = project_data['title']
            progress.add_substep(f"✓ Project: {title}")
            progress.complete_step()

            # Load script
            progress.start_step("📜 Loading script content...")
            project_dir = self.project_manager.get_project_dir(project_id)
            script_path = project_dir / 'script.md'

            if not script_path.exists():
                raise ValueError(f"Script not found: {script_path}")

            script_content = read_markdown(script_path)
            progress.add_substep(f"✓ Script: {len(script_content)} characters")
            progress.complete_step()

            # Parse script sections
            progress.start_step("🔍 Parsing script sections...")
            script_sections = self._parse_script_sections(script_content)
            progress.add_substep(f"✓ Found {len(script_sections)} sections")
            progress.complete_step()

            # STEP 1: Master Planner AI Call
            if not self.api_key:
                raise ValueError("OpenRouter API key required for AI-first generation")

            planner = MasterPlanner(self.api_key)
            master_plan = planner.analyze_and_plan(
                project_id,
                title,
                script_content,
                progress
            )

            # Override presentation generation if user explicitly disabled it
            if force_skip_presentation and master_plan.get('needs_presentation'):
                print(f"[HTML GENERATOR] Presentation generation disabled (use Gamma AI for presentations)")
                master_plan['needs_presentation'] = False

            # Adjust total steps based on plan
            sidebar_steps = len(master_plan['sidebar_plan']['chunks']) if master_plan.get('needs_sidebar') else 0
            presentation_steps = len(master_plan['presentation_plan']['chunks']) if master_plan.get('needs_presentation') else 0
            progress.set_total_steps(5 + sidebar_steps + presentation_steps)

            results = {
                'success': True,
                'plan': master_plan,
                'sidebar_path': None,
                'presentation_path': None
            }

            # STEP 2: Generate Sidebar (if needed)
            if master_plan.get('needs_sidebar'):
                sidebar_gen = SidebarGenerator(self.api_key, project_id, progress)

                sidebar_html = sidebar_gen.generate_complete_sidebar(
                    title,
                    master_plan['video_type'],
                    master_plan['estimated_duration'],
                    master_plan['sidebar_plan'],
                    script_sections
                )

                # Save sidebar HTML
                progress.start_step("💾 Saving sidebar HTML...")
                sidebar_path = project_dir / 'sidebar.html'

                if sidebar_path.exists():
                    backup_file(sidebar_path)
                    progress.add_substep("✓ Backed up existing sidebar")

                sidebar_path.write_text(sidebar_html, encoding='utf-8')
                progress.add_substep(f"✓ Saved: {sidebar_path}")
                progress.add_substep(f"✓ Size: {sidebar_path.stat().st_size:,} bytes")
                progress.complete_step("Sidebar Saved")

                results['sidebar_path'] = str(sidebar_path)

                # Update project metadata
                project_data['files']['sidebar_html'] = str(sidebar_path)
            else:
                progress.start_step("⏭️  Skipping sidebar (not needed)")
                progress.complete_step()

            # STEP 3: Generate Presentation (if needed)
            if master_plan.get('needs_presentation'):
                pres_gen = PresentationGenerator(self.api_key, project_id, progress)

                presentation_html = pres_gen.generate_complete_presentation(
                    title,
                    master_plan['presentation_plan'],
                    script_sections
                )

                # Save presentation HTML
                progress.start_step("💾 Saving presentation HTML...")
                presentation_path = project_dir / 'presentation.html'

                if presentation_path.exists():
                    backup_file(presentation_path)
                    progress.add_substep("✓ Backed up existing presentation")

                presentation_path.write_text(presentation_html, encoding='utf-8')
                progress.add_substep(f"✓ Saved: {presentation_path}")
                progress.add_substep(f"✓ Size: {presentation_path.stat().st_size:,} bytes")
                progress.complete_step("Presentation Saved")

                results['presentation_path'] = str(presentation_path)

                # Update project metadata
                project_data['files']['presentation_html'] = str(presentation_path)
            else:
                progress.start_step("⏭️  Skipping presentation (not needed)")
                progress.complete_step()

            # Update project stage to mark HTML generation complete
            project_data['stage'] = 'html_complete'

            # Save project metadata
            self.project_manager.save_project(project_data)

            # Update status to completed before cleaning up
            progress.status = "completed"
            progress._update_status()

            # Wait a moment for frontend to catch the completed status
            import time
            time.sleep(1)

            # Clean up status file
            status_file = project_dir / '.html_generation_status.json'
            if status_file.exists():
                status_file.unlink()

            print(f"\n{'='*70}")
            print(f"✅ HTML GENERATION COMPLETE!")
            print(f"{'='*70}")
            print(f"Sidebar: {results['sidebar_path'] or 'Not generated'}")
            print(f"Presentation: {results['presentation_path'] or 'Not generated'}")
            print(f"{'='*70}\n")

            return results

        except Exception as e:
            import traceback
            print(f"\n{'='*70}")
            print(f"❌ HTML GENERATION FAILED")
            print(f"{'='*70}")
            print(f"Error: {str(e)}")
            print(f"\nTraceback:")
            traceback.print_exc()
            print(f"{'='*70}\n")

            if 'progress' in locals():
                progress.status = "failed"

            return {
                'success': False,
                'error': str(e),
                'plan': None,
                'sidebar_path': None,
                'presentation_path': None
            }

    def _parse_script_sections(self, script_content: str) -> List[Dict[str, Any]]:
        """
        Parse script sections from markdown.
        Returns list of section dicts with timestamp, title, on_screen, script_text
        """
        sections = []

        # Pattern: ## [00:00] SECTION NAME
        section_pattern = r'##\s*\[(\d{2}:\d{2})\]\s*(.+?)(?=\n|$)'
        section_matches = list(re.finditer(section_pattern, script_content))

        for i, match in enumerate(section_matches):
            timestamp = match.group(1)
            title = match.group(2).strip()

            # Extract content between this section and the next
            start_pos = match.end()
            end_pos = section_matches[i + 1].start() if i + 1 < len(section_matches) else len(script_content)
            section_content = script_content[start_pos:end_pos]

            # Extract on-screen notes
            on_screen_match = re.search(r'\*\*On-Screen:\*\*\s*(.+?)(?=\n\n|\*\*Script:|\*\*B-Roll)', section_content, re.DOTALL)
            on_screen = on_screen_match.group(1).strip() if on_screen_match else ""

            # Extract script text
            script_match = re.search(r'\*\*Script:\*\*\s*"?(.+?)"?(?=\n\n\*\*|---|\Z)', section_content, re.DOTALL)
            script_text = script_match.group(1).strip() if script_match else ""

            # Extract action items
            action_items = []
            action_items_match = re.search(r'\*\*Action Items:\*\*(.+?)(?=\n\n---|\Z)', section_content, re.DOTALL)
            if action_items_match:
                action_items_text = action_items_match.group(1)
                action_items = re.findall(r'-\s*\[\s*\]\s*(.+)', action_items_text)

            sections.append({
                'timestamp': timestamp,
                'title': title,
                'on_screen': on_screen,
                'script_text': script_text,
                'action_items': action_items
            })

        return sections


# ========================================
# LEGACY COMPATIBILITY METHODS
# ========================================

    def generate_sidebar(self, project_id: str, **kwargs) -> bool:
        """Legacy method - redirects to generate_all"""
        result = self.generate_all(project_id)
        return result['success'] and result['sidebar_path'] is not None

    def generate_presentation(self, project_id: str, **kwargs) -> bool:
        """Legacy method - redirects to generate_all"""
        result = self.generate_all(project_id)
        return result['success'] and result['presentation_path'] is not None


# ========================================
# CLI INTERFACE
# ========================================

def run_html_cli():
    """Command-line interface for generating HTML files."""
    import argparse

    parser = argparse.ArgumentParser(description='AI-First HTML Generator for YouTube Video Pipeline')
    parser.add_argument('--project-id', required=True, help='Project ID')

    args = parser.parse_args()

    # Initialize generator
    generator = HTMLGenerator()

    # Generate HTML
    result = generator.generate_all(args.project_id)

    if result['success']:
        print("\n✅ HTML generation complete!")
        return 0
    else:
        print(f"\n❌ HTML generation failed: {result.get('error', 'Unknown error')}")
        return 1


if __name__ == '__main__':
    import sys

    if len(sys.argv) > 1:
        sys.exit(run_html_cli())
    else:
        print("AI-First HTML Generator")
        print("\nUsage:")
        print("  python -m scripts.html_generator --project-id <project_id>")
        print("\nExample:")
        print("  python -m scripts.html_generator --project-id my-project-123")
