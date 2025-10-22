"""
Perplexity Sonar API Client

Provides web search capabilities via Perplexity's Sonar model through OpenRouter.
- Model: perplexity/sonar-reasoning-pro
- Returns results with citations (source URLs)
- Grounded in real-world data (prevents hallucination)
"""

import json
import requests
from pathlib import Path
from typing import Dict, Any, List, Optional


class PerplexityClient:
    """
    Client for Perplexity Sonar API via OpenRouter.

    Features:
    - Web search with citations
    - Real-world validation
    - Source URL extraction
    - Error handling with retries
    """

    def __init__(self, workspace_id: str = "default"):
        self.workspace_id = workspace_id
        # Use absolute path from project root
        project_root = Path(__file__).parent.parent
        self.workspace_path = project_root / "workspaces" / workspace_id

        # Load OpenRouter config
        config_file = self.workspace_path / "config" / "openrouter-config.json"

        if config_file.exists():
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                self.api_key = config.get('api_key', '')
        else:
            self.api_key = ''

        self.api_url = "https://openrouter.ai/api/v1/chat/completions"
        self.model = "perplexity/sonar-reasoning-pro"

    def search(
        self,
        query: str,
        max_tokens: int = 2000,
        temperature: float = 0.7
    ) -> Dict[str, Any]:
        """
        Perform web search using Perplexity Sonar.

        Args:
            query: Search query with specific instructions
            max_tokens: Maximum response length
            temperature: Randomness (0.0-1.0)

        Returns:
            {
                'success': bool,
                'content': str,              # Full response text
                'citations': List[str],      # Extracted URLs
                'usage': {
                    'input_tokens': int,
                    'output_tokens': int,
                    'total_cost': float      # In dollars
                },
                'error': str (if failed)
            }
        """

        if not self.api_key:
            return {
                'success': False,
                'error': 'OpenRouter API key not configured',
                'content': '',
                'citations': []
            }

        try:
            response = requests.post(
                self.api_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/youtube-pipeline-app",
                    "X-Title": "YouTube Pipeline Research"
                },
                json={
                    "model": self.model,
                    "messages": [
                        {
                            "role": "user",
                            "content": query
                        }
                    ],
                    "max_tokens": max_tokens,
                    "temperature": temperature
                },
                timeout=60
            )

            response.raise_for_status()
            result = response.json()

            # Extract content
            content = result['choices'][0]['message']['content']

            # Check if there's a citations field in the response
            message = result['choices'][0]['message']
            citations_from_api = message.get('citations', [])

            # Also try to extract from content
            citations = self._extract_urls(content)

            # If API provided citations, use those
            if citations_from_api:
                citations = citations_from_api

            # Check top-level citations field if message-level is empty
            elif 'citations' in result and result['citations']:
                citations = result['citations']
                print(f"[Perplexity] Using top-level citations: {len(citations)} URLs found")

            # Debug: Print if we have citation references but no URLs
            if '[1]' in content or '[2]' in content:
                if not citations:
                    print(f"\n[Perplexity] WARNING: Content has citation references but NO URLs extracted!")
                    print(f"[Perplexity] API citations field: {citations_from_api}")
                    print(f"[Perplexity] Full message keys: {list(message.keys())}")
                    print(f"[Perplexity] Full result keys: {list(result.keys())}")

                    # Check if there's a separate citations field at the top level
                    if 'citations' in result:
                        print(f"[Perplexity] Top-level citations: {result['citations']}")

                    # Print first 200 chars of content to see citation format
                    print(f"[Perplexity] Content preview: {content[:200]}...")

            # Calculate cost
            usage = result.get('usage', {})
            input_tokens = usage.get('prompt_tokens', 0)
            output_tokens = usage.get('completion_tokens', 0)

            # Pricing: Input $2/1M, Output $8/1M, Search $5/1K requests
            input_cost = (input_tokens / 1_000_000) * 2
            output_cost = (output_tokens / 1_000_000) * 8
            search_cost = 0.005  # $5 per 1000 requests = $0.005 per request
            total_cost = input_cost + output_cost + search_cost

            return {
                'success': True,
                'content': content,
                'citations': citations,
                'usage': {
                    'input_tokens': input_tokens,
                    'output_tokens': output_tokens,
                    'total_cost': round(total_cost, 4)
                }
            }

        except requests.exceptions.Timeout:
            return {
                'success': False,
                'error': 'Request timed out after 60 seconds',
                'content': '',
                'citations': []
            }

        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': f'API request failed: {str(e)}',
                'content': '',
                'citations': []
            }

        except Exception as e:
            return {
                'success': False,
                'error': f'Unexpected error: {str(e)}',
                'content': '',
                'citations': []
            }

    def search_with_retry(
        self,
        query: str,
        max_retries: int = 3,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Search with automatic retry on failure.

        Args:
            query: Search query
            max_retries: Maximum retry attempts
            **kwargs: Additional arguments for search()

        Returns:
            Same as search()
        """

        for attempt in range(max_retries):
            result = self.search(query, **kwargs)

            if result['success']:
                return result

            # If not last attempt, continue
            if attempt < max_retries - 1:
                print(f"Retry {attempt + 1}/{max_retries} for query: {query[:50]}...")
                continue
            else:
                # Last attempt failed
                return result

        return result

    def _extract_urls(self, text: str) -> List[str]:
        """
        Extract URLs from text (markdown links and plain URLs).

        Args:
            text: Text containing URLs

        Returns:
            List of unique URLs
        """
        import re

        urls = []

        # Extract markdown links: [text](url)
        markdown_pattern = r'\[([^\]]+)\]\(([^)]+)\)'
        markdown_urls = re.findall(markdown_pattern, text)
        urls.extend([url for _, url in markdown_urls])

        # Extract plain URLs
        url_pattern = r'https?://[^\s\)\]\>]+'
        plain_urls = re.findall(url_pattern, text)
        urls.extend(plain_urls)

        # Remove duplicates while preserving order
        seen = set()
        unique_urls = []
        for url in urls:
            if url not in seen:
                seen.add(url)
                unique_urls.append(url)

        return unique_urls

    def create_search_query(
        self,
        keyword: str,
        focus: str = "real examples with documented results"
    ) -> str:
        """
        Create optimized Perplexity search query.

        Args:
            keyword: Main topic/keyword
            focus: What to focus on (examples, case studies, tactics, etc.)

        Returns:
            Optimized query string
        """

        query = f"""Find {focus} for "{keyword}".

Include:
1. Specific company names or real-world examples
2. Measurable results (metrics, conversion rates, ROI, etc.)
3. What they did (tactics, strategies, tools used)
4. Source URLs for verification

Only include documented examples with proof. If specific data doesn't exist, say so and provide the closest relevant examples you can find."""

        return query


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("Perplexity Sonar Client - Test")
    print("=" * 60)

    client = PerplexityClient()

    # Test query
    query = client.create_search_query(
        keyword="AI video generation tools",
        focus="case studies and success stories"
    )

    print("\nQuery:")
    print(query)
    print("\n" + "=" * 60)
    print("Searching...")
    print("=" * 60)

    result = client.search(query)

    if result['success']:
        print("\n✅ SUCCESS")
        print(f"\nContent ({len(result['content'])} chars):")
        print(result['content'][:500] + "..." if len(result['content']) > 500 else result['content'])

        print(f"\n📚 Citations ({len(result['citations'])} URLs):")
        for i, url in enumerate(result['citations'][:5], 1):
            print(f"  {i}. {url}")

        if result.get('usage'):
            usage = result['usage']
            print(f"\n💰 Usage:")
            print(f"  Input: {usage['input_tokens']} tokens")
            print(f"  Output: {usage['output_tokens']} tokens")
            print(f"  Cost: ${usage['total_cost']}")
    else:
        print(f"\n❌ FAILED: {result['error']}")
