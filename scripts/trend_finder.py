"""
Trend Finder Engine

Discovers viral/trending videos using algorithmic scoring:
- View-to-subscriber ratio (overperformance)
- Engagement rate (likes + comments / views)
- Velocity (views per hour since publish)
- Multi-channel coverage (emerging trend signal)

Usage:
    from scripts.trend_finder import TrendFinder

    finder = TrendFinder()
    trends = finder.find_trends(
        keywords=["ai tools"],
        timeframe="24h",
        filter_mode="medium"
    )
"""

import json
import os
import sys
from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict

from scripts.youtube_client import YouTubeClient, YouTubeAPIError, QuotaExceededError
from scripts.video_analyzer import VideoAnalyzer


class TrendFinder:
    """
    Algorithmic trend discovery engine for YouTube videos.

    Finds "winning topics" by analyzing video performance metrics
    and identifying overperforming content.
    """

    def __init__(self, workspace_id: str = "default"):
        """
        Initialize Trend Finder.

        Args:
            workspace_id: Workspace ID for storage
        """
        self.workspace_id = workspace_id
        self._youtube_client = None  # Lazy initialization
        self.trends_dir = Path(f"workspaces/{workspace_id}/trends")
        self.trends_dir.mkdir(parents=True, exist_ok=True)

    @property
    def youtube_client(self):
        """Lazy-load YouTube client only when needed"""
        if self._youtube_client is None:
            self._youtube_client = YouTubeClient(workspace_id=self.workspace_id)
        return self._youtube_client

    def find_trends_hybrid(
        self,
        keywords: List[str],
        timeframe: str = "24h",
        regions: List[str] = ["US"],  # Simplified to just US
        max_keyword_search: int = 6,  # Reduced default
        analyze: bool = True,
        focus: str = "quick_wins",
        user_preferences: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        OPTIMIZED: Keyword-focused search with Claude AI filtering.

        **Quota-efficient approach:**
        - Only searches YOUR keywords (no random trending videos)
        - Each keyword = 100 units
        - Returns 50 videos per keyword
        - Claude AI filters to find the winners

        **Cost:** 6 keywords = 600 units (vs old approach: 1800+ units)

        Args:
            keywords: YOUR topics/keywords to search
            timeframe: "24h", "7d", or "30d"
            max_keyword_search: Max keywords (6 = 600 units, 10 = 1000 units)
            analyze: If True, run Claude AI filtering
            focus: "quick_wins" or "balanced"

        Returns:
            Dict with videos and AI analysis (emerging_topics, quick_wins, breakouts)
        """
        if not keywords or len(keywords) == 0:
            return {
                'success': False,
                'error': 'No keywords provided. Please enter at least one keyword to search.'
            }

        all_videos = []
        errors = []
        quota_used = 0

        published_after = self._get_published_after(timeframe)

        print(f"[Keyword Search] Searching {min(len(keywords), max_keyword_search)} keywords")
        print(f"[Keyword Search] Quota cost: {min(len(keywords), max_keyword_search) * 100} units")

        # Search each keyword (ONLY user's keywords - no wasteful trending calls)
        for i, keyword in enumerate(keywords[:max_keyword_search]):
            try:
                videos = self.youtube_client.search_videos(
                    query=keyword,
                    max_results=50,
                    published_after=published_after,
                    order="viewCount",
                    min_views=5000,  # Lower threshold to get more candidates for Claude
                    region_code="US"
                )

                # Add context
                for video in videos:
                    video['source'] = 'keyword_search'
                    video['search_keyword'] = keyword
                    video['source_region'] = 'US'
                    video['subscriber_count'] = '0'

                    # Calculate scores
                    scores = self._calculate_trend_scores(video)
                    video.update(scores)

                all_videos.extend(videos)
                quota_used += 100

                print(f"  [{i+1}/{min(len(keywords), max_keyword_search)}] {keyword}: {len(videos)} videos")

            except (YouTubeAPIError, QuotaExceededError) as e:
                errors.append(f"Keyword '{keyword}': {str(e)}")
                print(f"  [ERROR] {keyword}: {e}")

        # Deduplicate videos by video_id
        seen = set()
        unique_videos = []
        for video in all_videos:
            if video['video_id'] not in seen:
                seen.add(video['video_id'])
                unique_videos.append(video)

        print(f"\n[Keyword Search] Total: {len(unique_videos)} unique videos (deduplicated from {len(all_videos)})")
        print(f"[Keyword Search] Quota used: {quota_used} units")

        # Prepare result
        result = {
            'timestamp': datetime.now().isoformat(),
            'strategy': 'keyword_focused',
            'keywords': keywords[:max_keyword_search],
            'timeframe': timeframe,
            'total_videos': len(unique_videos),
            'videos': unique_videos,
            'errors': errors,
            'quota_used': quota_used,
            'quota_status': self.youtube_client.get_quota_status()
        }

        # Claude AI Analysis (CRITICAL - this is where the magic happens)
        if analyze and unique_videos:
            print(f"\n[Keyword Search] Running Claude AI filtering...")
            try:
                analyzer = VideoAnalyzer(workspace_id=self.workspace_id)
                analysis_result = analyzer.analyze_videos(
                    unique_videos,
                    focus=focus,
                    user_preferences=user_preferences
                )

                if analysis_result.get('success'):
                    result['ai_analysis'] = analysis_result.get('analysis', {})
                    result['analysis_method'] = analysis_result.get('method', 'claude')
                    print(f"[Keyword Search] Claude filtering complete!")

                    # Print summary
                    analysis = result['ai_analysis']
                    if 'emerging_topics' in analysis:
                        print(f"  - Emerging topics: {len(analysis['emerging_topics'])}")
                    if 'quick_wins' in analysis:
                        print(f"  - Quick wins: {len(analysis['quick_wins'])}")
                    if 'breakouts' in analysis:
                        print(f"  - Breakouts: {len(analysis['breakouts'])}")
                    if 'filtered_out' in analysis:
                        print(f"  - Filtered out: {len(analysis['filtered_out'])} videos")
                else:
                    print(f"[Keyword Search] Claude filtering failed")

            except Exception as e:
                print(f"[WARNING] AI filtering failed: {e}")
                errors.append(f"AI analysis: {str(e)}")

        return result

    def find_trends_simple(
        self,
        keyword: str = None,
        timeframe: str = "7d",
        max_videos: int = 300
    ) -> Dict[str, Any]:
        """
        DUAL-MODE WORKFLOW: Keyword search OR discovery mode + Claude AI filtering.

        **TWO MODES:**

        MODE 1 - Specific Keyword Search:
        - User provides a keyword (e.g., "ChatGPT")
        - Fetch 300 videos for that specific keyword
        - Claude AI filters using "Things I Like" preferences

        MODE 2 - Discovery Mode (no keyword):
        - User leaves keyword empty
        - Fetch 300 hottest videos across all "Things I Like" topics
        - Claude AI filters to find best matches

        **Timeframe options:** 24h, 7d, or 30d

        **Process:**
        1. Fetch 300 videos (keyword-specific OR across your interests)
        2. Use Claude AI to filter using "Things I Like" preferences
        3. Return Quick Wins, Emerging Topics, and Breakouts

        **Quota Cost: ~606 units**
        - 6 search.list calls (50 videos each) = 600 units
        - 6 videos.list calls = 6 units

        Args:
            keyword: Single keyword/phrase (optional - if empty, uses discovery mode)
            timeframe: "24h", "7d", or "30d"
            max_videos: Number of videos to fetch (default: 300)

        Returns:
            Dict with videos and AI analysis
        """

        # Load "Things I Like" config for Claude filtering
        config_path = Path(f"workspaces/{self.workspace_id}/config/things-i-like.json")

        if not config_path.exists():
            return {
                'success': False,
                'error': 'Things I Like configuration not found. Please configure your preferences first.'
            }

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to load Things I Like config: {e}'
            }

        # Build user preferences for Claude
        user_preferences = {
            'core_topics': ', '.join(config.get('keywords', [])),
            'content_style': config.get('content_style', 'any'),
            'audience_level': config.get('audience_level', 'any'),
            'things_i_like_to_make': f"I like creating content about: {', '.join(config.get('keywords', []))}. {config.get('notes', '')}"
        }

        # Determine mode
        is_discovery_mode = not keyword or keyword.strip() == ""

        if is_discovery_mode:
            print(f"[Simple Finder] MODE: Discovery (no keyword - using 'Things I Like')")
            print(f"[Simple Finder] Topics: {', '.join(config.get('keywords', [])[:3])}...")
        else:
            print(f"[Simple Finder] MODE: Keyword Search")
            print(f"[Simple Finder] Keyword: '{keyword}'")

        print(f"[Simple Finder] Timeframe: {timeframe}")
        print(f"[Simple Finder] Target: {max_videos} videos")

        # Calculate published_after
        published_after = self._get_published_after(timeframe)

        all_videos = []
        errors = []
        quota_used = 0

        # Search for videos
        try:
            if is_discovery_mode:
                # DISCOVERY MODE: Search across "Things I Like" keywords
                print(f"[Simple Finder] Fetching hottest videos across your interests...")

                # Use first 3-5 keywords to get diverse trending content
                search_keywords = config.get('keywords', [])[:5]
                if not search_keywords:
                    return {
                        'success': False,
                        'error': 'No keywords found in Things I Like configuration.'
                    }

                # Combine keywords for a broad search
                broad_query = ' OR '.join(search_keywords[:3])  # Use OR for broader results

                videos = self.youtube_client.search_videos(
                    query=broad_query,
                    max_results=max_videos,
                    published_after=published_after,
                    order="viewCount",  # Get hottest videos
                    min_views=5000,  # Higher threshold for discovery
                    region_code="US"
                )

                # Add context
                for video in videos:
                    video['source'] = 'discovery_mode'
                    video['search_keyword'] = 'discovery'
                    video['source_region'] = 'US'
                    video['subscriber_count'] = '0'

                    scores = self._calculate_trend_scores(video)
                    video.update(scores)

            else:
                # KEYWORD MODE: Search for specific keyword
                print(f"[Simple Finder] Fetching videos for '{keyword}'...")

                videos = self.youtube_client.search_videos(
                    query=keyword,
                    max_results=max_videos,
                    published_after=published_after,
                    order="viewCount",
                    min_views=1000,  # Low threshold for more Claude candidates
                    region_code="US"
                )

                # Add context
                for video in videos:
                    video['source'] = 'keyword_search'
                    video['search_keyword'] = keyword
                    video['source_region'] = 'US'
                    video['subscriber_count'] = '0'

                    scores = self._calculate_trend_scores(video)
                    video.update(scores)

            all_videos = videos
            quota_used = (max_videos // 50) * 100  # Approximate

            print(f"[Simple Finder] Found: {len(videos)} videos")

        except Exception as e:
            error_msg = f"Search failed: {str(e)}"
            errors.append(error_msg)
            print(f"[Simple Finder] [ERROR]: {e}")
            return {
                'success': False,
                'error': error_msg
            }

        print(f"[Simple Finder] Quota used: ~{quota_used} units")

        # Prepare result
        result = {
            'success': True,
            'timestamp': datetime.now().isoformat(),
            'strategy': 'discovery' if is_discovery_mode else 'keyword_search',
            'mode': 'Discovery (Things I Like)' if is_discovery_mode else 'Keyword Search',
            'keyword': keyword if keyword else 'discovery',
            'timeframe': timeframe,
            'total_videos': len(all_videos),
            'videos': all_videos,
            'errors': errors,
            'quota_used': quota_used,
            'quota_status': self.youtube_client.get_quota_status()
        }

        # Claude AI Analysis (CRITICAL)
        if all_videos:
            print(f"\n[Simple Finder] Running Claude AI filtering...")
            try:
                analyzer = VideoAnalyzer(workspace_id=self.workspace_id)
                analysis_result = analyzer.analyze_videos(
                    all_videos,
                    focus='quick_wins',
                    user_preferences=user_preferences
                )

                if analysis_result.get('success'):
                    result['ai_analysis'] = analysis_result.get('analysis', {})
                    result['analysis_method'] = analysis_result.get('method', 'claude')
                    print(f"[Simple Finder] Claude filtering complete!")

                    # Print summary
                    analysis = result['ai_analysis']
                    if 'emerging_topics' in analysis:
                        print(f"  - Emerging topics: {len(analysis['emerging_topics'])}")
                    if 'quick_wins' in analysis:
                        print(f"  - Quick wins: {len(analysis['quick_wins'])}")
                    if 'breakouts' in analysis:
                        print(f"  - Breakouts: {len(analysis['breakouts'])}")
                    if 'filtered_out' in analysis:
                        print(f"  - Filtered out: {len(analysis['filtered_out'])} videos")
                else:
                    print(f"[Simple Finder] Claude filtering failed")

            except Exception as e:
                print(f"[WARNING] AI filtering failed: {e}")
                errors.append(f"AI analysis: {str(e)}")

        return result

    def find_trends_from_things_i_like(
        self,
        timeframe: str = "7d",
        max_keywords: int = 1,
        videos_per_keyword: int = 300,
        analyze: bool = True,
        regions: List[str] = ["US"]
    ) -> Dict[str, Any]:
        """
        OPTIMIZED: Find trending videos using 'Things I Like' configuration.

        **New Approach (300 videos → Claude filters):**
        - Searches 300 videos for 1 keyword (6 paginated API calls)
        - 7-day timeframe gives fresh + slightly aged content
        - Claude AI filters down to Quick Wins, Emerging Topics, Breakouts

        **Quota Cost: ~606 units per scan**
        - 6 × search.list (100 units each) = 600 units
        - 6 × videos.list (1 unit each) = 6 units

        **Scans per day: ~16 scans** (10,000 / 606)

        Args:
            timeframe: "24h", "7d", or "30d" (default: 7d recommended)
            max_keywords: Number of keywords to search (default: 1 for deep search)
            videos_per_keyword: Videos per keyword (default: 300)
            analyze: Run Claude AI analysis (default True)

        Returns:
            Dict with videos and AI analysis (emerging_topics, quick_wins, breakouts)
        """
        # Load 'Things I Like' config
        config_path = Path(f"workspaces/{self.workspace_id}/config/things-i-like.json")

        if not config_path.exists():
            return {
                'success': False,
                'error': 'Things I Like configuration not found. Please configure your preferences first.'
            }

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except Exception as e:
            return {
                'success': False,
                'error': f'Failed to load Things I Like config: {e}'
            }

        keywords = config.get('keywords', [])
        if not keywords:
            return {
                'success': False,
                'error': 'No keywords configured in Things I Like. Please add some topics.'
            }

        # Limit to max_keywords
        keywords = keywords[:max_keywords]

        # Build user preferences for Claude
        user_preferences = {
            'core_topics': ', '.join(keywords),
            'content_style': config.get('content_style', 'any'),
            'audience_level': config.get('audience_level', 'any'),
            'things_i_like_to_make': f"I like creating content about: {', '.join(keywords)}. {config.get('notes', '')}"
        }

        print(f"[Targeted Finder] Using {len(keywords)} keyword(s) from 'Things I Like'")
        print(f"[Targeted Finder] Target: {videos_per_keyword} videos/keyword")
        print(f"[Targeted Finder] Timeframe: {timeframe}")

        # Calculate published_after
        published_after = self._get_published_after(timeframe)

        all_videos = []
        errors = []
        quota_used = 0

        # Search for each keyword with pagination (300 videos = 6 API calls)
        for i, keyword in enumerate(keywords, 1):
            print(f"\n[Targeted Finder] [{i}/{len(keywords)}] Searching: '{keyword}'")

            try:
                videos = self.youtube_client.search_videos(
                    query=keyword,
                    max_results=videos_per_keyword,  # 300 videos (6 paginated calls)
                    published_after=published_after,
                    order="viewCount",
                    min_views=1000,  # Lower threshold for more Claude candidates
                    region_code="US"
                )

                # Add context
                for video in videos:
                    video['source'] = 'targeted_search'
                    video['search_keyword'] = keyword
                    video['source_region'] = 'global'
                    video['subscriber_count'] = '0'

                    # Calculate scores
                    scores = self._calculate_trend_scores(video)
                    video.update(scores)

                all_videos.extend(videos)

                # Quota tracking (already done in youtube_client)
                quota_used += (videos_per_keyword // 50) * 100  # Approximate

                print(f"[Targeted Finder] Found: {len(videos)} videos for '{keyword}'")

            except Exception as e:
                error_msg = f"Keyword '{keyword}': {str(e)}"
                errors.append(error_msg)
                print(f"[Targeted Finder] [ERROR]: {e}")

        # Deduplicate
        seen = set()
        unique_videos = []
        for video in all_videos:
            if video['video_id'] not in seen:
                seen.add(video['video_id'])
                unique_videos.append(video)

        print(f"\n[Targeted Finder] Total: {len(unique_videos)} unique videos (deduplicated from {len(all_videos)})")
        print(f"[Targeted Finder] Quota used: ~{quota_used} units")

        # Prepare result
        result = {
            'timestamp': datetime.now().isoformat(),
            'strategy': 'targeted_from_things_i_like',
            'keywords': keywords,
            'regions': regions,
            'timeframe': timeframe,
            'total_videos': len(unique_videos),
            'videos': unique_videos,
            'errors': errors,
            'quota_used': quota_used,
            'quota_status': self.youtube_client.get_quota_status()
        }

        # Claude AI Analysis
        if analyze and unique_videos:
            print(f"\n[Targeted Finder] Running Claude AI Analysis...")
            try:
                analyzer = VideoAnalyzer(workspace_id=self.workspace_id)
                analysis_result = analyzer.analyze_videos(
                    unique_videos,
                    focus='quick_wins',
                    user_preferences=user_preferences
                )

                if analysis_result.get('success'):
                    result['ai_analysis'] = analysis_result.get('analysis', {})
                    result['analysis_method'] = analysis_result.get('method', 'claude')
                    print(f"[Targeted Finder] Analysis complete!")

                    # Print summary
                    analysis = result['ai_analysis']
                    if 'emerging_topics' in analysis:
                        print(f"  - Emerging topics: {len(analysis['emerging_topics'])}")
                    if 'quick_wins' in analysis:
                        print(f"  - Quick wins: {len(analysis['quick_wins'])}")
                    if 'breakouts' in analysis:
                        print(f"  - Breakouts: {len(analysis['breakouts'])}")
                else:
                    print(f"[Targeted Finder] Analysis failed")

            except Exception as e:
                print(f"[WARNING] AI analysis failed: {e}")
                errors.append(f"AI analysis: {str(e)}")

        return result

    def find_trends(
        self,
        keywords: List[str],
        timeframe: str = "24h",
        filter_mode: str = "medium",
        max_results_per_keyword: int = 50,
        category: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Find trending videos for given keywords.

        Args:
            keywords: List of keywords to search
            timeframe: "24h", "7d", or "30d"
            filter_mode: "light", "medium", or "strict"
            max_results_per_keyword: Max videos per keyword (default 50)
            category: Optional category label for organization

        Returns:
            Dict with trending videos and metadata
        """
        # Calculate published_after timestamp
        published_after = self._get_published_after(timeframe)

        # Filter thresholds based on mode
        thresholds = self._get_filter_thresholds(filter_mode)

        all_videos = []
        errors = []

        print(f"[Trend Finder] Searching for {len(keywords)} keyword(s) in {timeframe} timeframe...")

        # Search for each keyword
        for i, keyword in enumerate(keywords, 1):
            print(f"[{i}/{len(keywords)}] Searching: {keyword}")

            try:
                videos = self.youtube_client.search_videos(
                    query=keyword,
                    max_results=max_results_per_keyword,
                    published_after=published_after,
                    order="viewCount",
                    min_views=10000  # Minimum 10k views as specified
                )

                # Enrich videos with channel data and scoring
                for video in videos:
                    try:
                        # Get channel info
                        channel_info = self.youtube_client.get_channel_info(video['channel_id'])
                        video['subscriber_count'] = channel_info.get('subscriber_count', '0')

                        # Calculate trend scores
                        scores = self._calculate_trend_scores(video)
                        video.update(scores)

                        # Add search context
                        video['search_keyword'] = keyword

                        all_videos.append(video)

                    except Exception as e:
                        print(f"[WARNING] Failed to enrich video {video.get('video_id')}: {e}")
                        continue

            except (YouTubeAPIError, QuotaExceededError) as e:
                error_msg = f"Failed to search '{keyword}': {str(e)}"
                print(f"[ERROR] {error_msg}")
                errors.append(error_msg)
                continue

        print(f"[Trend Finder] Found {len(all_videos)} total videos")

        # Filter by thresholds
        trending_videos = self._filter_by_thresholds(all_videos, thresholds)

        print(f"[Trend Finder] {len(trending_videos)} videos passed {filter_mode} filter")

        # Sort by composite score
        trending_videos.sort(key=lambda x: x.get('composite_score', 0), reverse=True)

        # Detect multi-channel trends
        trend_topics = self._detect_trend_topics(trending_videos)

        # Prepare result
        result = {
            'timestamp': datetime.now().isoformat(),
            'keywords': keywords,
            'timeframe': timeframe,
            'filter_mode': filter_mode,
            'category': category,
            'total_videos_found': len(all_videos),
            'trending_videos_count': len(trending_videos),
            'videos': trending_videos,
            'trend_topics': trend_topics,
            'errors': errors,
            'quota_status': self.youtube_client.get_quota_status()
        }

        # Save to storage
        self._save_trend_scan(result)

        return result

    def _get_published_after(self, timeframe: str) -> str:
        """
        Calculate published_after timestamp for timeframe.

        Args:
            timeframe: "24h", "7d", or "30d"

        Returns:
            ISO 8601 timestamp string
        """
        now = datetime.now()

        if timeframe == "24h":
            delta = timedelta(hours=24)
        elif timeframe == "7d":
            delta = timedelta(days=7)
        elif timeframe == "30d":
            delta = timedelta(days=30)
        else:
            delta = timedelta(hours=24)  # Default to 24h

        published_after = now - delta
        return published_after.strftime("%Y-%m-%dT%H:%M:%SZ")

    def _get_filter_thresholds(self, mode: str) -> Dict[str, float]:
        """
        Get scoring thresholds for filter mode.

        Args:
            mode: "light", "medium", or "strict"

        Returns:
            Dict of threshold values
        """
        thresholds = {
            "light": {
                "min_overperformance_score": 1.0,
                "min_engagement_rate": 0.01,  # 1%
                "min_velocity_score": 0.5,
                "min_composite_score": 2.0
            },
            "medium": {
                "min_overperformance_score": 2.0,
                "min_engagement_rate": 0.02,  # 2%
                "min_velocity_score": 1.0,
                "min_composite_score": 4.0
            },
            "strict": {
                "min_overperformance_score": 3.0,
                "min_engagement_rate": 0.03,  # 3%
                "min_velocity_score": 2.0,
                "min_composite_score": 6.0
            }
        }

        return thresholds.get(mode, thresholds["medium"])

    def _calculate_trend_scores(self, video: Dict) -> Dict[str, float]:
        """
        Calculate trend scores for a video.

        Returns:
            Dict with scoring metrics
        """
        # Parse counts
        views = int(video.get('view_count', 0))
        likes = int(video.get('like_count', 0))
        comments = int(video.get('comment_count', 0))
        subscribers = int(video.get('subscriber_count', 0))

        # Calculate hours since publish
        try:
            published_dt = datetime.fromisoformat(video['published_at'].replace('Z', '+00:00'))
            hours_since_publish = max((datetime.now().astimezone() - published_dt).total_seconds() / 3600, 1)
        except:
            hours_since_publish = 24  # Default

        # 1. Overperformance Score (views relative to subscriber count)
        if subscribers > 0:
            overperformance_score = (views / subscribers) * 10  # Scaled
        else:
            overperformance_score = views / 1000  # Fallback for channels without subscriber data

        # 2. Engagement Rate (likes + comments / views)
        if views > 0:
            engagement_rate = (likes + comments) / views
        else:
            engagement_rate = 0

        # 3. Velocity Score (views per hour)
        velocity_score = views / hours_since_publish

        # 4. Composite Score (weighted combination)
        composite_score = (
            overperformance_score * 0.4 +
            (engagement_rate * 1000) * 0.3 +  # Scale engagement rate
            (velocity_score / 100) * 0.3  # Scale velocity
        )

        return {
            'overperformance_score': round(overperformance_score, 2),
            'engagement_rate': round(engagement_rate, 4),
            'velocity_score': round(velocity_score, 2),
            'composite_score': round(composite_score, 2),
            'hours_since_publish': round(hours_since_publish, 1)
        }

    def _filter_by_thresholds(self, videos: List[Dict], thresholds: Dict[str, float]) -> List[Dict]:
        """
        Filter videos by threshold criteria.

        Args:
            videos: List of video dicts with scores
            thresholds: Threshold values

        Returns:
            Filtered list of videos
        """
        filtered = []

        for video in videos:
            # Check all thresholds
            if (
                video.get('overperformance_score', 0) >= thresholds['min_overperformance_score'] and
                video.get('engagement_rate', 0) >= thresholds['min_engagement_rate'] and
                video.get('velocity_score', 0) >= thresholds['min_velocity_score'] and
                video.get('composite_score', 0) >= thresholds['min_composite_score']
            ):
                filtered.append(video)

        return filtered

    def _detect_trend_topics(self, videos: List[Dict]) -> List[Dict[str, Any]]:
        """
        Detect emerging trends by finding topics covered by multiple channels.

        Args:
            videos: List of trending videos

        Returns:
            List of trend topic dicts
        """
        # Group videos by title similarity (simple keyword extraction)
        topic_groups = defaultdict(list)

        for video in videos:
            # Extract key terms from title (simplified - would use NLP in production)
            title_lower = video['title'].lower()
            words = [w for w in title_lower.split() if len(w) > 4]

            # Group by common words (very simplified approach)
            for word in words[:3]:  # Check first 3 significant words
                topic_groups[word].append(video)

        # Find topics with multiple channels
        trend_topics = []

        for topic, topic_videos in topic_groups.items():
            if len(topic_videos) < 2:
                continue

            # Check if multiple different channels
            unique_channels = len(set(v['channel_id'] for v in topic_videos))

            if unique_channels >= 2:
                # Calculate average scores
                avg_composite = sum(v.get('composite_score', 0) for v in topic_videos) / len(topic_videos)

                trend_topics.append({
                    'topic_keyword': topic,
                    'video_count': len(topic_videos),
                    'channel_count': unique_channels,
                    'avg_composite_score': round(avg_composite, 2),
                    'sample_videos': [
                        {
                            'title': v['title'],
                            'channel': v['channel_title'],
                            'views': v['view_count']
                        }
                        for v in topic_videos[:3]  # Top 3 examples
                    ]
                })

        # Sort by relevance
        trend_topics.sort(key=lambda x: (x['channel_count'], x['avg_composite_score']), reverse=True)

        return trend_topics[:10]  # Top 10 trending topics

    def _save_trend_scan(self, result: Dict):
        """
        Save trend scan results to storage.

        Args:
            result: Trend scan result dict
        """
        try:
            # Generate filename
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            timeframe = result['timeframe']
            category = result.get('category', 'general')

            filename = f"{timestamp}_{timeframe}_{category}.json"
            filepath = self.trends_dir / filename

            # Save full result
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2, ensure_ascii=False)

            print(f"[Trend Finder] Saved results to: {filepath}")

        except Exception as e:
            print(f"[ERROR] Failed to save trend scan: {e}")

    def load_trend_scan(self, filename: str) -> Optional[Dict]:
        """
        Load a previously saved trend scan.

        Args:
            filename: Name of the scan file

        Returns:
            Trend scan result dict or None if not found
        """
        filepath = self.trends_dir / filename

        if not filepath.exists():
            return None

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[ERROR] Failed to load trend scan: {e}")
            return None

    def list_trend_scans(self) -> List[Dict[str, str]]:
        """
        List all saved trend scans.

        Returns:
            List of scan metadata dicts
        """
        scans = []

        for filepath in self.trends_dir.glob("*.json"):
            if filepath.name == "favorites.json":
                continue

            try:
                # Parse filename
                parts = filepath.stem.split('_')
                if len(parts) >= 4:
                    date = parts[0]
                    time = parts[1]
                    timeframe = parts[2]
                    category = '_'.join(parts[3:])

                    scans.append({
                        'filename': filepath.name,
                        'date': date,
                        'time': time,
                        'timeframe': timeframe,
                        'category': category,
                        'filepath': str(filepath)
                    })
            except Exception:
                continue

        # Sort by date descending
        scans.sort(key=lambda x: (x['date'], x['time']), reverse=True)

        return scans

    def save_to_favorites(self, video_data: Dict) -> bool:
        """
        Save a video to favorites.

        Args:
            video_data: Video dict to save

        Returns:
            True if successful
        """
        favorites_path = self.trends_dir / "favorites.json"

        try:
            # Load existing favorites
            if favorites_path.exists():
                with open(favorites_path, 'r', encoding='utf-8') as f:
                    favorites = json.load(f)
            else:
                favorites = {'videos': []}

            # Add new favorite (avoid duplicates)
            video_id = video_data['video_id']
            if not any(v['video_id'] == video_id for v in favorites['videos']):
                favorites['videos'].append({
                    **video_data,
                    'favorited_at': datetime.now().isoformat()
                })

            # Save updated favorites
            with open(favorites_path, 'w', encoding='utf-8') as f:
                json.dump(favorites, f, indent=2, ensure_ascii=False)

            return True

        except Exception as e:
            print(f"[ERROR] Failed to save favorite: {e}")
            return False

    def remove_from_favorites(self, video_id: str) -> bool:
        """
        Remove a video from favorites.

        Args:
            video_id: Video ID to remove

        Returns:
            True if successful
        """
        favorites_path = self.trends_dir / "favorites.json"

        if not favorites_path.exists():
            return False

        try:
            with open(favorites_path, 'r', encoding='utf-8') as f:
                favorites = json.load(f)

            # Remove video
            favorites['videos'] = [v for v in favorites['videos'] if v['video_id'] != video_id]

            # Save updated favorites
            with open(favorites_path, 'w', encoding='utf-8') as f:
                json.dump(favorites, f, indent=2, ensure_ascii=False)

            return True

        except Exception as e:
            print(f"[ERROR] Failed to remove favorite: {e}")
            return False

    def get_favorites(self) -> List[Dict]:
        """
        Get all favorited videos.

        Returns:
            List of favorite video dicts
        """
        favorites_path = self.trends_dir / "favorites.json"

        if not favorites_path.exists():
            return []

        try:
            with open(favorites_path, 'r', encoding='utf-8') as f:
                favorites = json.load(f)
                return favorites.get('videos', [])
        except Exception as e:
            print(f"[ERROR] Failed to load favorites: {e}")
            return []

    def add_favorite(self, video: Dict) -> bool:
        """
        Add a video to favorites.

        Args:
            video: Video dict with video_id, title, channel, etc.

        Returns:
            True if successful
        """
        favorites_path = self.trends_dir / "favorites.json"

        # Load existing favorites
        if favorites_path.exists():
            try:
                with open(favorites_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except:
                data = {'videos': []}
        else:
            data = {'videos': []}

        # Check if video already exists
        video_id = video.get('video_id', '')
        for existing_video in data['videos']:
            if existing_video.get('video_id') == video_id:
                print(f"[INFO] Video already in favorites: {video_id}")
                return True

        # Add video with timestamp
        video_with_meta = video.copy()
        video_with_meta['added_at'] = datetime.now().isoformat()
        data['videos'].append(video_with_meta)

        # Save
        try:
            with open(favorites_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            print(f"[SUCCESS] Added video to favorites: {video.get('title', video_id)}")
            return True
        except Exception as e:
            print(f"[ERROR] Failed to save favorite video: {e}")
            return False

    def remove_favorite(self, video_id: str) -> bool:
        """
        Remove a video from favorites.

        Args:
            video_id: Video ID to remove

        Returns:
            True if successful
        """
        favorites_path = self.trends_dir / "favorites.json"

        if not favorites_path.exists():
            return False

        try:
            with open(favorites_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Filter out the video
            original_count = len(data.get('videos', []))
            data['videos'] = [v for v in data.get('videos', []) if v.get('video_id') != video_id]

            # Save
            with open(favorites_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)

            removed_count = original_count - len(data['videos'])
            if removed_count > 0:
                print(f"[SUCCESS] Removed video from favorites: {video_id}")
                return True
            else:
                print(f"[INFO] Video not found in favorites: {video_id}")
                return False

        except Exception as e:
            print(f"[ERROR] Failed to remove favorite video: {e}")
            return False

    def discover_trending_topics(self, interests: List[str] = None) -> Dict:
        """
        Discover trending topics using Perplexity AI based on user interests.
        Does 10 separate searches for comprehensive coverage.

        Args:
            interests: List of interest areas (optional)

        Returns:
            Dict with success status and discovered topics
        """
        try:
            from scripts.perplexity_client import PerplexityClient

            # Initialize Perplexity client
            perplexity = PerplexityClient(workspace_id=self.workspace_id)

            # Default interest areas if none provided
            default_interests = [
                "AI tools and automation",
                "ChatGPT and other AI news for business owners",
                "Google and Meta advertising",
                "Productivity and workflow tools",
                "SaaS deals and software",
                "Prompt engineering techniques",
                "Business automation",
                "YouTube growth strategies",
                "Tech news and launches",
                "Marketing automation tools"
            ]

            search_interests = interests if interests and len(interests) > 0 else default_interests

            # Limit to 10 searches maximum
            search_interests = search_interests[:10]

            print(f"[Trend Discovery] Running {len(search_interests)} Perplexity searches in parallel...")

            all_topics = []
            successful_searches = 0

            # Function to search single interest
            def search_interest(i, interest):
                print(f"[Trend Discovery] Search {i+1}/{len(search_interests)}: {interest}")

                prompt = f"""Find 10 trending YouTube topics about {interest} from October 2025.

For each topic provide:
Title: The trending topic/keyword
Why: What happened (product launch, news, update, trend)
When: Month and year (e.g., "October 2025" or "Recent" if very recent)
Sources: 1-2 URLs
Keywords: 5 SEO keywords

Format each topic like this:
1. Title: [topic name]
Why: [what happened]
When: [month year or "Recent"]
Sources: [URL1], [URL2]
Keywords: [kw1, kw2, kw3, kw4, kw5]

Continue for all 10 topics (numbered 1-10)."""

                # Query Perplexity with increased token limit for 10 full topics
                response = perplexity.search(prompt, max_tokens=8000)

                if response.get('success'):
                    content = response.get('content', '')
                    citations = response.get('citations', [])

                    # Parse with citations from Perplexity response
                    topics = self._parse_topics_from_response_v2(content, citations)

                    # Add source interest to each topic
                    for topic in topics:
                        topic['source_interest'] = interest

                    print(f"[Trend Discovery] ✓ Found {len(topics)} topics for '{interest}'")
                    return topics, True
                else:
                    print(f"[Trend Discovery] ✗ Search failed for '{interest}'")
                    return [], False

            # Run searches in parallel using ThreadPoolExecutor
            from concurrent.futures import ThreadPoolExecutor, as_completed

            # Track results per interest
            interest_results = {}

            with ThreadPoolExecutor(max_workers=5) as executor:
                # Submit all searches
                futures = {executor.submit(search_interest, i, interest): interest
                          for i, interest in enumerate(search_interests)}

                # Collect results as they complete
                for future in as_completed(futures):
                    interest = futures[future]
                    topics, success = future.result()
                    interest_results[interest] = len(topics)
                    if success:
                        all_topics.extend(topics)
                        successful_searches += 1

            # Remove duplicates based on keyword
            seen_keywords = set()
            unique_topics = []
            duplicates_removed = 0

            for topic in all_topics:
                keyword = topic.get('keyword', '').lower()
                if keyword and keyword not in seen_keywords:
                    seen_keywords.add(keyword)
                    unique_topics.append(topic)
                else:
                    duplicates_removed += 1

            # Save discovered topics
            topics_path = self.trends_dir / "discovered-topics.json"
            search_date = datetime.now().strftime('%Y-%m-%d %I-%M-%S %p')
            topics_data = {
                'timestamp': datetime.now().isoformat(),
                'interests': search_interests,
                'topics': unique_topics,
                'total_searches': len(search_interests),
                'successful_searches': successful_searches,
                'total_topics_found': len(all_topics),
                'duplicates_removed': duplicates_removed
            }

            with open(topics_path, 'w', encoding='utf-8') as f:
                json.dump(topics_data, f, indent=2)

            # Print comprehensive summary
            print("\n" + "="*80)
            print("TREND DISCOVERY SUMMARY")
            print("="*80)
            print(f"Total Searches Executed: {len(search_interests)}")
            print(f"Successful Searches: {successful_searches}")
            print(f"Failed Searches: {len(search_interests) - successful_searches}")
            print(f"Raw Topics Found: {len(all_topics)}")
            print(f"Duplicates Removed: {duplicates_removed}")
            print(f"Unique Topics Returned: {len(unique_topics)}")
            print(f"Expected Topics (10 per search): {len(search_interests) * 10}")
            print(f"Success Rate: {(len(unique_topics) / (len(search_interests) * 10) * 100):.1f}%")
            print("\nPer-Interest Breakdown:")
            print("-" * 80)
            for interest, count in sorted(interest_results.items(), key=lambda x: x[1]):
                status = "✓" if count >= 10 else "⚠" if count > 0 else "✗"
                print(f"{status} {interest}: {count} topics")
            print("="*80 + "\n")

            return {
                'success': True,
                'topics': unique_topics,
                'topics_returned': len(unique_topics),
                'total_searches': len(search_interests),
                'successful_searches': successful_searches,
                'total_topics_found': len(all_topics),
                'duplicates_removed': duplicates_removed,
                'unique_topics': len(unique_topics),
                'search_date': search_date,
                'interests_searched': search_interests
            }

        except Exception as e:
            print(f"[ERROR] Topic discovery failed: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def get_last_discovered_topics(self) -> Dict:
        """
        Get the last discovered topics from saved file.

        Returns:
            Dict with success status and discovered topics data
        """
        topics_path = self.trends_dir / "discovered-topics.json"

        if not topics_path.exists():
            return {
                'success': False,
                'error': 'No discovered topics found. Run a discovery search first.'
            }

        try:
            with open(topics_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            return {
                'success': True,
                'topics': data.get('topics', []),
                'timestamp': data.get('timestamp'),
                'interests': data.get('interests', []),
                'topics_returned': len(data.get('topics', [])),
                'total_searches': data.get('total_searches', 0),
                'successful_searches': data.get('successful_searches', 0),
                'total_topics_found': data.get('total_topics_found', 0),
                'duplicates_removed': data.get('duplicates_removed', 0),
                'unique_topics': len(data.get('topics', [])),
                'interests_searched': data.get('interests', [])
            }
        except Exception as e:
            print(f"[ERROR] Failed to load discovered topics: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def _parse_topics_from_response(self, content: str) -> List[Dict]:
        """Parse topics from Perplexity AI response with structured format"""
        import re
        topics = []

        # Split into sections (each topic block)
        # Look for "- **Topic**:" pattern as section separator
        topic_blocks = re.split(r'\n(?=-\s*\*\*Topic\*\*:)', content)

        for block in topic_blocks:
            if not block.strip():
                continue

            topic_data = {
                'keyword': '',
                'why_trending': '',
                'when_date': '',
                'links': [],
                'seo_keywords': [],
                'confidence': 'medium',
                'source': 'perplexity_ai'
            }

            lines = block.split('\n')

            for line in lines:
                line = line.strip()

                # Extract Topic
                if '**Topic**:' in line or '**topic**:' in line.lower():
                    topic_data['keyword'] = re.sub(r'[-\*]*\s*\*\*[Tt]opic\*\*:\s*', '', line).strip()
                    topic_data['keyword'] = topic_data['keyword'].replace('**', '').replace('*', '').strip()

                # Extract Why
                elif '**Why**:' in line or '**why**:' in line.lower() or "Why it's trending" in line:
                    topic_data['why_trending'] = re.sub(r'[-\*]*\s*\*\*[Ww]hy(\s+it\'s\s+trending)?\*\*:\s*', '', line).strip()
                    topic_data['why_trending'] = topic_data['why_trending'].replace('**', '').replace('*', '').strip()

                # Extract When
                elif '**When**:' in line or '**when**:' in line.lower():
                    topic_data['when_date'] = re.sub(r'[-\*]*\s*\*\*[Ww]hen\*\*:\s*', '', line).strip()
                    topic_data['when_date'] = topic_data['when_date'].replace('**', '').replace('*', '').strip()

                # Extract Links
                elif '**Links**:' in line or '**links**:' in line.lower():
                    links_text = re.sub(r'[-\*]*\s*\*\*[Ll]inks\*\*:\s*', '', line).strip()
                    # Extract URLs from the links text
                    urls = re.findall(r'https?://[^\s,\)]+', links_text)
                    topic_data['links'] = urls

                # Extract SEO Keywords
                elif '**SEO Keywords**:' in line or '**seo keywords**:' in line.lower():
                    seo_text = re.sub(r'[-\*]*\s*\*\*[Ss][Ee][Oo]\s+[Kk]eywords\*\*:\s*', '', line).strip()
                    # Split by comma and clean up
                    keywords = [kw.strip() for kw in seo_text.split(',') if kw.strip()]
                    topic_data['seo_keywords'] = keywords

                # Extract Confidence
                elif '**Confidence**:' in line or '**confidence**:' in line.lower():
                    conf_text = re.sub(r'[-\*]*\s*\*\*[Cc]onfidence\*\*:\s*', '', line).strip().lower()
                    if 'high' in conf_text:
                        topic_data['confidence'] = 'high'
                    elif 'low' in conf_text:
                        topic_data['confidence'] = 'low'
                    else:
                        topic_data['confidence'] = 'medium'

            # Only add if we got at least a keyword
            if topic_data['keyword'] and len(topic_data['keyword']) > 3:
                # Use why_trending as description if no separate description
                topic_data['description'] = topic_data['why_trending'] or topic_data['keyword']
                topics.append(topic_data)

        # Fallback: simple parsing if structured parsing failed
        if len(topics) == 0:
            lines = content.split('\n')
            for line in lines:
                line = line.strip()
                if not line or len(line) < 5:
                    continue

                # Check if this is a topic line (starts with number or bullet)
                if line[0].isdigit() or line.startswith('*') or line.startswith('-'):
                    # Extract the topic keyword
                    topic_text = line.lstrip('0123456789.*- ').strip()
                    topic_text = topic_text.replace('**', '').replace('*', '').strip()

                    if topic_text and len(topic_text) > 3:
                        topics.append({
                            'keyword': topic_text[:100],
                            'description': topic_text,
                            'why_trending': 'Currently trending',
                            'when_date': 'Recent',
                            'links': [],
                            'seo_keywords': [],
                            'confidence': 'medium',
                            'source': 'perplexity_ai'
                        })

        return topics[:10]  # Return top 10

    def _parse_topics_from_response_v2(self, content: str, citations: List[str] = None) -> List[Dict]:
        """
        More robust parser for the new simplified format.
        Extracts topics from numbered list format with Title/Why/Date/Sources/Keywords fields.
        """
        import re
        topics = []

        # DEBUG: Print first 1000 chars of content
        print(f"\n  [Parser DEBUG] Full content preview (first 1000 chars):\n{content[:1000]}")
        print(f"  [Parser DEBUG] Total content length: {len(content)} chars")

        # Try multiple split patterns to handle different formatting
        # Pattern 1: Standard numbered list with newline
        topic_sections = re.split(r'\n+\s*(?:\*\*)?(\d+)[\.\)]\s*(?:\*\*)?', content)

        print(f"  [Parser DEBUG] Split pattern 1 found {len(topic_sections)} sections")

        # If we got very few sections, try alternative patterns
        if len(topic_sections) < 4:  # Should have at least: [preamble, num1, content1, num2, content2, ...]
            print(f"  [Parser DEBUG] Too few sections, trying alternative split pattern...")
            # Pattern 2: More flexible - handles bold numbers, various spacing
            topic_sections = re.split(r'(?:\n|^)\s*(?:\*\*)?(?:###?\s*)?(\d+)[\.\)]\s*(?:\*\*)?', content)
            print(f"  [Parser DEBUG] Split pattern 2 found {len(topic_sections)} sections")

        # Debug: print first few sections
        for i, sec in enumerate(topic_sections[:6]):
            print(f"  [Parser DEBUG] Section {i}: {sec[:100] if sec else '(empty)'}...")

        # Process pairs of (number, content)
        # After split, we get: [preamble, num1, content1, num2, content2, ...]
        idx = 1
        section_idx = 1
        while idx < len(topic_sections) - 1:
            topic_num = topic_sections[idx].strip()
            section = topic_sections[idx + 1]
            idx += 2
            if not section.strip():
                print(f"  [Parser] Topic {topic_num} section is empty, skipping")
                continue

            if len(section) < 20:
                print(f"  [Parser] Topic {topic_num} section too short ({len(section)} chars), skipping: {section}")
                continue

            print(f"\n  [Parser] Processing Topic {topic_num}:")
            print(f"  [Parser] Content: {section[:200]}...")

            topic_data = {
                'keyword': '',
                'why_trending': '',
                'when_date': '',
                'links': citations[:2] if citations else [],  # Use Perplexity citations as fallback
                'seo_keywords': [],
                'confidence': 'medium',
                'source': 'perplexity_ai'
            }

            lines = section.split('\n')

            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                if not line:
                    continue

                # Remove markdown bold formatting
                line_clean = line.replace('**', '')

                # Extract Title (handle "Title:", "**Title:**", "Topic:")
                if re.match(r'^\*?\*?title\*?\*?:', line_clean, re.IGNORECASE) or re.match(r'^\*?\*?topic\*?\*?:', line_clean, re.IGNORECASE):
                    topic_data['keyword'] = re.sub(r'^\*?\*?(title|topic)\*?\*?:\s*', '', line_clean, flags=re.IGNORECASE).strip()
                    print(f"    [Line {line_num}] Found Title: {topic_data['keyword']}")

                # Extract Why
                elif re.match(r'^\*?\*?why\*?\*?:', line_clean, re.IGNORECASE):
                    topic_data['why_trending'] = re.sub(r'^\*?\*?why\*?\*?:\s*', '', line_clean, flags=re.IGNORECASE).strip()
                    print(f"    [Line {line_num}] Found Why: {topic_data['why_trending'][:80]}...")

                # Extract Date/When
                elif re.match(r'^\*?\*?(date|when)\*?\*?:', line_clean, re.IGNORECASE):
                    topic_data['when_date'] = re.sub(r'^\*?\*?(date|when)\*?\*?:\s*', '', line_clean, flags=re.IGNORECASE).strip()
                    print(f"    [Line {line_num}] Found When: {topic_data['when_date']}")

                # Extract Sources
                elif re.match(r'^\*?\*?(sources|links)\*?\*?:', line_clean, re.IGNORECASE):
                    sources_text = re.sub(r'^\*?\*?(sources|links)\*?\*?:\s*', '', line_clean, flags=re.IGNORECASE).strip()
                    # Extract URLs
                    urls = re.findall(r'https?://[^\s,\)]+', sources_text)
                    if urls:
                        topic_data['links'] = urls
                        print(f"    [Line {line_num}] Found Sources: {len(urls)} URLs")

                # Extract Keywords
                elif re.match(r'^\*?\*?(keywords|seo)\*?\*?:', line_clean, re.IGNORECASE):
                    keywords_text = re.sub(r'^\*?\*?(keywords|seo)\*?\*?:\s*', '', line_clean, flags=re.IGNORECASE).strip()
                    # Split by comma
                    keywords = [kw.strip() for kw in keywords_text.split(',') if kw.strip()]
                    topic_data['seo_keywords'] = keywords[:7]  # Limit to 7
                    print(f"    [Line {line_num}] Found Keywords: {len(keywords)} keywords")

            # Validation: Only add if we have minimum required fields (relaxed validation)
            has_keyword = topic_data['keyword'] and len(topic_data['keyword']) > 3
            has_why = topic_data['why_trending'] and len(topic_data['why_trending']) > 5

            print(f"\n  [Parser] Topic {topic_num} Validation:")
            print(f"    Keyword: {'✓ ' + topic_data['keyword'][:50] if has_keyword else '✗ MISSING or too short'}")
            print(f"    Why: {'✓ ' + topic_data['why_trending'][:50] + '...' if has_why else '✗ MISSING or too short'}")
            print(f"    When: {topic_data['when_date'] if topic_data['when_date'] else '(none)'}")
            print(f"    Links: {len(topic_data['links'])} URLs")
            print(f"    Keywords: {len(topic_data['seo_keywords'])} SEO keywords")

            if has_keyword and has_why:
                # Set description
                topic_data['description'] = topic_data['why_trending']

                # Determine confidence based on specificity
                has_date = topic_data['when_date'] and len(topic_data['when_date']) > 2
                has_links = topic_data['links'] and len(topic_data['links']) > 0

                if has_date and has_links:
                    topic_data['confidence'] = 'high'
                elif has_date or has_links:
                    topic_data['confidence'] = 'medium'
                else:
                    topic_data['confidence'] = 'low'

                topics.append(topic_data)
                print(f"  [Parser] ✓✓✓ ACCEPTED Topic {topic_num}: {topic_data['keyword']} (confidence: {topic_data['confidence']})")
            else:
                print(f"  [Parser] ✗✗✗ REJECTED Topic {topic_num}: Missing required fields")

        print(f"\n  [Parser] FINAL: Extracted {len(topics)} topics from this response\n")
        return topics

    def get_favorite_topics(self) -> List[Dict]:
        """
        Get all favorited topics.

        Returns:
            List of favorite topic dicts
        """
        topics_path = self.trends_dir / "favorite-topics.json"

        if not topics_path.exists():
            return []

        try:
            with open(topics_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get('topics', [])
        except Exception as e:
            print(f"[ERROR] Failed to load favorite topics: {e}")
            return []

    def add_favorite_topic(self, topic: Dict) -> bool:
        """
        Add a topic to favorites.

        Args:
            topic: Topic dict with keyword, description, confidence

        Returns:
            True if successful
        """
        topics_path = self.trends_dir / "favorite-topics.json"

        # Load existing favorites
        if topics_path.exists():
            try:
                with open(topics_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except:
                data = {'topics': []}
        else:
            data = {'topics': []}

        # Check if topic already exists
        keyword = topic.get('keyword', '')
        for existing_topic in data['topics']:
            if existing_topic.get('keyword') == keyword:
                print(f"[INFO] Topic already in favorites: {keyword}")
                return True

        # Add topic with timestamp
        topic_with_meta = topic.copy()
        topic_with_meta['added_at'] = datetime.now().isoformat()
        data['topics'].append(topic_with_meta)

        # Save
        try:
            with open(topics_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            print(f"[SUCCESS] Added topic to favorites: {keyword}")
            return True
        except Exception as e:
            print(f"[ERROR] Failed to save favorite topic: {e}")
            return False

    def remove_favorite_topic(self, keyword: str) -> bool:
        """
        Remove a topic from favorites.

        Args:
            keyword: Topic keyword to remove

        Returns:
            True if successful
        """
        topics_path = self.trends_dir / "favorite-topics.json"

        if not topics_path.exists():
            return False

        try:
            with open(topics_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Filter out the topic
            original_count = len(data.get('topics', []))
            data['topics'] = [t for t in data.get('topics', []) if t.get('keyword') != keyword]

            # Save
            with open(topics_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)

            removed = original_count > len(data['topics'])
            if removed:
                print(f"[SUCCESS] Removed topic from favorites: {keyword}")
            return removed

        except Exception as e:
            print(f"[ERROR] Failed to remove favorite topic: {e}")
            return False

    def get_things_i_like_config(self) -> Dict:
        """
        Get 'Things I Like' configuration (JSON format).

        Returns:
            Dict with keywords, content_style, audience_level, notes
        """
        config_path = Path(f"workspaces/{self.workspace_id}/config/things-i-like.json")

        if not config_path.exists():
            return {
                'keywords': [],
                'content_style': 'any',
                'audience_level': 'any',
                'notes': ''
            }

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[ERROR] Failed to load Things I Like config: {e}")
            return {
                'keywords': [],
                'content_style': 'any',
                'audience_level': 'any',
                'notes': ''
            }

    def get_things_i_like(self) -> str:
        """
        Get 'Things I Like' preferences for Claude AI filtering (legacy text format).

        Returns:
            String with user preferences
        """
        settings_path = self.trends_dir / "things-i-like.txt"

        if not settings_path.exists():
            return ""

        try:
            with open(settings_path, 'r', encoding='utf-8') as f:
                return f.read().strip()
        except Exception as e:
            print(f"[ERROR] Failed to load Things I Like: {e}")
            return ""

    def save_things_i_like(self, preferences: str) -> bool:
        """
        Save 'Things I Like' preferences.

        Args:
            preferences: String describing user preferences

        Returns:
            True if successful
        """
        settings_path = self.trends_dir / "things-i-like.txt"

        try:
            with open(settings_path, 'w', encoding='utf-8') as f:
                f.write(preferences.strip())
            print(f"[SUCCESS] Saved Things I Like preferences")
            return True
        except Exception as e:
            print(f"[ERROR] Failed to save Things I Like: {e}")
            return False


# Example usage
if __name__ == "__main__":
    # Test trend finder
    finder = TrendFinder()

    print("Testing Trend Finder...")
    print("=" * 60)

    result = finder.find_trends(
        keywords=["AI tools"],
        timeframe="7d",
        filter_mode="medium",
        category="ai"
    )

    print(f"\nResults:")
    print(f"  Total videos found: {result['total_videos_found']}")
    print(f"  Trending videos: {result['trending_videos_count']}")

    if result['trending_videos_count'] > 0:
        print(f"\nTop 3 Trending Videos:")
        for i, video in enumerate(result['videos'][:3], 1):
            print(f"\n  {i}. {video['title']}")
            print(f"     Channel: {video['channel_title']}")
            print(f"     Views: {video['view_count']:,}")
            print(f"     Composite Score: {video['composite_score']}")
            print(f"     Overperformance: {video['overperformance_score']}")
            print(f"     Engagement Rate: {video['engagement_rate']:.2%}")

    if result['trend_topics']:
        print(f"\n  Detected {len(result['trend_topics'])} trending topics")
        for topic in result['trend_topics'][:3]:
            print(f"    - {topic['topic_keyword']}: {topic['channel_count']} channels, {topic['video_count']} videos")

    print(f"\n  Quota used: {result['quota_status']['used']}/{result['quota_status']['limit']}")
