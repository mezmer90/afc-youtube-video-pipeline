"""
Multi-Stage HTML Generation Pipeline
Generates HTML with progress tracking and stage management
"""

from pathlib import Path
from typing import Dict, List, Any, Optional, Callable
import json
from enum import Enum

from scripts.html_analyzer import HTMLAnalyzer
from scripts.html_generator import HTMLGenerator
from scripts.project_manager import ProjectManager


class GenerationStage(Enum):
    """HTML generation stages"""
    ANALYZING = "analyzing"
    EXTRACTING = "extracting"
    GENERATING_SIDEBAR = "generating_sidebar"
    GENERATING_PRESENTATION = "generating_presentation"
    FINALIZING = "finalizing"
    COMPLETE = "complete"
    ERROR = "error"


class HTMLPipeline:
    """
    Multi-stage HTML generation pipeline with progress tracking.
    """

    def __init__(self, progress_callback: Optional[Callable] = None):
        """
        Initialize HTML pipeline.

        Args:
            progress_callback: Optional callback function(stage, progress, message)
        """
        self.project_manager = ProjectManager()
        self.analyzer = HTMLAnalyzer()
        self.generator = HTMLGenerator(use_ai_analysis=False)  # We'll handle analysis ourselves
        self.progress_callback = progress_callback

        self.current_stage = None
        self.total_stages = 5

        print("[OK] HTML pipeline initialized")

    def generate(self, project_id: str, force_presentation: Optional[bool] = None) -> Dict[str, Any]:
        """
        Run complete HTML generation pipeline.

        Args:
            project_id: Project ID
            force_presentation: Force presentation generation (True/False/None for auto)

        Returns:
            Result dict with success status and generated files
        """
        result = {
            'success': False,
            'project_id': project_id,
            'files': {},
            'stages': [],
            'analysis': None,
            'error': None
        }

        try:
            # Stage 1: Analysis
            self._update_progress(GenerationStage.ANALYZING, 0, "Starting AI analysis...")
            analysis = self._run_analysis(project_id)
            result['analysis'] = analysis
            result['stages'].append({
                'stage': 'analyzing',
                'status': 'complete',
                'message': f"Determined video type: {analysis.get('video_type', 'unknown')}"
            })
            self._update_progress(GenerationStage.ANALYZING, 100, "Analysis complete")

            # Override presentation requirement if specified
            if force_presentation is not None:
                analysis['requires_presentation'] = force_presentation

            # Stage 2: Extract content
            self._update_progress(GenerationStage.EXTRACTING, 0, "Extracting content from script...")
            extraction_result = self._extract_content(project_id)
            result['stages'].append({
                'stage': 'extracting',
                'status': 'complete',
                'message': f"Extracted {extraction_result['sections']} sections"
            })
            self._update_progress(GenerationStage.EXTRACTING, 100, "Content extracted")

            # Stage 3: Generate sidebar
            self._update_progress(GenerationStage.GENERATING_SIDEBAR, 0, "Generating sidebar HTML...")
            sidebar_success = self._generate_sidebar(project_id, analysis)

            if sidebar_success:
                project_data = self.project_manager.get_project(project_id)
                result['files']['sidebar'] = project_data['files'].get('sidebar_html')
                result['stages'].append({
                    'stage': 'generating_sidebar',
                    'status': 'complete',
                    'message': 'Sidebar HTML generated'
                })
                self._update_progress(GenerationStage.GENERATING_SIDEBAR, 100, "Sidebar generated")
            else:
                raise Exception("Failed to generate sidebar HTML")

            # Stage 4: Generate presentation (if needed)
            if analysis.get('requires_presentation', True):
                self._update_progress(GenerationStage.GENERATING_PRESENTATION, 0, "Generating presentation HTML...")
                presentation_success = self._generate_presentation(project_id, analysis)

                if presentation_success:
                    project_data = self.project_manager.get_project(project_id)
                    result['files']['presentation'] = project_data['files'].get('presentation_html')
                    result['stages'].append({
                        'stage': 'generating_presentation',
                        'status': 'complete',
                        'message': 'Presentation HTML generated'
                    })
                    self._update_progress(GenerationStage.GENERATING_PRESENTATION, 100, "Presentation generated")
                else:
                    raise Exception("Failed to generate presentation HTML")
            else:
                result['stages'].append({
                    'stage': 'generating_presentation',
                    'status': 'skipped',
                    'message': 'Presentation not required for this video type'
                })

            # Stage 5: Finalize
            self._update_progress(GenerationStage.FINALIZING, 0, "Finalizing...")
            self._finalize(project_id, result)
            result['stages'].append({
                'stage': 'finalizing',
                'status': 'complete',
                'message': 'HTML generation complete'
            })
            self._update_progress(GenerationStage.FINALIZING, 100, "Generation complete")

            # Mark as complete
            result['success'] = True
            self._update_progress(GenerationStage.COMPLETE, 100, "All stages complete")

        except Exception as e:
            error_msg = str(e)
            print(f"[ERROR] Pipeline failed: {error_msg}")
            result['error'] = error_msg
            result['stages'].append({
                'stage': self.current_stage.value if self.current_stage else 'unknown',
                'status': 'error',
                'message': error_msg
            })
            self._update_progress(GenerationStage.ERROR, 0, f"Error: {error_msg}")

        return result

    def _run_analysis(self, project_id: str) -> Dict[str, Any]:
        """Run AI analysis stage."""
        self._update_progress(GenerationStage.ANALYZING, 30, "Analyzing script structure...")
        analysis = self.analyzer.analyze_project(project_id)
        self._update_progress(GenerationStage.ANALYZING, 80, "Analysis complete")
        return analysis

    def _extract_content(self, project_id: str) -> Dict[str, Any]:
        """Extract content from script."""
        from scripts.utils import read_markdown

        project_dir = self.project_manager.get_project_dir(project_id)
        script_path = project_dir / 'script.md'

        if not script_path.exists():
            raise Exception("Script file not found")

        self._update_progress(GenerationStage.EXTRACTING, 30, "Reading script file...")
        script_content = read_markdown(script_path)

        self._update_progress(GenerationStage.EXTRACTING, 60, "Parsing sections...")
        sections = self.generator._parse_script_sections(script_content)

        return {
            'sections': len(sections),
            'content_length': len(script_content)
        }

    def _generate_sidebar(self, project_id: str, analysis: Dict[str, Any]) -> bool:
        """Generate sidebar HTML."""
        self._update_progress(GenerationStage.GENERATING_SIDEBAR, 20, "Loading templates...")
        self._update_progress(GenerationStage.GENERATING_SIDEBAR, 40, "Processing script sections...")
        self._update_progress(GenerationStage.GENERATING_SIDEBAR, 60, "Generating HTML...")

        success = self.generator.generate_sidebar(project_id, analysis=analysis)

        self._update_progress(GenerationStage.GENERATING_SIDEBAR, 90, "Saving sidebar HTML...")
        return success

    def _generate_presentation(self, project_id: str, analysis: Dict[str, Any]) -> bool:
        """Generate presentation HTML."""
        self._update_progress(GenerationStage.GENERATING_PRESENTATION, 20, "Determining slide structure...")

        slide_count = len(analysis.get('slide_structure', []))
        self._update_progress(GenerationStage.GENERATING_PRESENTATION, 40, f"Generating {slide_count} slides...")

        success = self.generator.generate_presentation(project_id, analysis=analysis)

        self._update_progress(GenerationStage.GENERATING_PRESENTATION, 90, "Saving presentation HTML...")
        return success

    def _finalize(self, project_id: str, result: Dict[str, Any]) -> None:
        """Finalize generation and update project metadata."""
        project_data = self.project_manager.get_project(project_id)
        if project_data:
            project_data['stage'] = 'html_complete'
            project_data['status'] = 'html'
            self.project_manager.save_project(project_data)

        # Save pipeline result
        project_dir = self.project_manager.get_project_dir(project_id)
        result_path = project_dir / 'html_generation_result.json'

        try:
            with open(result_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2)
        except Exception as e:
            print(f"[WARNING] Failed to save generation result: {e}")

    def _update_progress(self, stage: GenerationStage, progress: int, message: str):
        """Update progress and call callback if provided."""
        self.current_stage = stage

        # Calculate overall progress (across all stages)
        stage_weights = {
            GenerationStage.ANALYZING: 20,
            GenerationStage.EXTRACTING: 10,
            GenerationStage.GENERATING_SIDEBAR: 30,
            GenerationStage.GENERATING_PRESENTATION: 30,
            GenerationStage.FINALIZING: 10,
        }

        stage_order = [
            GenerationStage.ANALYZING,
            GenerationStage.EXTRACTING,
            GenerationStage.GENERATING_SIDEBAR,
            GenerationStage.GENERATING_PRESENTATION,
            GenerationStage.FINALIZING,
        ]

        # Calculate overall progress
        overall_progress = 0
        for s in stage_order:
            if s == stage:
                overall_progress += (progress / 100) * stage_weights.get(s, 0)
                break
            else:
                overall_progress += stage_weights.get(s, 0)

        # Cap at 100
        overall_progress = min(100, overall_progress)

        print(f"[{stage.value.upper()}] {progress}% - {message}")

        if self.progress_callback:
            self.progress_callback(stage.value, overall_progress, message)

    def get_stage_info(self, stage: GenerationStage) -> Dict[str, str]:
        """Get human-readable info about a stage."""
        stage_info = {
            GenerationStage.ANALYZING: {
                'title': 'Analyzing Script',
                'description': 'AI is analyzing your script to determine optimal structure'
            },
            GenerationStage.EXTRACTING: {
                'title': 'Extracting Content',
                'description': 'Parsing script sections and extracting content'
            },
            GenerationStage.GENERATING_SIDEBAR: {
                'title': 'Generating Sidebar',
                'description': 'Creating recording guide HTML with script sections'
            },
            GenerationStage.GENERATING_PRESENTATION: {
                'title': 'Generating Presentation',
                'description': 'Creating presentation slides HTML'
            },
            GenerationStage.FINALIZING: {
                'title': 'Finalizing',
                'description': 'Saving files and updating project metadata'
            },
            GenerationStage.COMPLETE: {
                'title': 'Complete',
                'description': 'HTML generation completed successfully'
            },
            GenerationStage.ERROR: {
                'title': 'Error',
                'description': 'An error occurred during generation'
            }
        }

        return stage_info.get(stage, {'title': stage.value, 'description': ''})


# CLI interface
def run_pipeline_cli():
    """Command-line interface for HTML pipeline."""
    import argparse

    parser = argparse.ArgumentParser(description='Generate HTML using multi-stage pipeline')
    parser.add_argument('--project-id', required=True, help='Project ID')
    parser.add_argument('--force-presentation', action='store_true', help='Force presentation generation')
    parser.add_argument('--no-presentation', action='store_true', help='Skip presentation generation')

    args = parser.parse_args()

    # Determine presentation setting
    force_presentation = None
    if args.force_presentation:
        force_presentation = True
    elif args.no_presentation:
        force_presentation = False

    # Initialize pipeline
    def progress_callback(stage, progress, message):
        print(f"[PROGRESS] {stage}: {progress:.1f}% - {message}")

    pipeline = HTMLPipeline(progress_callback=progress_callback)

    # Run pipeline
    result = pipeline.generate(args.project_id, force_presentation=force_presentation)

    print("\n" + "="*60)
    print("PIPELINE RESULT")
    print("="*60)
    print(json.dumps(result, indent=2))

    return 0 if result['success'] else 1


if __name__ == '__main__':
    import sys

    if len(sys.argv) > 1:
        sys.exit(run_pipeline_cli())
    else:
        print("HTML Generation Pipeline")
        print("\nUsage:")
        print("  python -m scripts.html_pipeline --project-id PROJECT_ID")
        print("\nOptions:")
        print("  --force-presentation  : Force presentation generation")
        print("  --no-presentation     : Skip presentation generation")
