"""
Enhanced Research Engine

Combines Perplexity web search + Selenium scraping + Claude synthesis.

Workflow:
1. User selects up to 3 keywords from cluster
2. Perplexity Sonar web search for each keyword (1-3 calls)
3. Extract URLs from citations
4. Selenium scrapes URLs (max 30 total)
5. Extract content + images
6. Claude synthesizes all content → research.md with inline citations
"""

import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
from datetime import datetime

from scripts.perplexity_client import PerplexityClient
from scripts.research_scraper import ResearchScraper
from scripts.claude_client import ClaudeClient
from scripts.project_manager import ProjectManager
from scripts.utils import load_prompt_template


class EnhancedResearchEngine:
    """
    Enhanced research engine with Perplexity + Selenium + Claude synthesis.

    Features:
    - Perplexity web search for real-world validation
    - URL scraping with retry logic
    - Image extraction (logos + hi-res)
    - Claude synthesis with inline citations
    - Progress tracking for frontend
    """

    def __init__(self, workspace_id: str = "default"):
        self.workspace_id = workspace_id
        # Use absolute path from project root
        project_root = Path(__file__).parent.parent
        self.workspace_path = project_root / "workspaces" / workspace_id

        # Initialize project manager (handles all path logic like old ResearchEngine)
        self.project_manager = ProjectManager()

        # Initialize clients
        self.perplexity_client = PerplexityClient(workspace_id=workspace_id)
        self.claude_client = ClaudeClient(workspace_id=workspace_id)
        self.scraper = ResearchScraper(workspace_id=workspace_id, num_browsers=3)

        # Ensure directories
        self.workspace_path.mkdir(parents=True, exist_ok=True)
        (self.workspace_path / "research").mkdir(exist_ok=True)

    def generate_research(
        self,
        keywords: List[str],
        topic: str,
        cluster_keywords: Optional[List[str]] = None,
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """
        Generate comprehensive research for keywords.

        Args:
            keywords: List of 1-3 keywords for deep Perplexity research
            topic: Main topic/title for research
            cluster_keywords: Optional full cluster keywords for optimization context
            progress_callback: Optional callback(step, message)

        Returns:
            {
                'success': bool,
                'research_file': str,
                'perplexity_results': List[Dict],
                'scraped_urls': int,
                'total_images': int,
                'error': str (if failed)
            }
        """

        # Validate keywords
        if not keywords or len(keywords) > 3:
            return {
                'success': False,
                'error': f'Please provide 1-3 keywords. You provided {len(keywords)}.',
                'research_file': None
            }

        self._log_progress(progress_callback, 0, f"Starting research for {len(keywords)} keywords...")

        # Step 1: Perplexity web search
        self._log_progress(progress_callback, 10, "Running Perplexity web searches...")
        perplexity_results = self._run_perplexity_searches(keywords, progress_callback)

        # Extract all URLs
        all_urls = []
        for result in perplexity_results:
            if result['success']:
                all_urls.extend(result.get('citations', []))

        # Deduplicate and limit to 30
        all_urls = list(dict.fromkeys(all_urls))[:30]

        self._log_progress(
            progress_callback,
            30,
            f"Found {len(all_urls)} unique URLs to scrape"
        )

        # Step 2: Scrape URLs
        if all_urls:
            self._log_progress(progress_callback, 40, f"Scraping {len(all_urls)} URLs...")

            # Create output directory
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            scrape_dir = self.workspace_path / "research" / f"scrape_{timestamp}"

            scrape_result = self._scrape_urls_with_progress(
                urls=all_urls,
                output_dir=scrape_dir,
                progress_callback=progress_callback,
                progress_start=40,
                progress_end=70
            )
        else:
            self._log_progress(progress_callback, 70, "No URLs to scrape, using Perplexity data only")
            scrape_result = {
                'success': True,
                'scraped_count': 0,
                'failed_count': 0,
                'results': []
            }
            scrape_dir = None

        # Step 3: Synthesize research with Claude
        self._log_progress(progress_callback, 75, "Synthesizing research with Claude...")

        synthesis_result = self._synthesize_research(
            topic=topic,
            keywords=keywords,
            cluster_keywords=cluster_keywords,
            perplexity_results=perplexity_results,
            scrape_result=scrape_result,
            scrape_dir=scrape_dir,
            progress_callback=progress_callback
        )

        if not synthesis_result['success']:
            return {
                'success': False,
                'error': synthesis_result['error'],
                'research_file': None
            }

        self._log_progress(progress_callback, 90, "Saving research file...")

        # Step 4: Save research file
        research_file = self._save_research(
            topic=topic,
            content=synthesis_result['content'],
            metadata={
                'keywords': keywords,
                'perplexity_calls': len(perplexity_results),
                'urls_scraped': scrape_result['scraped_count'],
                'urls_failed': scrape_result['failed_count'],
                'total_images': synthesis_result.get('total_images', 0)
            }
        )

        self._log_progress(progress_callback, 100, "Research generation complete!")

        # Calculate total images
        total_images = sum(len(r.get('images', [])) for r in scrape_result['results'])

        return {
            'success': True,
            'research_file': str(research_file),
            'perplexity_results': perplexity_results,
            'scraped_urls': scrape_result['scraped_count'],
            'total_images': total_images
        }

    def generate_research_for_project(
        self,
        project_id: str,
        keywords: List[str] = None,
        additional_context: str = "",
        progress_callback: Optional[Callable] = None
    ) -> bool:
        """
        Wrapper method for backward compatibility with old API.
        Generates research for a specific project.

        Args:
            project_id: Project ID
            keywords: Optional keywords (will use project keywords if not provided)
            additional_context: Additional context for research
            progress_callback: Optional callback for SSE progress updates (progress, message)

        Returns:
            bool: Success status
        """
        try:
            # Use ProjectManager to load project (handles all path logic)
            project_data = self.project_manager.get_project(project_id)
            if not project_data:
                print(f"[ERROR] Project not found: {project_id}")
                return False

            # Update project status
            self.project_manager.update_project_status(project_id, "research", "researching")

            # Get topic and keywords from project
            topic = project_data.get('title', 'Research Topic')

            # Use provided keywords or get from project
            if not keywords:
                keywords = project_data.get('keywords', [])

            if not keywords:
                print(f"[ERROR] No keywords provided or found in project")
                return False

            # Call main research generation
            print(f"[Research] Generating research for project: {project_id}")
            print(f"[Research] Topic: {topic}")
            print(f"[Research] Keywords: {keywords[:3]}")  # Limit to 3

            result = self.generate_research(
                keywords=keywords[:3],  # Limit to 3 keywords
                topic=topic,
                cluster_keywords=keywords,  # Pass all keywords as context
                progress_callback=progress_callback  # Pass SSE callback through
            )

            if not result or not result.get('success'):
                error_msg = result.get('error', 'Unknown error') if result else 'No result returned'
                print(f"[ERROR] Research generation failed: {error_msg}")
                self.project_manager.update_project_status(project_id, "research", "failed")
                return False

            # Main generate_research() already saved the file to workspace/research/
            # We need to copy/move it to the project directory
            source_file = Path(result.get('research_file'))
            project_dir = self.project_manager.get_project_dir(project_id)
            dest_file = project_dir / "research.md"

            # Copy research file to project directory (Windows-safe)
            if source_file.exists():
                try:
                    # Use read/write instead of shutil.copy2 to avoid Windows path length issues
                    content = source_file.read_text(encoding='utf-8')
                    dest_file.write_text(content, encoding='utf-8')
                    print(f"[OK] Research saved to {dest_file}")
                except Exception as e:
                    print(f"[WARNING] Failed to copy research file: {e}")
                    # Try with binary mode as fallback
                    try:
                        content = source_file.read_bytes()
                        dest_file.write_bytes(content)
                        print(f"[OK] Research saved to {dest_file} (binary mode)")
                    except Exception as e2:
                        print(f"[ERROR] Failed to copy research file with both methods: {e2}")
            else:
                print(f"[WARNING] Source research file not found: {source_file}")

            print(f"[OK] Scraped {result.get('scraped_urls', 0)} URLs, extracted {result.get('total_images', 0)} images")

            # Update project status to research complete
            self.project_manager.update_project_status(project_id, "research", "research_complete")

            return True

        except Exception as e:
            print(f"[ERROR] Failed to generate research for project: {e}")
            import traceback
            traceback.print_exc()
            self.project_manager.update_project_status(project_id, "research", "failed")
            return False

    def _run_perplexity_searches(
        self,
        keywords: List[str],
        progress_callback: Optional[Callable] = None
    ) -> List[Dict[str, Any]]:
        """Run Perplexity search for each keyword."""

        results = []

        for i, keyword in enumerate(keywords):
            # Create optimized query
            query = self.perplexity_client.create_search_query(
                keyword=keyword,
                focus="real examples, case studies, and documented results"
            )

            # Search with retry
            result = self.perplexity_client.search_with_retry(query, max_retries=3)

            results.append({
                'keyword': keyword,
                'success': result['success'],
                'content': result.get('content', ''),
                'citations': result.get('citations', []),
                'usage': result.get('usage', {}),
                'error': result.get('error')
            })

            # Progress update
            progress = 10 + int((i + 1) / len(keywords) * 20)
            self._log_progress(
                progress_callback,
                progress,
                f"Perplexity search {i + 1}/{len(keywords)}: {keyword}"
            )

            # Small delay between searches
            if i < len(keywords) - 1:
                time.sleep(1)

        return results

    def _scrape_urls_with_progress(
        self,
        urls: List[str],
        output_dir: Path,
        progress_callback: Optional[Callable],
        progress_start: int,
        progress_end: int
    ) -> Dict[str, Any]:
        """Scrape URLs with progress mapping."""

        # Create progress wrapper
        def scrape_progress(percent, message):
            # Map scraper's 0-100% to our progress range
            mapped_progress = progress_start + int((percent / 100) * (progress_end - progress_start))
            self._log_progress(progress_callback, mapped_progress, message)

        return self.scraper.scrape_urls(
            urls=urls,
            output_dir=output_dir,
            max_urls=15,  # Limit to 15 URLs (5 per keyword) to prevent Claude context truncation
            progress_callback=scrape_progress
        )

    def _synthesize_research(
        self,
        topic: str,
        keywords: List[str],
        cluster_keywords: Optional[List[str]],
        perplexity_results: List[Dict],
        scrape_result: Dict[str, Any],
        scrape_dir: Optional[Path],
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """
        Synthesize research using Claude with massive context window.

        Uses Claude Sonnet 4.5 with 200k token context to consume ALL research data.
        Optimizes content for cluster keywords if provided.
        """

        print("\n[Claude Synthesis] Starting research synthesis...")
        self._log_progress(progress_callback, 76, "Preparing research data for Claude synthesis...")

        # Use cluster keywords if provided, otherwise use research keywords
        if cluster_keywords:
            print(f"[Claude Synthesis] Optimizing for {len(cluster_keywords)} cluster keywords")
            optimization_keywords = cluster_keywords
        else:
            print(f"[Claude Synthesis] Optimizing for {len(keywords)} research keywords")
            optimization_keywords = keywords

        # Collect all content
        perplexity_content = []
        for result in perplexity_results:
            if result['success']:
                perplexity_content.append({
                    'keyword': result['keyword'],
                    'content': result['content'],
                    'citations': result['citations']
                })

        # Collect scraped content
        scraped_content = []
        if scrape_dir and scrape_result['success']:
            for result in scrape_result['results']:
                if result['status'] == 'ok' and result['content_file']:
                    try:
                        with open(result['content_file'], 'r', encoding='utf-8') as f:
                            content = f.read()
                            scraped_content.append({
                                'url': result['url'],
                                'content': content,
                                'images': result.get('images', [])
                            })
                    except:
                        continue

        print(f"[Claude Synthesis] Data summary:")
        print(f"[Claude Synthesis]   - Perplexity results: {len(perplexity_content)}")
        print(f"[Claude Synthesis]   - Scraped sources: {len(scraped_content)}")

        # Count total images
        total_images = sum(len(sc.get('images', [])) for sc in scraped_content)
        print(f"[Claude Synthesis]   - Total images: {total_images}")

        # Format Perplexity content
        perplexity_str = ""
        for i, pc in enumerate(perplexity_content, 1):
            perplexity_str += f"\n### Keyword {i}: {pc['keyword']}\n\n"
            perplexity_str += f"{pc['content']}\n\n"
            if pc['citations']:
                perplexity_str += f"**Citations:**\n"
                for url in pc['citations']:
                    perplexity_str += f"- {url}\n"
                perplexity_str += "\n"

        # Format scraped content (limit to first 100k chars per source to fit in context)
        scraped_str = ""
        for i, sc in enumerate(scraped_content, 1):
            scraped_str += f"\n### Source {i}: {sc['url']}\n\n"
            # Truncate very long content to fit in context
            content = sc['content'][:100000] if len(sc['content']) > 100000 else sc['content']
            scraped_str += f"{content}\n\n"
            if sc.get('images'):
                scraped_str += f"**Images ({len(sc['images'])}):**\n"
                for img in sc['images'][:20]:  # Max 20 images per source
                    # Handle both old format (string) and new format (dict with metadata)
                    if isinstance(img, dict):
                        dimensions = f"{img.get('width', 0)}x{img.get('height', 0)}px" if img.get('width', 0) > 0 else "Unknown size"
                        scraped_str += f"- URL: {img['url']}\n"
                        scraped_str += f"  Dimensions: {dimensions}\n"
                        scraped_str += f"  ALT: {img.get('alt', 'Image')}\n"
                        scraped_str += f"  Source: {img.get('source_url', sc['url'])}\n"
                    else:
                        # Old format: just URL string
                        scraped_str += f"- {img}\n"
                scraped_str += "\n"

        # Load prompt template and inject data
        final_prompt = load_prompt_template('research_synthesis_prompt', {
            'TOPIC': topic,
            'KEYWORDS': ', '.join(keywords),
            'CLUSTER_KEYWORDS': ', '.join(optimization_keywords),
            'PERPLEXITY_CONTENT': perplexity_str,
            'SCRAPED_CONTENT': scraped_str,
            'M': str(len(perplexity_content)),
            'N': str(len(scraped_content))
        })

        print(f"[Claude Synthesis] Prompt size: ~{len(final_prompt)} characters")
        print(f"[Claude Synthesis] Calling Claude Sonnet 4.5 (this may take 30-60 seconds)...")
        print(f"[Claude Synthesis] Using MASSIVE context window (200k tokens) to consume all research data\n")

        self._log_progress(progress_callback, 80, "Calling Claude API to synthesize research (30-60s)...")

        # Call Claude with MASSIVE context window and retry logic
        result = self.claude_client.generate_with_retry(
            prompt=final_prompt,
            max_tokens=16000,  # Large output for comprehensive research
            temperature=0.6,    # Balanced creativity
            response_format="text",  # Markdown output, not JSON
            max_retries=3
        )

        self._log_progress(progress_callback, 88, "Claude synthesis complete, finalizing research...")

        if result['success']:
            markdown = result['content']
            print(f"\n[Claude Synthesis] SUCCESS! Generated comprehensive research document")
            print(f"[Claude Synthesis] Document length: {len(markdown)} characters")
            print(f"[Claude Synthesis] API Cost: ${result['usage']['total_cost']}")
            print(f"[Claude Synthesis]   - Input tokens: {result['usage']['input_tokens']:,}")
            print(f"[Claude Synthesis]   - Output tokens: {result['usage']['output_tokens']:,}\n")

            return {
                'success': True,
                'content': markdown,
                'total_images': total_images,
                'api_cost': result['usage']['total_cost'],
                'tokens_used': result['usage']['input_tokens'] + result['usage']['output_tokens']
            }
        else:
            print(f"\n[Claude Synthesis] ERROR: {result.get('error', 'Unknown error')}")
            print(f"[Claude Synthesis] Falling back to template-based synthesis\n")

            return self._create_fallback_synthesis(topic, keywords, perplexity_content, scraped_content, total_images)

    def _create_fallback_synthesis(
        self,
        topic: str,
        keywords: List[str],
        perplexity_content: List[Dict],
        scraped_content: List[Dict],
        total_images: int
    ) -> Dict[str, Any]:
        """Create fallback synthesis when Claude API fails."""

        md = f"# {topic}\n\n"
        md += f"**Keywords:** {', '.join(keywords)}\n\n"
        md += f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        md += "---\n\n"

        # Overview
        md += "## Overview\n\n"
        md += f"Comprehensive research on {topic}, covering {len(keywords)} key areas.\n\n"

        # Perplexity Insights
        if perplexity_content:
            md += "## Web Research Insights\n\n"
            for i, pc in enumerate(perplexity_content, 1):
                md += f"### {i}. {pc['keyword'].title()}\n\n"
                md += pc['content'][:500] + "...\n\n"
                if pc['citations']:
                    md += "**Sources:**\n"
                    for j, url in enumerate(pc['citations'][:3], 1):
                        md += f"{j}. [{url}]({url})\n"
                    md += "\n"

        # Scraped Content Summary
        if scraped_content:
            md += "## Detailed Analysis\n\n"
            md += f"Analyzed {len(scraped_content)} sources in detail.\n\n"

            for i, sc in enumerate(scraped_content[:5], 1):
                md += f"### Source {i}\n\n"
                md += f"**URL:** [{sc['url']}]({sc['url']})\n\n"

                # Extract first paragraph from content
                lines = sc['content'].split('\n')
                excerpt = next((line for line in lines if len(line) > 50), '')
                md += f"{excerpt[:300]}...\n\n"

                if sc['images']:
                    md += f"**Images found:** {len(sc['images'])}\n\n"

        # Key Takeaways
        md += "## Key Takeaways\n\n"
        md += f"1. Research conducted on {len(keywords)} primary keywords\n"
        md += f"2. {len(perplexity_content)} web searches with citations\n"
        md += f"3. {len(scraped_content)} sources analyzed in detail\n"
        md += f"4. Total images extracted: {total_images}\n\n"

        # Next Steps
        md += "## Next Steps\n\n"
        md += "- Review scraped sources for additional insights\n"
        md += "- Validate citations and examples\n"
        md += "- Extract relevant images for content\n"
        md += "- Develop content outline based on research\n\n"

        md += "---\n\n"
        md += "*Note: This is a fallback synthesis. Claude API integration failed or unavailable.*\n"

        return {
            'success': True,
            'content': md,
            'total_images': total_images,
            'api_cost': 0,
            'tokens_used': 0
        }

    def _save_research(
        self,
        topic: str,
        content: str,
        metadata: Dict[str, Any]
    ) -> Path:
        """Save research to markdown file."""

        # Create safe filename
        safe_name = topic.lower().replace(' ', '_')[:50]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{safe_name}_{timestamp}.md"

        research_file = self.workspace_path / "research" / filename

        # Save markdown
        with open(research_file, 'w', encoding='utf-8') as f:
            f.write(content)

        # Save metadata
        meta_file = research_file.with_suffix('.json')
        with open(meta_file, 'w', encoding='utf-8') as f:
            json.dump({
                'topic': topic,
                'timestamp': datetime.now().isoformat(),
                'research_file': str(research_file),
                **metadata
            }, f, indent=2)

        return research_file

    def _log_progress(self, callback: Optional[Callable], progress: int, message: str):
        """Log progress if callback provided."""
        if callback:
            callback(progress, message)
        else:
            print(f"[{progress}%] {message}")


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("Enhanced Research Engine - Test")
    print("=" * 60)

    engine = EnhancedResearchEngine()

    test_keywords = ["ai video tools", "sora ai"]
    test_topic = "AI Video Generation Tools Research"

    print(f"\nKeywords: {test_keywords}")
    print(f"Topic: {test_topic}")
    print("\nGenerating research...\n")

    result = engine.generate_research(
        keywords=test_keywords,
        topic=test_topic
    )

    print("\n" + "=" * 60)
    print("RESULT:")
    print("=" * 60)
    print(json.dumps(result, indent=2))
