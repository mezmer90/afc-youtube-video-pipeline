"""
Claude API Client via OpenRouter

Provides Claude Sonnet 4.5 integration for keyword clustering and research synthesis.
- Model: anthropic/claude-sonnet-4.5
- Supports structured JSON output
- Token usage tracking and cost estimation
"""

import json
import requests
from pathlib import Path
from typing import Dict, Any, Optional


class ClaudeClient:
    """
    Client for Claude API via OpenRouter.

    Features:
    - Structured JSON responses
    - Token usage tracking
    - Cost estimation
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
        self.model = "anthropic/claude-sonnet-4.5"

    def generate(
        self,
        prompt: str,
        max_tokens: int = 4000,
        temperature: float = 0.7,
        response_format: str = "json"
    ) -> Dict[str, Any]:
        """
        Generate response from Claude.

        Args:
            prompt: The full prompt to send to Claude
            max_tokens: Maximum response length
            temperature: Randomness (0.0-1.0)
            response_format: "json" or "text"

        Returns:
            {
                'success': bool,
                'content': str,              # Full response text
                'parsed_json': dict,         # Parsed JSON (if response_format="json")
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
                'parsed_json': None
            }

        try:
            # Prepare request
            messages = [{"role": "user", "content": prompt}]

            # Add JSON format instruction if needed
            if response_format == "json":
                messages[0]["content"] += "\n\nIMPORTANT: Return ONLY valid JSON. No markdown code blocks, no explanatory text outside the JSON."

            response = requests.post(
                self.api_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/youtube-pipeline-app",
                    "X-Title": "YouTube Pipeline Clustering"
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": temperature
                },
                timeout=120
            )

            response.raise_for_status()
            result = response.json()

            # Extract content
            content = result['choices'][0]['message']['content']

            # Parse JSON if requested
            parsed_json = None
            if response_format == "json":
                try:
                    # Clean markdown code blocks if present
                    cleaned_content = content.strip()
                    if cleaned_content.startswith('```json'):
                        cleaned_content = cleaned_content.split('```json')[1]
                    if cleaned_content.startswith('```'):
                        cleaned_content = cleaned_content.split('```')[1]
                    if cleaned_content.endswith('```'):
                        cleaned_content = cleaned_content.rsplit('```', 1)[0]

                    cleaned_content = cleaned_content.strip()
                    parsed_json = json.loads(cleaned_content)
                except json.JSONDecodeError as e:
                    return {
                        'success': False,
                        'error': f'Failed to parse JSON response: {str(e)}',
                        'content': content,
                        'parsed_json': None
                    }

            # Calculate cost
            usage = result.get('usage', {})
            input_tokens = usage.get('prompt_tokens', 0)
            output_tokens = usage.get('completion_tokens', 0)

            # Claude Sonnet 4.5 pricing via OpenRouter: Input $3/1M, Output $15/1M
            input_cost = (input_tokens / 1_000_000) * 3
            output_cost = (output_tokens / 1_000_000) * 15
            total_cost = input_cost + output_cost

            return {
                'success': True,
                'content': content,
                'parsed_json': parsed_json,
                'usage': {
                    'input_tokens': input_tokens,
                    'output_tokens': output_tokens,
                    'total_cost': round(total_cost, 4)
                }
            }

        except requests.exceptions.Timeout:
            return {
                'success': False,
                'error': 'Request timed out after 120 seconds',
                'content': '',
                'parsed_json': None
            }

        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': f'API request failed: {str(e)}',
                'content': '',
                'parsed_json': None
            }

        except Exception as e:
            return {
                'success': False,
                'error': f'Unexpected error: {str(e)}',
                'content': '',
                'parsed_json': None
            }

    def generate_with_retry(
        self,
        prompt: str,
        max_retries: int = 3,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate with automatic retry on failure.

        Args:
            prompt: The prompt to send
            max_retries: Maximum retry attempts
            **kwargs: Additional arguments for generate()

        Returns:
            Same as generate()
        """

        for attempt in range(max_retries):
            result = self.generate(prompt, **kwargs)

            if result['success']:
                return result

            # If not last attempt, continue
            if attempt < max_retries - 1:
                print(f"Retry {attempt + 1}/{max_retries}...")
                continue
            else:
                # Last attempt failed
                return result

        return result


# Testing
if __name__ == "__main__":
    print("=" * 60)
    print("Claude Client - Test")
    print("=" * 60)

    client = ClaudeClient()

    # Test JSON response
    test_prompt = """Create a JSON array with 2 keyword clusters for "ai video tools".

Return format:
[
  {
    "cluster_name": "...",
    "keywords": ["...", "..."],
    "priority": "HIGH|MEDIUM|LOW"
  }
]"""

    print("\nPrompt:")
    print(test_prompt)
    print("\n" + "=" * 60)
    print("Generating...")
    print("=" * 60)

    result = client.generate(test_prompt, response_format="json")

    if result['success']:
        print("\n✅ SUCCESS")
        print(f"\nParsed JSON:")
        print(json.dumps(result['parsed_json'], indent=2))

        if result.get('usage'):
            usage = result['usage']
            print(f"\n💰 Usage:")
            print(f"  Input: {usage['input_tokens']} tokens")
            print(f"  Output: {usage['output_tokens']} tokens")
            print(f"  Cost: ${usage['total_cost']}")
    else:
        print(f"\n❌ FAILED: {result['error']}")
