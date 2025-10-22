"""
YouTube Data API v3 Client

Handles all YouTube API interactions including:
- Video search
- Video details retrieval
- Channel information
- Quota tracking
- Rate limiting

Usage:
    from scripts.youtube_client import YouTubeClient

    client = YouTubeClient()
    videos = client.search_videos(query="AI tools", max_results=50)
"""

import os
import time
import json
from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta
import googleapiclient.discovery
import googleapiclient.errors
from pathlib import Path


class YouTubeAPIError(Exception):
    """Base exception for YouTube API errors"""
    pass


class QuotaExceededError(YouTubeAPIError):
    """Raised when API quota is exceeded"""
    pass


class YouTubeClient:
    """
    YouTube Data API v3 client with rate limiting and quota tracking.

    Configuration is loaded from: workspaces/{workspace_id}/config/youtube-config.json
    """

    def __init__(self, workspace_id: str = "default", require_api_key: bool = True):
        """
        Initialize YouTube API client.

        Args:
            workspace_id: Workspace ID for config loading
            require_api_key: If True, raises error if API key not found
        """
        self.workspace_id = workspace_id
        self.config = self._load_config()

        # Load all available API keys from backup
        self.api_keys = self._load_api_keys()
        self.current_key_index = 0

        # Get API key (use first available)
        self.api_key = self.api_keys[0] if self.api_keys else (self.config.get('api_key') or os.getenv('YOUTUBE_API_KEY'))

        if require_api_key and not self.api_key:
            raise ValueError(
                "YouTube API key not configured. "
                "Please configure your API key in Settings or set YOUTUBE_API_KEY environment variable."
            )

        # Initialize API client if key available
        self.youtube = None
        if self.api_key:
            try:
                self.youtube = googleapiclient.discovery.build(
                    "youtube", "v3", developerKey=self.api_key
                )
                print(f"[YouTube API] Using API Key #{self.current_key_index + 1} ({self.api_key[:20]}...)")
            except Exception as e:
                raise YouTubeAPIError(f"Failed to initialize YouTube API client: {e}")

        # Rate limiting config
        self.rate_limit_rpm = self.config.get('rate_limit_rpm', 100)
        self.min_request_interval = 60.0 / self.rate_limit_rpm
        self.last_request_time = 0

        # Quota tracking
        self.quota_limit = self.config.get('quota_limit', 10000)
        self.quota_used = 0
        self.quota_reset_time = self._get_quota_reset_time()

    def _load_config(self) -> Dict[str, Any]:
        """Load YouTube API configuration from workspace config."""
        config_path = Path(f"workspaces/{self.workspace_id}/config/youtube-config.json")

        if config_path.exists():
            try:
                with open(config_path, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"[WARNING] Failed to load YouTube config: {e}")

        # Return defaults
        return {
            'api_key': '',
            'quota_limit': 10000,
            'rate_limit_rpm': 100
        }

    def _load_api_keys(self) -> List[str]:
        """Load all available API keys from backup file."""
        backup_path = Path(f"workspaces/{self.workspace_id}/config/youtube-api-keys-backup.md")
        api_keys = []

        if backup_path.exists():
            try:
                with open(backup_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                    # Extract API keys from markdown
                    # Looking for lines like: **Key**: `AIzaSy...`
                    import re
                    pattern = r'\*\*Key\*\*:\s*`([^`]+)`'
                    matches = re.findall(pattern, content)
                    api_keys = matches

                    if api_keys:
                        print(f"[YouTube API] Loaded {len(api_keys)} API keys from backup")

            except Exception as e:
                print(f"[WARNING] Failed to load API keys backup: {e}")

        # If no keys found in backup, use config
        if not api_keys:
            config_key = self.config.get('api_key')
            if config_key:
                api_keys = [config_key]

        return api_keys

    def switch_api_key(self) -> bool:
        """
        Switch to next available API key when quota exhausted.

        Returns:
            True if switched successfully, False if no more keys available
        """
        if self.current_key_index >= len(self.api_keys) - 1:
            print(f"[YouTube API] No more API keys available. All {len(self.api_keys)} keys exhausted.")
            return False

        # Switch to next key
        self.current_key_index += 1
        self.api_key = self.api_keys[self.current_key_index]

        try:
            # Rebuild API client with new key
            self.youtube = googleapiclient.discovery.build(
                "youtube", "v3", developerKey=self.api_key
            )

            # Reset quota tracking for new key
            self.quota_used = 0

            print(f"[YouTube API] Switched to API Key #{self.current_key_index + 1} ({self.api_key[:20]}...)")
            print(f"[YouTube API] Fresh quota: 0/{self.quota_limit} units")

            return True

        except Exception as e:
            print(f"[ERROR] Failed to switch API key: {e}")
            return False

    def _get_quota_reset_time(self) -> datetime:
        """Get the next quota reset time (midnight Pacific Time)."""
        now = datetime.now()
        reset = now.replace(hour=0, minute=0, second=0, microsecond=0)

        # Pacific Time is UTC-8 (or UTC-7 during DST)
        # Simplified: assume UTC-8
        reset = reset + timedelta(days=1, hours=8)

        if now > reset:
            reset = reset + timedelta(days=1)

        return reset

    def _check_quota_reset(self):
        """Check if quota should be reset."""
        if datetime.now() > self.quota_reset_time:
            self.quota_used = 0
            self.quota_reset_time = self._get_quota_reset_time()

    def _wait_for_rate_limit(self):
        """Enforce rate limiting between requests."""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_request_interval:
            wait_time = self.min_request_interval - elapsed
            time.sleep(wait_time)
        self.last_request_time = time.time()

    def _track_quota(self, cost: int):
        """
        Track quota usage with automatic API key switching.

        Args:
            cost: Quota cost of the operation

        Raises:
            QuotaExceededError: If quota limit exceeded on all keys
        """
        self._check_quota_reset()

        # Check if this operation would exceed quota
        if self.quota_used + cost > self.quota_limit:
            print(f"[YouTube API] Quota exhausted: {self.quota_used + cost}/{self.quota_limit}")

            # Try to switch to next API key
            if self.switch_api_key():
                print(f"[YouTube API] Successfully switched to backup key. Continuing...")
                # Don't raise error, continue with new key
            else:
                raise QuotaExceededError(
                    f"All API keys exhausted. Used {self.quota_used} + Cost {cost} > Limit {self.quota_limit}."
                )

        self.quota_used += cost

    def get_quota_status(self) -> Dict[str, Any]:
        """
        Get current quota status with API key info.

        Returns:
            Dict with quota information
        """
        self._check_quota_reset()

        return {
            'used': self.quota_used,
            'limit': self.quota_limit,
            'remaining': self.quota_limit - self.quota_used,
            'percent_used': (self.quota_used / self.quota_limit) * 100,
            'reset_time': self.quota_reset_time.isoformat(),
            'active_key_index': self.current_key_index + 1,
            'total_keys': len(self.api_keys),
            'active_key_preview': self.api_key[:20] + '...' if self.api_key else 'None'
        }

    def search_videos(
        self,
        query: str,
        max_results: int = 50,
        published_after: Optional[str] = None,
        order: str = "relevance",
        region_code: str = "US",
        min_views: Optional[int] = None,
        relevance_language: str = "en"
    ) -> List[Dict[str, Any]]:
        """
        Search for videos on YouTube with pagination support.

        Args:
            query: Search query
            max_results: Maximum number of results (can exceed 50 with pagination)
            published_after: ISO 8601 timestamp (e.g., "2024-01-01T00:00:00Z")
            order: Sort order (date, rating, relevance, title, videoCount, viewCount)
            region_code: ISO 3166-1 alpha-2 country code
            min_views: Minimum view count filter (applied post-fetch)
            relevance_language: ISO 639-1 language code (e.g., "en" for English)

        Returns:
            List of video dictionaries with metadata

        Raises:
            YouTubeAPIError: If API request fails
            QuotaExceededError: If quota limit exceeded
        """
        if not self.youtube:
            raise YouTubeAPIError("YouTube API client not initialized. Check API key.")

        all_videos = []
        page_token = None
        videos_fetched = 0

        # Calculate number of pages needed (50 results per page max)
        pages_needed = (max_results + 49) // 50  # Ceiling division

        print(f"[YouTube API] Fetching {max_results} videos ({pages_needed} API calls @ 100 units each = {pages_needed * 100} units)")

        try:
            for page in range(pages_needed):
                # Quota cost: 100 units per search.list call
                self._track_quota(100)
                self._wait_for_rate_limit()

                # Determine how many results to fetch this page
                remaining = max_results - videos_fetched
                page_size = min(remaining, 50)

                # Build search request
                request = self.youtube.search().list(
                    part="id,snippet",
                    q=query,
                    type="video",
                    maxResults=page_size,
                    order=order,
                    regionCode=region_code,
                    relevanceLanguage=relevance_language,
                    publishedAfter=published_after,
                    pageToken=page_token
                )

                response = request.execute()

                # Extract video IDs from this page
                video_ids = [item['id']['videoId'] for item in response.get('items', [])]

                if not video_ids:
                    print(f"[YouTube API] Page {page + 1}: No more results")
                    break

                # Get detailed video information (1 unit per call)
                videos = self.get_video_details(video_ids)

                # Filter by min views if specified
                if min_views:
                    videos = [v for v in videos if int(v.get('view_count', 0)) >= min_views]

                all_videos.extend(videos)
                videos_fetched += len(video_ids)

                print(f"[YouTube API] Page {page + 1}/{pages_needed}: Fetched {len(videos)} videos (Total: {len(all_videos)})")

                # Get next page token
                page_token = response.get('nextPageToken')

                # Stop if no more pages or we have enough
                if not page_token or videos_fetched >= max_results:
                    break

            print(f"[YouTube API] Complete: {len(all_videos)} videos fetched")
            return all_videos

        except googleapiclient.errors.HttpError as e:
            if e.resp.status == 403:
                raise QuotaExceededError("API quota exceeded")
            raise YouTubeAPIError(f"YouTube API error: {e}")
        except Exception as e:
            raise YouTubeAPIError(f"Unexpected error: {e}")

    def get_video_details(self, video_ids: List[str]) -> List[Dict[str, Any]]:
        """
        Get detailed information for specific videos.

        Args:
            video_ids: List of video IDs (max 50 per request)

        Returns:
            List of video dictionaries with full metadata

        Raises:
            YouTubeAPIError: If API request fails
        """
        if not self.youtube:
            raise YouTubeAPIError("YouTube API client not initialized. Check API key.")

        if not video_ids:
            return []

        # Quota cost: 1 unit per videos.list call
        self._track_quota(1)
        self._wait_for_rate_limit()

        try:
            # YouTube API allows max 50 IDs per request
            video_ids = video_ids[:50]

            request = self.youtube.videos().list(
                part="id,snippet,statistics,contentDetails",
                id=",".join(video_ids)
            )

            response = request.execute()

            videos = []
            for item in response.get('items', []):
                video = self._parse_video_item(item)
                videos.append(video)

            return videos

        except googleapiclient.errors.HttpError as e:
            if e.resp.status == 403:
                raise QuotaExceededError("API quota exceeded")
            raise YouTubeAPIError(f"YouTube API error: {e}")
        except Exception as e:
            raise YouTubeAPIError(f"Unexpected error: {e}")

    def _parse_video_item(self, item: Dict) -> Dict[str, Any]:
        """
        Parse video item from API response into standardized format.

        Args:
            item: Video item from API response

        Returns:
            Standardized video dictionary
        """
        snippet = item.get('snippet', {})
        statistics = item.get('statistics', {})
        content_details = item.get('contentDetails', {})

        return {
            'video_id': item['id'],
            'title': snippet.get('title', ''),
            'description': snippet.get('description', ''),
            'channel_id': snippet.get('channelId', ''),
            'channel_title': snippet.get('channelTitle', ''),
            'published_at': snippet.get('publishedAt', ''),
            'thumbnails': snippet.get('thumbnails', {}),
            'tags': snippet.get('tags', []),
            'category_id': snippet.get('categoryId', ''),
            'view_count': statistics.get('viewCount', '0'),
            'like_count': statistics.get('likeCount', '0'),
            'comment_count': statistics.get('commentCount', '0'),
            'duration': content_details.get('duration', ''),
            'definition': content_details.get('definition', ''),
            'caption': content_details.get('caption', 'false')
        }

    def get_channel_info(self, channel_id: str) -> Dict[str, Any]:
        """
        Get detailed information about a channel.

        Args:
            channel_id: YouTube channel ID

        Returns:
            Channel information dictionary

        Raises:
            YouTubeAPIError: If API request fails
        """
        if not self.youtube:
            raise YouTubeAPIError("YouTube API client not initialized. Check API key.")

        # Quota cost: 1 unit
        self._track_quota(1)
        self._wait_for_rate_limit()

        try:
            request = self.youtube.channels().list(
                part="snippet,statistics,contentDetails",
                id=channel_id
            )

            response = request.execute()
            items = response.get('items', [])

            if not items:
                return {}

            item = items[0]
            snippet = item.get('snippet', {})
            statistics = item.get('statistics', {})

            return {
                'channel_id': item['id'],
                'title': snippet.get('title', ''),
                'description': snippet.get('description', ''),
                'custom_url': snippet.get('customUrl', ''),
                'published_at': snippet.get('publishedAt', ''),
                'thumbnails': snippet.get('thumbnails', {}),
                'subscriber_count': statistics.get('subscriberCount', '0'),
                'video_count': statistics.get('videoCount', '0'),
                'view_count': statistics.get('viewCount', '0')
            }

        except googleapiclient.errors.HttpError as e:
            if e.resp.status == 403:
                raise QuotaExceededError("API quota exceeded")
            raise YouTubeAPIError(f"YouTube API error: {e}")
        except Exception as e:
            raise YouTubeAPIError(f"Unexpected error: {e}")

    def get_most_popular(
        self,
        region_code: str = "US",
        video_category_id: Optional[str] = None,
        max_results: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get YouTube's official most popular videos (trending).

        Args:
            region_code: ISO 3166-1 alpha-2 country code (US, CA, AU, etc.)
            video_category_id: Optional category ID to filter by
            max_results: Maximum number of results (1-50)

        Returns:
            List of video dictionaries with full metadata

        Raises:
            YouTubeAPIError: If API request fails
            QuotaExceededError: If quota limit exceeded
        """
        if not self.youtube:
            raise YouTubeAPIError("YouTube API client not initialized. Check API key.")

        # Quota cost: 1 unit for videos.list
        self._track_quota(1)
        self._wait_for_rate_limit()

        try:
            request_params = {
                'part': 'id,snippet,statistics,contentDetails',
                'chart': 'mostPopular',
                'regionCode': region_code,
                'maxResults': min(max_results, 50)
            }

            if video_category_id:
                request_params['videoCategoryId'] = video_category_id

            request = self.youtube.videos().list(**request_params)
            response = request.execute()

            videos = []
            for item in response.get('items', []):
                video = self._parse_video_item(item)
                videos.append(video)

            return videos

        except googleapiclient.errors.HttpError as e:
            if e.resp.status == 403:
                raise QuotaExceededError("API quota exceeded")
            raise YouTubeAPIError(f"YouTube API error: {e}")
        except Exception as e:
            raise YouTubeAPIError(f"Unexpected error: {e}")

    def test_connection(self) -> Dict[str, Any]:
        """
        Test YouTube API connection and return quota status.

        Returns:
            Dict with success status and quota information
        """
        try:
            # Make a minimal API call to test connection
            request = self.youtube.videos().list(
                part="id",
                chart="mostPopular",
                maxResults=1
            )

            response = request.execute()

            return {
                'success': True,
                'message': 'YouTube API connection successful!',
                'quota': self.get_quota_status()
            }

        except googleapiclient.errors.HttpError as e:
            if e.resp.status == 403:
                return {
                    'success': False,
                    'error': 'API quota exceeded or invalid API key'
                }
            return {
                'success': False,
                'error': f'YouTube API error: {e}'
            }
        except Exception as e:
            return {
                'success': False,
                'error': f'Connection failed: {e}'
            }


# Example usage
if __name__ == "__main__":
    # Test the client
    try:
        client = YouTubeClient(require_api_key=False)

        if client.youtube:
            # Test search
            print("Searching for 'AI tools' videos...")
            videos = client.search_videos(
                query="AI tools",
                max_results=5,
                min_views=10000
            )

            print(f"\nFound {len(videos)} videos:")
            for video in videos:
                print(f"  - {video['title']}")
                print(f"    Views: {video['view_count']}, Likes: {video['like_count']}")
                print(f"    Channel: {video['channel_title']}")
                print()

            # Show quota status
            quota = client.get_quota_status()
            print(f"Quota used: {quota['used']}/{quota['limit']} ({quota['percent_used']:.1f}%)")
        else:
            print("API key not configured. Set it in settings or YOUTUBE_API_KEY environment variable.")

    except Exception as e:
        print(f"Error: {e}")
