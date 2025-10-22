"""
Enhanced Research Scraper

Adapted from seleniumscraper.py for research generation workflow.
- Scrapes URLs from Perplexity citations
- Extracts content, images (max 20/page, logos any size + hi-res 400x400 minimum)
- Saves to markdown files with images
- Retry logic with fallback
- Progress callbacks for frontend updates
"""

import os
import json
import re
import time
import queue
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
from urllib.parse import urlparse, urljoin

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager


class ResearchScraper:
    """
    Web scraper for research generation.

    Features:
    - Multi-threaded scraping with browser pool
    - Image extraction with size filtering
    - Markdown output with inline images
    - Retry logic (3 attempts)
    - Progress tracking
    """

    def __init__(
        self,
        workspace_id: str = "default",
        num_browsers: int = 3,
        headless: bool = True,
        page_load_timeout: int = 30
    ):
        self.workspace_id = workspace_id
        self.workspace_path = Path(f"workspaces/{workspace_id}")
        self.num_browsers = num_browsers
        self.headless = headless
        self.page_load_timeout = page_load_timeout

        # Ensure directories
        self.workspace_path.mkdir(parents=True, exist_ok=True)

    def scrape_urls(
        self,
        urls: List[str],
        output_dir: Path,
        max_urls: int = 30,
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """
        Scrape multiple URLs and save results.

        Args:
            urls: List of URLs to scrape
            output_dir: Directory to save results
            max_urls: Maximum URLs to scrape (default 30)
            progress_callback: Optional callback(step, message)

        Returns:
            {
                'success': bool,
                'scraped_count': int,
                'failed_count': int,
                'results': [
                    {
                        'url': str,
                        'status': 'ok|error',
                        'content_file': str,
                        'images': List[str],
                        'error': str (if failed)
                    }
                ]
            }
        """

        # Limit URLs
        urls = urls[:max_urls]

        if not urls:
            return {
                'success': False,
                'error': 'No URLs provided',
                'scraped_count': 0,
                'failed_count': 0,
                'results': []
            }

        # Ensure output directory
        output_dir.mkdir(parents=True, exist_ok=True)

        # Progress
        self._log_progress(progress_callback, 0, f"Starting scraper with {len(urls)} URLs...")

        # Create queue and fill it
        url_queue = queue.Queue()
        for url in urls:
            url_queue.put(url)

        # Results storage
        results = []
        results_lock = threading.Lock()

        # Worker count
        num_workers = min(self.num_browsers, len(urls))

        # Done event
        done_event = threading.Event()

        # Worker function
        def worker(worker_id: int):
            driver = None
            try:
                driver = self._build_driver()

                while not done_event.is_set():
                    try:
                        url = url_queue.get(timeout=1)
                    except queue.Empty:
                        if done_event.is_set():
                            break
                        continue

                    if url is None:
                        url_queue.task_done()
                        break

                    # Scrape with retry
                    result = self._scrape_url_with_retry(
                        driver=driver,
                        url=url,
                        output_dir=output_dir,
                        max_retries=3
                    )

                    # Store result
                    with results_lock:
                        results.append(result)

                        # Progress update with image count
                        completed = len(results)
                        total = len(urls)
                        progress = int((completed / total) * 100)

                        # Count total images found so far
                        total_images = sum(len(r.get('images', [])) for r in results if r['status'] == 'ok')

                        self._log_progress(
                            progress_callback,
                            progress,
                            f"Scraped {completed}/{total} URLs ({total_images} images found)"
                        )

                    url_queue.task_done()

            except Exception as e:
                print(f"[Worker {worker_id}] Critical error: {e}")
            finally:
                if driver:
                    try:
                        driver.quit()
                    except:
                        pass

        # Start workers
        threads = []
        for i in range(num_workers):
            t = threading.Thread(target=worker, args=(i + 1,), daemon=True)
            t.start()
            threads.append(t)

        try:
            # Wait for completion
            url_queue.join()
        except KeyboardInterrupt:
            print("Interrupted by user")
        finally:
            # Stop workers
            done_event.set()
            for _ in range(num_workers):
                url_queue.put(None)

            # Join threads
            for t in threads:
                t.join(timeout=10)

        # Calculate stats
        scraped_count = sum(1 for r in results if r['status'] == 'ok')
        failed_count = sum(1 for r in results if r['status'] == 'error')

        return {
            'success': True,
            'scraped_count': scraped_count,
            'failed_count': failed_count,
            'results': results
        }

    def _scrape_url_with_retry(
        self,
        driver: webdriver.Chrome,
        url: str,
        output_dir: Path,
        max_retries: int = 3
    ) -> Dict[str, Any]:
        """Scrape URL with retry logic."""

        for attempt in range(max_retries):
            try:
                result = self._scrape_url(driver, url, output_dir)
                if result['status'] == 'ok':
                    return result

                # Retry on error
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff
                    continue

            except Exception as e:
                if attempt == max_retries - 1:
                    return {
                        'url': url,
                        'status': 'error',
                        'error': str(e),
                        'content_file': None,
                        'images': []
                    }

        return result

    def _scrape_url(
        self,
        driver: webdriver.Chrome,
        url: str,
        output_dir: Path
    ) -> Dict[str, Any]:
        """Scrape single URL."""

        safe_name = self._slugify_url(url)
        url_dir = output_dir / safe_name
        url_dir.mkdir(parents=True, exist_ok=True)

        try:
            # Load page
            driver.get(url)
            time.sleep(2)  # Wait for JS to render

            html = driver.page_source
            soup = BeautifulSoup(html, 'html.parser')

            # Extract title
            title_tag = soup.find('title')
            title = title_tag.get_text(strip=True) if title_tag else url

            # Extract meta description
            meta_desc = None
            meta = soup.find('meta', attrs={'name': 'description'})
            if meta and meta.get('content'):
                meta_desc = meta.get('content').strip()
            else:
                og = soup.find('meta', attrs={'property': 'og:description'})
                if og and og.get('content'):
                    meta_desc = og.get('content').strip()

            # Extract main content
            content = self._extract_main_content(soup)

            # Extract images with filtering
            images = self._extract_images(soup, url, url_dir, max_images=20)

            # Save to markdown
            md_file = url_dir / "content.md"
            markdown = self._create_markdown(title, url, meta_desc, content, images)

            with open(md_file, 'w', encoding='utf-8') as f:
                f.write(markdown)

            # Save metadata
            meta_file = url_dir / "meta.json"
            with open(meta_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'url': url,
                    'title': title,
                    'meta_description': meta_desc,
                    'final_url': driver.current_url,
                    'image_count': len(images)
                }, f, indent=2, ensure_ascii=False)

            return {
                'url': url,
                'status': 'ok',
                'content_file': str(md_file),
                'images': images,
                'error': None
            }

        except TimeoutException:
            return {
                'url': url,
                'status': 'error',
                'error': 'Page load timeout',
                'content_file': None,
                'images': []
            }

        except Exception as e:
            return {
                'url': url,
                'status': 'error',
                'error': str(e),
                'content_file': None,
                'images': []
            }

    def _extract_main_content(self, soup: BeautifulSoup) -> str:
        """Extract main content from page."""

        # Remove unwanted elements
        for tag in soup(['script', 'style', 'nav', 'header', 'footer', 'aside', 'iframe']):
            tag.decompose()

        # Try to find main content area
        main_content = soup.find('main') or soup.find('article') or soup.find('div', class_=re.compile(r'content|article|main'))

        if main_content:
            text = main_content.get_text(separator='\n', strip=True)
        else:
            text = soup.get_text(separator='\n', strip=True)

        # Clean up extra whitespace
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        return '\n\n'.join(lines)

    def _extract_images(
        self,
        soup: BeautifulSoup,
        base_url: str,
        output_dir: Path,
        max_images: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Extract images with filtering and metadata.

        Rules:
        - Max 20 images per page
        - Logos: any size
        - Other images: hi-res only (min 400px width AND height)

        Returns:
            List of dicts with: {url, alt, width, height, source_url}
        """

        images = []
        image_dir = output_dir / "images"
        image_dir.mkdir(exist_ok=True)

        for img in soup.find_all('img'):
            if len(images) >= max_images:
                break

            src = img.get('src') or img.get('data-src') or img.get('data-lazy-src')
            if not src:
                continue

            # Make absolute URL
            src = urljoin(base_url, src)

            # Get alt text
            alt_text = img.get('alt', '').strip() or 'Image'

            # Check if logo (filename contains 'logo' or in class/id)
            is_logo = (
                'logo' in src.lower() or
                'logo' in str(img.get('class', '')).lower() or
                'logo' in str(img.get('id', '')).lower() or
                'logo' in alt_text.lower()
            )

            # Get dimensions
            width = img.get('width')
            height = img.get('height')

            # Filter: logos (any size) or hi-res (400x400 minimum)
            if is_logo:
                # Logo: store with actual dimensions or 'Logo' placeholder
                w_val = int(width) if width else 0
                h_val = int(height) if height else 0
                images.append({
                    'url': src,
                    'alt': alt_text,
                    'width': w_val,
                    'height': h_val,
                    'source_url': base_url
                })
            elif width and height:
                try:
                    w = int(width)
                    h = int(height)
                    if w >= 400 and h >= 400:
                        images.append({
                            'url': src,
                            'alt': alt_text,
                            'width': w,
                            'height': h,
                            'source_url': base_url
                        })
                except:
                    # Can't determine size, include with unknown dimensions
                    images.append({
                        'url': src,
                        'alt': alt_text,
                        'width': 0,
                        'height': 0,
                        'source_url': base_url
                    })
            else:
                # No size info, include if not tiny icon
                if not any(x in src.lower() for x in ['icon', 'favicon', 'sprite', 'pixel']):
                    images.append({
                        'url': src,
                        'alt': alt_text,
                        'width': 0,
                        'height': 0,
                        'source_url': base_url
                    })

        return images

    def _create_markdown(
        self,
        title: str,
        url: str,
        meta_desc: Optional[str],
        content: str,
        images: List[Dict[str, Any]]
    ) -> str:
        """Create markdown content."""

        md = f"# {title}\n\n"
        md += f"**Source:** {url}\n\n"

        if meta_desc:
            md += f"> {meta_desc}\n\n"

        md += "---\n\n"
        md += content
        md += "\n\n---\n\n"

        if images:
            md += "## Images\n\n"
            for i, img in enumerate(images, 1):
                # Format with metadata
                dimensions = f"{img['width']}x{img['height']}px" if img['width'] > 0 else "Unknown size"
                md += f"{i}. **{img['alt']}**\n"
                md += f"   - URL: {img['url']}\n"
                md += f"   - Dimensions: {dimensions}\n"
                md += f"   - Source: {img['source_url']}\n\n"

        return md

    def _build_driver(self) -> webdriver.Chrome:
        """Build Selenium Chrome driver."""

        chrome_options = Options()

        if self.headless:
            chrome_options.add_argument("--headless=new")

        chrome_options.add_argument("--window-size=1366,768")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--disable-extensions")
        chrome_options.add_argument("--lang=en-US")
        chrome_options.add_argument("--user-agent=ResearchBot/1.0 (YouTube Pipeline App)")

        # Fix for Windows: ChromeDriverManager sometimes returns wrong file path
        driver_path = ChromeDriverManager().install()

        # If path doesn't end with .exe, find the actual chromedriver.exe
        if not driver_path.endswith('.exe'):
            driver_dir = os.path.dirname(driver_path)
            # Look for chromedriver.exe in the directory
            for file in os.listdir(driver_dir):
                if file == 'chromedriver.exe':
                    driver_path = os.path.join(driver_dir, file)
                    break

        service = Service(driver_path)
        driver = webdriver.Chrome(service=service, options=chrome_options)
        driver.set_page_load_timeout(self.page_load_timeout)

        return driver

    def _slugify_url(self, url: str) -> str:
        """Create safe filename from URL."""

        parsed = urlparse(url)
        netloc = re.sub(r'[:@]', '_', parsed.netloc)
        path = re.sub(r'[^0-9A-Za-z\-_\.]', '_', parsed.path.strip('/')) or 'root'
        name = f"{netloc}__{path}"
        return name[:150]  # Limit length

    def _log_progress(self, callback: Optional[Callable], progress: int, message: str):
        """Log progress if callback provided."""
        if callback:
            callback(progress, message)


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("Research Scraper - Test")
    print("=" * 60)

    scraper = ResearchScraper(num_browsers=2)

    test_urls = [
        "https://www.example.com",
        "https://www.anthropic.com"
    ]

    output_dir = Path("workspaces/default/test_scrape")

    print(f"\nScraping {len(test_urls)} URLs...")

    result = scraper.scrape_urls(test_urls, output_dir)

    print("\n" + "=" * 60)
    print("RESULTS:")
    print("=" * 60)
    print(json.dumps(result, indent=2))
