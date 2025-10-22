"""
OpenRouter API Client for YouTube Video Pipeline Engine
Handles API requests with rate limiting, retries, and error handling
"""

import time
import requests
from typing import Optional, Dict, Any
from functools import wraps

from scripts.config import get_openrouter_config, get_rate_limiting_config
from scripts.utils import load_prompt_template


class RateLimitError(Exception):
    """Raised when API rate limit is exceeded"""
    pass


class APIError(Exception):
    """Raised when API returns an error"""
    pass


def rate_limit(calls_per_minute: int = 10):
    """
    Decorator to enforce rate limiting on API calls.

    Args:
        calls_per_minute: Maximum number of calls allowed per minute

    Usage:
        @rate_limit(calls_per_minute=10)
        def my_api_call():
            ...
    """
    min_interval = 60.0 / calls_per_minute
    last_called = [0.0]

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            elapsed = time.time() - last_called[0]
            left_to_wait = min_interval - elapsed

            if left_to_wait > 0:
                print(f"[RATE LIMIT] Waiting {left_to_wait:.1f}s before next call...")
                time.sleep(left_to_wait)

            ret = func(*args, **kwargs)
            last_called[0] = time.time()
            return ret
        return wrapper
    return decorator


class OpenRouterClient:
    """
    Client for interacting with OpenRouter API.
    Handles authentication, rate limiting, retries, and error handling.
    """

    def __init__(self, require_api_key=True):
        """
        Initialize OpenRouter API client with config

        Args:
            require_api_key: If True, raises error if API key not configured.
                           If False, allows initialization without API key (for Settings page access)
        """
        self.config = get_openrouter_config()
        self.rate_config = get_rate_limiting_config()

        self.base_url = self.config['base_url']
        self.api_key = self.config['api_key']
        self.model = self.config['model']
        self.max_tokens = self.config['max_tokens']
        self.temperature = self.config['temperature']

        # Validate API key if required
        if require_api_key and not self.api_key:
            raise ValueError(
                "OpenRouter API key not configured. "
                "Please configure your API key in Settings (http://localhost:5000/settings)"
            )

        # Usage tracking
        self.total_tokens_used = 0
        self.total_requests = 0

        if self.api_key:
            print(f"[OK] OpenRouter client initialized")
            print(f"     Model: {self.model}")
            print(f"     Rate limit: {self.rate_config['requests_per_minute']} req/min")
        else:
            print(f"[WARNING] OpenRouter client initialized without API key")
            print(f"          Configure API key at http://localhost:5000/settings")

    @rate_limit(calls_per_minute=10)  # Default rate limit
    def _make_request(self, messages: list, max_tokens: Optional[int] = None, temperature: Optional[float] = None) -> Dict[str, Any]:
        """
        Make a request to OpenRouter API with rate limiting.

        Args:
            messages: List of message dicts (role, content)
            max_tokens: Override default max_tokens
            temperature: Override default temperature

        Returns:
            API response dict

        Raises:
            APIError: If API returns an error
            RateLimitError: If rate limit is exceeded
        """
        url = f"{self.base_url}/chat/completions"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens or self.max_tokens,
            "temperature": temperature or self.temperature
        }

        try:
            response = requests.post(url, headers=headers, json=payload, timeout=120)

            # Check for rate limiting
            if response.status_code == 429:
                raise RateLimitError("Rate limit exceeded. Please wait before making more requests.")

            # Check for other errors
            response.raise_for_status()

            data = response.json()

            # Track token usage
            if 'usage' in data:
                tokens = data['usage'].get('total_tokens', 0)
                self.total_tokens_used += tokens
                self.total_requests += 1

            return data

        except requests.exceptions.Timeout:
            raise APIError("Request timed out after 120 seconds")
        except requests.exceptions.RequestException as e:
            raise APIError(f"Request failed: {str(e)}")

    def generate(
        self,
        prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        retry_attempts: Optional[int] = None
    ) -> str:
        """
        Generate text completion using OpenRouter API with retry logic.

        Args:
            prompt: The prompt text
            max_tokens: Override default max_tokens
            temperature: Override default temperature
            retry_attempts: Number of retry attempts (default from config)

        Returns:
            Generated text completion

        Raises:
            APIError: If all retry attempts fail
        """
        if retry_attempts is None:
            retry_attempts = self.rate_config['retry_attempts']

        retry_delay = self.rate_config['retry_delay_seconds']

        messages = [{"role": "user", "content": prompt}]

        for attempt in range(retry_attempts):
            try:
                print(f"[API] Sending request (attempt {attempt + 1}/{retry_attempts})...")

                response = self._make_request(messages, max_tokens, temperature)

                # Extract completion text
                if 'choices' in response and len(response['choices']) > 0:
                    completion = response['choices'][0]['message']['content']
                    print(f"[OK] Response received ({len(completion)} characters)")
                    return completion
                else:
                    raise APIError("No completion in API response")

            except RateLimitError as e:
                if attempt < retry_attempts - 1:
                    wait_time = retry_delay * (2 ** attempt)  # Exponential backoff
                    print(f"[ERROR] {e}. Waiting {wait_time}s before retry...")
                    time.sleep(wait_time)
                else:
                    raise

            except APIError as e:
                if attempt < retry_attempts - 1:
                    wait_time = retry_delay * (2 ** attempt)  # Exponential backoff
                    print(f"[ERROR] {e}. Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    raise

        raise APIError(f"Failed after {retry_attempts} attempts")

    def generate_with_prompt_template(
        self,
        prompt_name: str,
        variables: Dict[str, str],
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None
    ) -> str:
        """
        Generate completion using a prompt template from prompts/ folder.

        Args:
            prompt_name: Name of prompt template (e.g., "research_prompt")
            variables: Dictionary of variables to replace in template
            max_tokens: Override default max_tokens
            temperature: Override default temperature

        Returns:
            Generated text completion

        Example:
            >>> client = OpenRouterClient()
            >>> result = client.generate_with_prompt_template(
            ...     "research_prompt",
            ...     {"TOPIC": "Sora AI", "KEYWORDS": "ai video, text to video"}
            ... )
        """
        print(f"[OK] Loading prompt template: {prompt_name}")

        # Load and process prompt template
        prompt = load_prompt_template(prompt_name, variables)

        print(f"[OK] Prompt loaded ({len(prompt)} characters)")
        print(f"[OK] Variables: {', '.join(variables.keys())}")

        # Generate completion
        return self.generate(prompt, max_tokens, temperature)

    def get_usage_stats(self) -> Dict[str, Any]:
        """
        Get API usage statistics.

        Returns:
            Dict with total_requests, total_tokens_used
        """
        return {
            'total_requests': self.total_requests,
            'total_tokens_used': self.total_tokens_used,
            'average_tokens_per_request': self.total_tokens_used / max(self.total_requests, 1)
        }

    def print_usage_stats(self):
        """Print usage statistics to console"""
        stats = self.get_usage_stats()
        print("\n" + "="*60)
        print("OpenRouter API Usage Statistics")
        print("="*60)
        print(f"Total Requests: {stats['total_requests']}")
        print(f"Total Tokens Used: {stats['total_tokens_used']}")
        print(f"Average Tokens/Request: {stats['average_tokens_per_request']:.1f}")
        print("="*60 + "\n")


# Test the API client
if __name__ == '__main__':
    print("Testing OpenRouter API Client...\n")

    try:
        # Initialize client
        client = OpenRouterClient()

        # Test simple generation
        print("\nTest 1: Simple generation")
        response = client.generate(
            "Write a one-sentence summary of what AI tools are.",
            max_tokens=100
        )
        print(f"Response: {response}\n")

        # Print usage stats
        client.print_usage_stats()

        print("[OK] API client test successful!")

    except Exception as e:
        print(f"[ERROR] API client test failed: {e}")
