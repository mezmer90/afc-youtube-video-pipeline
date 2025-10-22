"""
Screenshot Tool for YouTube Video Pipeline Engine
Automated screenshot capture using Playwright
"""

from pathlib import Path
from typing import Optional, List, Dict, Any
import re
import asyncio
from datetime import datetime

from scripts.project_manager import ProjectManager
from scripts.utils import read_markdown, write_json, read_json, get_timestamp


class ScreenshotTool:
    """
    Captures screenshots using Playwright for video projects.
    """

    def __init__(self):
        """Initialize screenshot tool"""
        self.project_manager = ProjectManager()
        print("[OK] Screenshot tool initialized")

    async def capture_screenshot(
        self,
        url: str,
        output_path: Path,
        viewport_width: int = 1920,
        viewport_height: int = 1080,
        full_page: bool = False,
        wait_time: int = 2000
    ) -> bool:
        """
        Capture a screenshot using Playwright.

        Args:
            url: URL to capture
            output_path: Path to save screenshot
            viewport_width: Browser viewport width
            viewport_height: Browser viewport height
            full_page: Capture full page or just viewport
            wait_time: Time to wait for page load (ms)

        Returns:
            bool: True if successful
        """
        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                print(f"[INFO] Launching browser...")
                browser = await p.chromium.launch(headless=True)

                context = await browser.new_context(
                    viewport={'width': viewport_width, 'height': viewport_height}
                )

                page = await context.new_page()

                print(f"[INFO] Navigating to: {url}")
                await page.goto(url, wait_until='networkidle', timeout=30000)

                # Wait for additional content to load
                await page.wait_for_timeout(wait_time)

                print(f"[INFO] Capturing screenshot...")
                await page.screenshot(path=str(output_path), full_page=full_page)

                await browser.close()

                print(f"[OK] Screenshot saved: {output_path}")
                return True

        except ImportError:
            print("[ERROR] Playwright not installed")
            print("[INFO] To install Playwright, run these commands:")
            print("  1. pip install playwright")
            print("  2. playwright install chromium")
            print("[INFO] After installation, try capturing screenshots again.")
            return False
        except Exception as e:
            print(f"[ERROR] Screenshot capture failed: {e}")
            print(f"[INFO] Possible causes:")
            print(f"  • URL is unreachable or blocked")
            print(f"  • Network connection issues")
            print(f"  • Page requires authentication")
            print(f"  • Timeout (page took too long to load)")
            return False

    def auto_capture_from_research(
        self,
        project_id: str,
        viewport_width: int = 1920,
        viewport_height: int = 1080,
        full_page: bool = False,
        max_screenshots: int = 5
    ) -> int:
        """
        Auto-capture screenshots from URLs found in research.

        Args:
            project_id: Project ID
            viewport_width: Browser viewport width
            viewport_height: Browser viewport height
            full_page: Capture full page or just viewport
            max_screenshots: Maximum number of screenshots to capture

        Returns:
            int: Number of screenshots captured
        """
        print(f"\n{'='*60}")
        print(f"Auto-Capturing Screenshots: {project_id}")
        print(f"{'='*60}\n")

        # Load project
        project_data = self.project_manager.get_project(project_id)
        if not project_data:
            print(f"[ERROR] Project not found: {project_id}")
            return 0

        # Check if research exists (workspace-aware)
        project_dir = self.project_manager.get_project_dir(project_id)
        research_path = project_dir / 'research.md'

        if not research_path.exists():
            print(f"[ERROR] Research file not found. Generate research first.")
            return 0

        # Load research
        research_content = read_markdown(research_path)

        # Extract URLs from research
        urls = self._extract_urls_from_research(research_content)

        if not urls:
            print(f"[WARNING] No URLs found in research")
            print(f"[INFO] The research file does not contain any valid URLs to capture.")
            print(f"[INFO] Make sure your research includes:")
            print(f"  • Markdown links: [Text](https://example.com)")
            print(f"  • Plain URLs: https://example.com")
            print(f"[INFO] Image URLs (.png, .jpg, etc.) are automatically excluded.")
            return 0

        # Limit number of screenshots
        urls_to_capture = urls[:max_screenshots]

        if len(urls) > max_screenshots:
            print(f"[OK] Found {len(urls)} URLs, capturing first {max_screenshots}")
        else:
            print(f"[OK] Found {len(urls_to_capture)} URL(s) to capture")

        # Create screenshots directory
        screenshots_dir = project_dir / 'screenshots'
        screenshots_dir.mkdir(exist_ok=True)

        # Initialize screenshot metadata
        metadata = self._load_screenshot_metadata(project_id)

        # Capture screenshots
        captured = 0
        for i, url_data in enumerate(urls_to_capture, 1):
            url = url_data['url']
            description = url_data.get('description', '')

            # Generate filename
            timestamp = get_timestamp()
            filename = f"auto_{i}_{timestamp}.png"
            output_path = screenshots_dir / filename

            print(f"\n[{i}/{len(urls_to_capture)}] Capturing: {url}")

            # Run async capture
            success = asyncio.run(self.capture_screenshot(
                url=url,
                output_path=output_path,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
                full_page=full_page
            ))

            if success:
                captured += 1

                # Add to metadata
                metadata['screenshots'].append({
                    'filename': filename,
                    'url': url,
                    'description': description,
                    'captured_date': datetime.now().isoformat(),
                    'auto_captured': True,
                    'viewport': f"{viewport_width}x{viewport_height}",
                    'full_page': full_page
                })

        # Save metadata
        self._save_screenshot_metadata(project_id, metadata)

        print(f"\n{'='*60}")
        print(f"[OK] Captured {captured}/{len(urls_to_capture)} screenshots")
        print(f"[OK] Saved to: {screenshots_dir}")
        print(f"{'='*60}\n")

        return captured

    def manual_capture(
        self,
        project_id: str,
        url: str,
        description: str = "",
        viewport_width: int = 1920,
        viewport_height: int = 1080,
        full_page: bool = False,
        filename: Optional[str] = None
    ) -> bool:
        """
        Manually capture a screenshot.

        Args:
            project_id: Project ID
            url: URL to capture
            description: Description of screenshot
            viewport_width: Browser viewport width
            viewport_height: Browser viewport height
            full_page: Capture full page or just viewport
            filename: Custom filename (optional)

        Returns:
            bool: True if successful
        """
        print(f"\n{'='*60}")
        print(f"Manual Screenshot Capture: {project_id}")
        print(f"{'='*60}\n")

        # Load project
        project_data = self.project_manager.get_project(project_id)
        if not project_data:
            print(f"[ERROR] Project not found: {project_id}")
            return False

        # Create screenshots directory (workspace-aware)
        project_dir = self.project_manager.get_project_dir(project_id)
        screenshots_dir = project_dir / 'screenshots'
        screenshots_dir.mkdir(exist_ok=True)

        # Generate filename if not provided
        if not filename:
            timestamp = get_timestamp()
            # Slugify description for filename
            if description:
                slug = re.sub(r'[^a-z0-9]+', '_', description.lower())[:30]
                filename = f"manual_{slug}_{timestamp}.png"
            else:
                filename = f"manual_{timestamp}.png"

        output_path = screenshots_dir / filename

        print(f"[OK] URL: {url}")
        print(f"[OK] Output: {filename}")

        # Capture screenshot
        success = asyncio.run(self.capture_screenshot(
            url=url,
            output_path=output_path,
            viewport_width=viewport_width,
            viewport_height=viewport_height,
            full_page=full_page
        ))

        if success:
            # Load metadata
            metadata = self._load_screenshot_metadata(project_id)

            # Add to metadata
            metadata['screenshots'].append({
                'filename': filename,
                'url': url,
                'description': description,
                'captured_date': datetime.now().isoformat(),
                'auto_captured': False,
                'viewport': f"{viewport_width}x{viewport_height}",
                'full_page': full_page
            })

            # Save metadata
            self._save_screenshot_metadata(project_id, metadata)

            print(f"\n[OK] Screenshot captured successfully!")
            return True
        else:
            print(f"\n[ERROR] Screenshot capture failed")
            return False

    def list_screenshots(self, project_id: str) -> List[Dict[str, Any]]:
        """
        List all screenshots for a project.

        Args:
            project_id: Project ID

        Returns:
            List of screenshot metadata dicts
        """
        metadata = self._load_screenshot_metadata(project_id)
        return metadata.get('screenshots', [])

    def delete_screenshot(self, project_id: str, filename: str) -> bool:
        """
        Delete a screenshot and its metadata.

        Args:
            project_id: Project ID
            filename: Screenshot filename

        Returns:
            bool: True if successful
        """
        project_dir = self.project_manager.get_project_dir(project_id)
        screenshot_path = project_dir / 'screenshots' / filename

        if not screenshot_path.exists():
            print(f"[ERROR] Screenshot not found: {filename}")
            return False

        # Delete file
        screenshot_path.unlink()

        # Remove from metadata
        metadata = self._load_screenshot_metadata(project_id)
        metadata['screenshots'] = [
            s for s in metadata['screenshots']
            if s['filename'] != filename
        ]
        self._save_screenshot_metadata(project_id, metadata)

        print(f"[OK] Deleted screenshot: {filename}")
        return True

    def _extract_urls_from_research(self, research_content: str) -> List[Dict[str, str]]:
        """
        Extract URLs from research content.
        Supports both markdown links [Text](URL) and plain URLs.

        Returns:
            List of dicts with 'url' and 'description'
        """
        urls = []
        seen = set()

        # Pattern 1: Extract markdown links [Text](URL)
        markdown_pattern = r'\[([^\]]+)\]\((https?://[^\)]+)\)'
        markdown_matches = re.findall(markdown_pattern, research_content)

        for text, url in markdown_matches:
            # Clean URL (remove trailing punctuation)
            url = re.sub(r'[.,;:]$', '', url)

            # Skip image URLs
            if url not in seen and not url.endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp')):
                seen.add(url)
                urls.append({
                    'url': url,
                    'description': text.strip()  # Use link text as description
                })

        # Pattern 2: Extract plain URLs not in markdown links
        # This regex excludes URLs that are inside () which are likely markdown
        plain_url_pattern = r'(?<!\()(https?://[^\s<>"{}|\\^`\[\]()]+)(?!\))'
        plain_urls = re.findall(plain_url_pattern, research_content)

        for url in plain_urls:
            # Clean URL (remove trailing punctuation)
            url = re.sub(r'[.,;:]$', '', url)

            # Skip image URLs and already-seen URLs
            if url not in seen and not url.endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp')):
                seen.add(url)

                # Try to extract description from context
                description = self._extract_url_description(research_content, url)

                urls.append({
                    'url': url,
                    'description': description
                })

        return urls

    def _extract_url_description(self, content: str, url: str) -> str:
        """Extract description/context for a URL."""
        # Find the line containing the URL
        for line in content.split('\n'):
            if url in line:
                # Remove markdown formatting and URL
                desc = re.sub(r'\*\*(.+?)\*\*', r'\1', line)
                desc = desc.replace(url, '').strip()
                desc = re.sub(r'^[-*•]\s*', '', desc)
                desc = re.sub(r'^\[.*?\]\(.*?\)', '', desc)
                return desc.strip()

        return ""

    def _load_screenshot_metadata(self, project_id: str) -> Dict[str, Any]:
        """Load screenshot metadata for a project."""
        project_dir = self.project_manager.get_project_dir(project_id)
        metadata_path = project_dir / 'screenshots' / 'metadata.json'

        if metadata_path.exists():
            return read_json(metadata_path, default={'screenshots': []})
        else:
            return {'screenshots': []}

    def _save_screenshot_metadata(self, project_id: str, metadata: Dict[str, Any]) -> bool:
        """Save screenshot metadata for a project."""
        project_dir = self.project_manager.get_project_dir(project_id)
        metadata_path = project_dir / 'screenshots' / 'metadata.json'

        return write_json(metadata_path, metadata)


# CLI interface
def run_screenshot_cli():
    """Command-line interface for screenshot tool."""
    import argparse

    parser = argparse.ArgumentParser(description='Capture screenshots for video project')
    parser.add_argument('--project-id', required=True, help='Project ID')

    subparsers = parser.add_subparsers(dest='command', help='Command to run')

    # Auto-capture command
    auto_parser = subparsers.add_parser('auto', help='Auto-capture from research URLs')
    auto_parser.add_argument('--max', type=int, default=5, help='Maximum number of screenshots')
    auto_parser.add_argument('--width', type=int, default=1920, help='Viewport width')
    auto_parser.add_argument('--height', type=int, default=1080, help='Viewport height')
    auto_parser.add_argument('--full-page', action='store_true', help='Capture full page')

    # Manual capture command
    manual_parser = subparsers.add_parser('manual', help='Manual screenshot capture')
    manual_parser.add_argument('--url', required=True, help='URL to capture')
    manual_parser.add_argument('--description', default='', help='Screenshot description')
    manual_parser.add_argument('--width', type=int, default=1920, help='Viewport width')
    manual_parser.add_argument('--height', type=int, default=1080, help='Viewport height')
    manual_parser.add_argument('--full-page', action='store_true', help='Capture full page')
    manual_parser.add_argument('--filename', help='Custom filename')

    # List command
    list_parser = subparsers.add_parser('list', help='List all screenshots')

    # Delete command
    delete_parser = subparsers.add_parser('delete', help='Delete a screenshot')
    delete_parser.add_argument('--filename', required=True, help='Filename to delete')

    args = parser.parse_args()

    # Initialize tool
    tool = ScreenshotTool()

    # Execute command
    if args.command == 'auto':
        captured = tool.auto_capture_from_research(
            project_id=args.project_id,
            viewport_width=args.width,
            viewport_height=args.height,
            full_page=args.full_page,
            max_screenshots=args.max
        )
        return 0 if captured > 0 else 1

    elif args.command == 'manual':
        success = tool.manual_capture(
            project_id=args.project_id,
            url=args.url,
            description=args.description,
            viewport_width=args.width,
            viewport_height=args.height,
            full_page=args.full_page,
            filename=args.filename
        )
        return 0 if success else 1

    elif args.command == 'list':
        screenshots = tool.list_screenshots(args.project_id)
        if screenshots:
            print(f"\n[OK] Screenshots for {args.project_id}:\n")
            for i, shot in enumerate(screenshots, 1):
                print(f"{i}. {shot['filename']}")
                print(f"   URL: {shot['url']}")
                print(f"   Description: {shot.get('description', 'N/A')}")
                print(f"   Captured: {shot['captured_date']}")
                print(f"   Auto: {shot.get('auto_captured', False)}")
                print()
        else:
            print(f"[INFO] No screenshots found for {args.project_id}")
        return 0

    elif args.command == 'delete':
        success = tool.delete_screenshot(args.project_id, args.filename)
        return 0 if success else 1

    else:
        parser.print_help()
        return 1


# Test screenshot tool
if __name__ == '__main__':
    import sys

    # Check if running as CLI
    if len(sys.argv) > 1:
        sys.exit(run_screenshot_cli())
    else:
        # Test mode
        print("Testing Screenshot Tool...\n")

        # Initialize
        tool = ScreenshotTool()

        # Check if test project exists
        pm = ProjectManager()
        test_project = pm.get_project("sora-ai-complete-guide-v1")

        if test_project:
            print(f"[OK] Found test project: {test_project['id']}")

            # Check if research exists (workspace-aware)
            project_dir = pm.get_project_dir(test_project['id'])
            research_path = project_dir / 'research.md'

            if research_path.exists():
                print(f"[OK] Research found: {research_path}")
                print("\nTo auto-capture screenshots, run:")
                print(f"  python -m scripts.screenshot_tool --project-id {test_project['id']} auto")
                print("\nTo manually capture a screenshot, run:")
                print(f"  python -m scripts.screenshot_tool --project-id {test_project['id']} manual --url https://example.com --description 'Homepage'")
            else:
                print("[INFO] No research found. Generate research first:")
                print(f"  python -m scripts.research_engine --project-id {test_project['id']}")
        else:
            print("[INFO] No test project found. Create one first:")
            print("  python -m scripts.project_manager")

        print("\n[OK] Screenshot tool ready!")
        print("\n[INFO] Note: Playwright must be installed:")
        print("  pip install playwright")
        print("  playwright install")
