"""
AI-Powered HTML Structure Analyzer
Analyzes scripts to determine optimal HTML generation strategy
"""

import os
from pathlib import Path
from typing import Dict, List, Any, Optional
import json
import re

from scripts.project_manager import ProjectManager
from scripts.utils import read_markdown


class HTMLAnalyzer:
    """
    Analyzes scripts using AI to determine:
    - Whether presentation is needed (or just sidebar)
    - Which sections need pop-out windows
    - How to structure presentation slides
    - What images might be needed
    """

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize HTML analyzer.

        Args:
            api_key: OpenRouter API key (or set OPENROUTER_API_KEY env var)
        """
        self.project_manager = ProjectManager()
        self.api_key = api_key or os.getenv('OPENROUTER_API_KEY')

        if not self.api_key:
            print("[WARNING] No OpenRouter API key found. AI-powered analysis will be limited.")
            print("[INFO] Set OPENROUTER_API_KEY environment variable or pass api_key parameter")

        print("[OK] HTML analyzer initialized")

    def analyze_project(self, project_id: str) -> Dict[str, Any]:
        """
        Analyze a project and determine optimal HTML structure.

        Args:
            project_id: Project ID

        Returns:
            Analysis results dict with:
                - requires_presentation: bool
                - video_type: str (tutorial, review, comparison, etc.)
                - popout_sections: List[str] - section titles that need pop-outs
                - slide_structure: List[Dict] - recommended slide structure
                - reasoning: str - AI's reasoning for decisions
        """
        print(f"\n{'='*60}")
        print(f"Analyzing Project Structure: {project_id}")
        print(f"{'='*60}\n")

        # Load project
        project_data = self.project_manager.get_project(project_id)
        if not project_data:
            print(f"[ERROR] Project not found: {project_id}")
            return self._get_default_analysis()

        # Load script
        project_dir = self.project_manager.get_project_dir(project_id)
        script_path = project_dir / 'script.md'

        if not script_path.exists():
            print(f"[ERROR] Script not found. Generate script first.")
            return self._get_default_analysis()

        script_content = read_markdown(script_path)

        # Analyze script structure
        sections = self._extract_section_titles(script_content)

        print(f"[INFO] Found {len(sections)} sections in script")

        # Perform AI-powered analysis
        if self.api_key:
            analysis = self._ai_analyze_structure(project_data, script_content, sections)
        else:
            # Fallback to rule-based analysis
            print("[INFO] Using rule-based analysis (no API key)")
            analysis = self._rule_based_analysis(project_data, script_content, sections)

        # Save analysis to project
        analysis_path = project_dir / 'html_analysis.json'
        try:
            with open(analysis_path, 'w', encoding='utf-8') as f:
                json.dump(analysis, f, indent=2)
            print(f"[OK] Analysis saved to: {analysis_path}")
        except Exception as e:
            print(f"[WARNING] Failed to save analysis: {e}")

        print(f"\n[OK] Analysis Complete:")
        print(f"  - Requires Presentation: {analysis['requires_presentation']}")
        print(f"  - Video Type: {analysis['video_type']}")
        print(f"  - Pop-out Sections: {len(analysis['popout_sections'])}")
        print(f"  - Recommended Slides: {len(analysis['slide_structure'])}")

        return analysis

    def _ai_analyze_structure(
        self,
        project_data: Dict[str, Any],
        script_content: str,
        sections: List[str]
    ) -> Dict[str, Any]:
        """
        Use AI to analyze script structure and make recommendations.

        This will use OpenRouter API with chain-of-thought reasoning.
        """
        try:
            from openai import OpenAI

            client = OpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=self.api_key,
            )

            # Prepare prompt for AI analysis
            prompt = self._build_analysis_prompt(project_data, script_content, sections)

            print("[INFO] Calling AI for structure analysis...")

            response = client.chat.completions.create(
                extra_headers={
                    "HTTP-Referer": "https://github.com/anthropics/ai-freedom-club-youtube",
                    "X-Title": "AI Freedom Club YouTube Pipeline",
                },
                model="anthropic/claude-3.5-sonnet",  # Using Claude for analysis
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert video production assistant analyzing YouTube scripts to determine optimal HTML presentation structure. Provide detailed reasoning using chain-of-thought."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.7,
                max_tokens=2000
            )

            # Parse AI response
            ai_response = response.choices[0].message.content
            print(f"[OK] AI analysis received ({len(ai_response)} chars)")

            # Extract structured data from AI response
            analysis = self._parse_ai_response(ai_response, sections)
            analysis['ai_reasoning'] = ai_response

            return analysis

        except ImportError:
            print("[ERROR] openai package not installed. Run: pip install openai")
            return self._rule_based_analysis(project_data, script_content, sections)
        except Exception as e:
            print(f"[ERROR] AI analysis failed: {e}")
            print("[INFO] Falling back to rule-based analysis")
            return self._rule_based_analysis(project_data, script_content, sections)

    def _build_analysis_prompt(
        self,
        project_data: Dict[str, Any],
        script_content: str,
        sections: List[str]
    ) -> str:
        """Build prompt for AI analysis."""
        # Truncate script if too long (keep first 3000 chars)
        script_preview = script_content[:3000]
        if len(script_content) > 3000:
            script_preview += "\n\n[... script continues ...]"

        prompt = f"""Analyze this YouTube video script and determine the optimal HTML structure for recording.

PROJECT INFO:
- Title: {project_data.get('title', 'Unknown')}
- Video Type: {project_data.get('video_type', 'tutorial')}
- Duration: {project_data.get('estimated_duration', 'unknown')}

SECTIONS FOUND:
{json.dumps(sections, indent=2)}

SCRIPT PREVIEW:
{script_preview}

ANALYZE AND PROVIDE:

1. **Presentation Requirement**: Should this video have a separate presentation HTML (true/false)?
   - Screen recordings (tutorials showing software) → sidebar only (false)
   - Talking head explanations, reviews, guides → presentation needed (true)

2. **Video Type Classification**: Classify as one of:
   - tutorial (step-by-step how-to)
   - review (product/service review)
   - comparison (comparing options)
   - guide (comprehensive guide)
   - demo (demonstration)

3. **Pop-out Sections**: Which sections would benefit from draggable pop-out windows during recording?
   - Look for: pros/cons lists, feature comparisons, key points, callouts
   - List section titles that should have pop-out capability

4. **Slide Structure**: If presentation is needed, recommend slide structure:
   - Title slide (always included)
   - Content slides (what topics/sections)
   - Visual aids needed (charts, images, comparisons)
   - CTA slide (always included)

5. **Reasoning**: Explain your decisions using chain-of-thought.

RESPOND IN THIS JSON FORMAT:
{{
  "requires_presentation": true/false,
  "video_type": "tutorial|review|comparison|guide|demo",
  "popout_sections": ["Section Title 1", "Section Title 2"],
  "slide_structure": [
    {{
      "type": "title|content|comparison|cta",
      "title": "Slide Title",
      "content_source": "section name or description"
    }}
  ],
  "reasoning": "Your detailed chain-of-thought explanation"
}}
"""
        return prompt

    def _parse_ai_response(self, ai_response: str, sections: List[str]) -> Dict[str, Any]:
        """Parse AI response into structured analysis."""
        # Try to extract JSON from response
        json_match = re.search(r'\{[\s\S]*\}', ai_response)

        if json_match:
            try:
                parsed = json.loads(json_match.group(0))

                # Validate and set defaults
                analysis = {
                    'requires_presentation': parsed.get('requires_presentation', True),
                    'video_type': parsed.get('video_type', 'tutorial'),
                    'popout_sections': parsed.get('popout_sections', []),
                    'slide_structure': parsed.get('slide_structure', []),
                    'reasoning': parsed.get('reasoning', '')
                }

                return analysis
            except json.JSONDecodeError:
                print("[WARNING] Failed to parse AI response as JSON")

        # Fallback: Use sections for basic structure
        return self._get_default_analysis(sections)

    def _rule_based_analysis(
        self,
        project_data: Dict[str, Any],
        script_content: str,
        sections: List[str]
    ) -> Dict[str, Any]:
        """
        Fallback rule-based analysis when AI is not available.
        Uses heuristics to determine structure.
        """
        print("[INFO] Performing rule-based structure analysis...")

        analysis = {
            'requires_presentation': True,
            'video_type': project_data.get('video_type', 'tutorial'),
            'popout_sections': [],
            'slide_structure': [],
            'reasoning': 'Rule-based analysis'
        }

        # Determine if presentation is needed
        # Screen recording indicators: "click", "select", "open", "navigate"
        screen_recording_keywords = ['click', 'select', 'open', 'navigate', 'drag', 'type', 'press']
        keyword_count = sum(1 for keyword in screen_recording_keywords if keyword in script_content.lower())

        if keyword_count > 10:
            analysis['requires_presentation'] = False
            analysis['reasoning'] = f"Detected {keyword_count} screen recording keywords - sidebar only recommended"
        else:
            analysis['requires_presentation'] = True

        # Identify pop-out sections
        popout_keywords = ['pros', 'cons', 'features', 'benefits', 'comparison', 'vs', 'versus']
        for section in sections:
            if any(keyword in section.lower() for keyword in popout_keywords):
                analysis['popout_sections'].append(section)

        # Build slide structure if presentation is needed
        if analysis['requires_presentation']:
            # Title slide
            analysis['slide_structure'].append({
                'type': 'title',
                'title': project_data.get('title', 'Project'),
                'content_source': 'title'
            })

            # Content slides from sections
            for section in sections[:5]:  # Limit to 5 main sections
                if 'intro' not in section.lower() and 'conclusion' not in section.lower():
                    analysis['slide_structure'].append({
                        'type': 'content',
                        'title': section,
                        'content_source': section
                    })

            # CTA slide
            analysis['slide_structure'].append({
                'type': 'cta',
                'title': 'Call to Action',
                'content_source': 'conclusion'
            })

        print(f"[OK] Rule-based analysis complete")
        print(f"  - Detected {keyword_count} screen recording indicators")
        print(f"  - Found {len(analysis['popout_sections'])} sections for pop-outs")

        return analysis

    def _extract_section_titles(self, script_content: str) -> List[str]:
        """Extract section titles from script."""
        # Pattern: ## [00:00] SECTION NAME
        pattern = r'##\s*\[\d{2}:\d{2}\]\s*(.+?)(?=\n|$)'
        matches = re.findall(pattern, script_content)
        return [match.strip() for match in matches]

    def _get_default_analysis(self, sections: Optional[List[str]] = None) -> Dict[str, Any]:
        """Get default analysis structure."""
        return {
            'requires_presentation': True,
            'video_type': 'tutorial',
            'popout_sections': [],
            'slide_structure': [
                {'type': 'title', 'title': 'Title', 'content_source': 'title'},
                {'type': 'content', 'title': 'Overview', 'content_source': 'intro'},
                {'type': 'cta', 'title': 'Call to Action', 'content_source': 'conclusion'}
            ],
            'reasoning': 'Default structure (no analysis performed)'
        }


# CLI interface
def run_analyzer_cli():
    """Command-line interface for HTML analyzer."""
    import argparse

    parser = argparse.ArgumentParser(description='Analyze script for optimal HTML structure')
    parser.add_argument('--project-id', required=True, help='Project ID')
    parser.add_argument('--api-key', help='OpenRouter API key (or set OPENROUTER_API_KEY env var)')

    args = parser.parse_args()

    # Initialize analyzer
    analyzer = HTMLAnalyzer(api_key=args.api_key)

    # Analyze project
    analysis = analyzer.analyze_project(args.project_id)

    print("\n" + "="*60)
    print("ANALYSIS RESULTS")
    print("="*60)
    print(json.dumps(analysis, indent=2))

    return 0


if __name__ == '__main__':
    import sys

    if len(sys.argv) > 1:
        sys.exit(run_analyzer_cli())
    else:
        print("HTML Structure Analyzer")
        print("\nUsage:")
        print("  python -m scripts.html_analyzer --project-id PROJECT_ID")
        print("\nEnvironment:")
        print(f"  OPENROUTER_API_KEY: {'Set' if os.getenv('OPENROUTER_API_KEY') else 'Not set'}")
