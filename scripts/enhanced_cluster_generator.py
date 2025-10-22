"""
Enhanced Cluster Generator with YouTube Integration

Adds YouTube video title/tag extraction to keyword clustering workflow.
- Fetches top 50 videos per keyword (10k+ views, last 1 year)
- Extracts and deduplicates titles
- Combines with AI web research for clustering
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional
import time

from scripts.youtube_client import YouTubeClient, YouTubeAPIError, QuotaExceededError
from scripts.perplexity_client import PerplexityClient
from scripts.claude_client import ClaudeClient
from scripts.utils import load_prompt_template


class EnhancedClusterGenerator:
    """
    Enhanced cluster generator with YouTube video data integration.

    Workflow:
    1. User provides up to 20 keywords
    2. Fetch top 50 YouTube videos per keyword (10k+ views, last 1 year)
    3. Extract titles and tags
    4. Deduplicate titles
    5. Run AI research (web search) in parallel
    6. Combine YouTube titles + AI research → Clustering prompt
    7. Return validated clusters
    """

    def __init__(self, workspace_id: str = "default"):
        self.workspace_id = workspace_id
        self.workspace_path = Path(f"workspaces/{workspace_id}")
        self.youtube_client = YouTubeClient(workspace_id=workspace_id, require_api_key=False)
        self.perplexity_client = PerplexityClient(workspace_id=workspace_id)
        self.claude_client = ClaudeClient(workspace_id=workspace_id)

        # Ensure directories exist
        self.workspace_path.mkdir(parents=True, exist_ok=True)

    def generate_clusters_from_keywords(
        self,
        keywords: List[str],
        custom_instructions: Optional[str] = None,
        progress_callback: Optional[callable] = None,
        youtube_keywords: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Main entry point for enhanced clustering.

        Args:
            keywords: List of seed keywords (max 20)
            custom_instructions: Optional user instructions
            progress_callback: Optional callback(step, message) for progress updates
            youtube_keywords: Optional list of keywords to use for YouTube search (max 5)
                            If not provided, uses first 5 from keywords list

        Returns:
            {
                'success': bool,
                'clusters': List[cluster_objects],
                'youtube_data': {
                    'total_videos_found': int,
                    'unique_titles': int,
                    'quota_used': int
                },
                'errors': List[str]
            }
        """

        errors = []

        # Validate keyword count
        if len(keywords) > 20:
            return {
                'success': False,
                'error': f'Maximum 20 keywords allowed. You provided {len(keywords)}.',
                'clusters': [],
                'youtube_data': {},
                'errors': []
            }

        if len(keywords) == 0:
            return {
                'success': False,
                'error': 'At least 1 keyword required.',
                'clusters': [],
                'youtube_data': {},
                'errors': []
            }

        self._log_progress(progress_callback, 0, "Starting enhanced clustering workflow")

        # Determine which keywords to use for YouTube search (max 5 to save quota)
        if youtube_keywords:
            # User selected specific keywords
            yt_keywords = youtube_keywords[:5]  # Ensure max 5
        else:
            # Use first 5 keywords by default
            yt_keywords = keywords[:5]

        self._log_progress(
            progress_callback,
            5,
            f"Using {len(yt_keywords)} keywords for YouTube search (quota-saving mode)"
        )

        # Step 1: Fetch YouTube data (async preparable)
        self._log_progress(progress_callback, 10, f"Fetching YouTube data for {len(yt_keywords)} keywords...")
        youtube_result = self._fetch_youtube_data(yt_keywords)

        if not youtube_result['success']:
            errors.append(f"YouTube fetch failed: {youtube_result.get('error', 'Unknown error')}")
            # Continue with empty YouTube data
            youtube_titles = []
            youtube_tags = []
            youtube_data_summary = {'error': youtube_result.get('error')}
        else:
            youtube_titles = youtube_result['unique_titles']
            youtube_tags = youtube_result['unique_tags']
            youtube_data_summary = {
                'total_videos_found': youtube_result['total_videos_found'],
                'unique_titles': len(youtube_titles),
                'unique_tags': len(youtube_tags),
                'quota_used': youtube_result['quota_used']
            }

        self._log_progress(
            progress_callback,
            40,
            f"YouTube data collected: {len(youtube_titles)} unique video titles"
        )

        # Step 2: AI Research via Perplexity
        self._log_progress(progress_callback, 50, "Running AI keyword research via Perplexity...")
        ai_research_keywords = self._run_ai_research(keywords, progress_callback)

        self._log_progress(progress_callback, 70, "Generating clusters from combined data...")

        # Step 3: Combine YouTube data + AI research → Clustering
        clusters = self._generate_clusters_with_youtube_data(
            seed_keywords=keywords,
            youtube_titles=youtube_titles,
            youtube_tags=youtube_tags,
            ai_research_keywords=ai_research_keywords,
            custom_instructions=custom_instructions
        )

        self._log_progress(progress_callback, 90, f"Validating {len(clusters)} clusters...")

        # Step 4: Validate clusters
        validated_clusters = self._validate_clusters(clusters)

        # Step 5: Save to storage
        self._log_progress(progress_callback, 95, "Saving clusters...")
        save_success = self._save_clusters(validated_clusters)

        self._log_progress(progress_callback, 100, f"Complete! Generated {len(validated_clusters)} clusters")

        return {
            'success': save_success,
            'clusters': validated_clusters,
            'youtube_data': youtube_data_summary,
            'errors': errors if errors else []
        }

    def _fetch_youtube_data(self, keywords: List[str]) -> Dict[str, Any]:
        """
        Fetch YouTube video data for all keywords.

        Args:
            keywords: List of search keywords

        Returns:
            {
                'success': bool,
                'total_videos_found': int,
                'unique_titles': List[str],
                'unique_tags': List[str],
                'quota_used': int,
                'error': str (if failed)
            }
        """

        if not self.youtube_client.youtube:
            return {
                'success': False,
                'error': 'YouTube API not configured',
                'unique_titles': [],
                'unique_tags': [],
                'total_videos_found': 0,
                'quota_used': 0
            }

        all_titles = []
        all_tags = []
        total_videos = 0
        quota_before = self.youtube_client.quota_used

        # Calculate date 6 months ago
        six_months_ago = datetime.utcnow() - timedelta(days=180)
        published_after = six_months_ago.strftime("%Y-%m-%dT%H:%M:%SZ")

        print(f"\n[YouTube] 🎬 Starting YouTube data fetch for {len(keywords)} keywords...")
        print(f"[YouTube] 📅 Timeframe: Last 6 months (since {six_months_ago.strftime('%Y-%m-%d')})")
        print(f"[YouTube] 🎯 Filters: 10k+ views, ordered by view count, max 50 per keyword\n")

        try:
            for idx, keyword in enumerate(keywords, 1):
                try:
                    print(f"[YouTube] 📹 [{idx}/{len(keywords)}] Fetching videos for: '{keyword}'")

                    # Fetch top 50 videos for this keyword
                    videos = self.youtube_client.search_videos(
                        query=keyword,
                        max_results=50,
                        published_after=published_after,
                        order="viewCount",
                        min_views=10000
                    )

                    total_videos += len(videos)
                    print(f"[YouTube] ✅ [{idx}/{len(keywords)}] Found {len(videos)} videos for '{keyword}' (Total so far: {total_videos})")

                    # Extract titles and tags
                    for video in videos:
                        title = video.get('title', '').strip()
                        if title:
                            all_titles.append(title)

                        tags = video.get('tags', [])
                        if tags:
                            all_tags.extend(tags)

                    # Small delay to respect rate limits
                    time.sleep(0.1)

                except QuotaExceededError as e:
                    print(f"[YouTube] ❌ QUOTA EXCEEDED at keyword {idx}/{len(keywords)}: {str(e)}")
                    return {
                        'success': False,
                        'error': f'YouTube API quota exceeded: {str(e)}',
                        'unique_titles': list(set(all_titles)),
                        'unique_tags': list(set(all_tags)),
                        'total_videos_found': total_videos,
                        'quota_used': self.youtube_client.quota_used - quota_before
                    }

                except YouTubeAPIError as e:
                    # Log error but continue with other keywords
                    print(f"[YouTube] ⚠️  [{idx}/{len(keywords)}] API error for '{keyword}': {e}")
                    print(f"[YouTube] ⏭️  Continuing with next keyword...")
                    continue

            # Deduplicate titles and tags
            unique_titles = list(set(all_titles))
            unique_tags = list(set(all_tags))

            quota_used = self.youtube_client.quota_used - quota_before

            print(f"\n[YouTube] 🎉 Completed YouTube data fetch!")
            print(f"[YouTube] 📊 Total videos found: {total_videos}")
            print(f"[YouTube] 📝 Unique titles extracted: {len(unique_titles)}")
            print(f"[YouTube] 🏷️  Unique tags extracted: {len(unique_tags)}")
            print(f"[YouTube] 💰 Quota used: {quota_used} units\n")

            return {
                'success': True,
                'total_videos_found': total_videos,
                'unique_titles': unique_titles,
                'unique_tags': unique_tags,
                'quota_used': quota_used
            }

        except Exception as e:
            return {
                'success': False,
                'error': f'Unexpected error: {str(e)}',
                'unique_titles': list(set(all_titles)),
                'unique_tags': list(set(all_tags)),
                'total_videos_found': total_videos,
                'quota_used': self.youtube_client.quota_used - quota_before
            }

    def _run_ai_research(self, keywords: List[str], progress_callback: Optional[callable] = None) -> List[Dict[str, Any]]:
        """
        Run AI research using Perplexity to discover keyword variations and search insights.

        Args:
            keywords: List of seed keywords to research
            progress_callback: Optional progress callback

        Returns:
            List of researched keyword objects with metadata
        """
        researched = []

        print(f"\n[Perplexity] 🔍 Starting AI keyword research for {len(keywords)} keywords...")
        print(f"[Perplexity] 🎯 Goal: Discover keyword variations and search intent\n")

        for i, keyword in enumerate(keywords):
            # Progress update
            if progress_callback:
                progress = 50 + int((i / len(keywords)) * 15)  # 50-65%
                progress_callback(progress, f"Researching keyword {i+1}/{len(keywords)}: {keyword}")

            print(f"[Perplexity] 📝 [{i+1}/{len(keywords)}] Researching: '{keyword}'")

            # Create research query for Perplexity
            query = f"""For the keyword "{keyword}", provide:
1. Top 5 related keyword variations that people actually search for
2. Search intent category (tutorial, comparison, review, informational)
3. Related subtopics or angles

Focus on keywords that would work well for YouTube video content.
Keep response concise - just list the keywords and brief classification."""

            # Call Perplexity
            result = self.perplexity_client.search(query, max_tokens=800)

            if result['success']:
                print(f"[Perplexity] ✅ [{i+1}/{len(keywords)}] Research completed for '{keyword}'")
                content = result['content']

                # Add the base keyword
                researched.append({
                    'keyword': keyword,
                    'search_intent': 'core',
                    'relevance_score': 10,
                    'reason': f'Seed keyword',
                    'source': 'user_input'
                })

                # Parse Perplexity response for additional keywords
                # Simple extraction: look for lines that seem like keyword suggestions
                lines = content.split('\n')
                for line in lines:
                    line = line.strip()
                    # Skip empty lines and headers
                    if not line or len(line) < 3:
                        continue

                    # Extract potential keywords (remove numbering, bullets, etc.)
                    cleaned = line.lstrip('0123456789.-•* ').strip()

                    # Look for lines that contain the base keyword or are short phrases
                    if (keyword.lower() in cleaned.lower() or len(cleaned.split()) <= 5) and len(cleaned) >= 3:
                        # Determine intent from content
                        intent = 'informational'
                        if 'tutorial' in cleaned.lower() or 'how to' in cleaned.lower():
                            intent = 'tutorial'
                        elif 'vs' in cleaned.lower() or 'comparison' in cleaned.lower() or 'best' in cleaned.lower():
                            intent = 'comparison'
                        elif 'review' in cleaned.lower():
                            intent = 'review'

                        researched.append({
                            'keyword': cleaned,
                            'search_intent': intent,
                            'relevance_score': 8,
                            'reason': f'Discovered via Perplexity for "{keyword}"',
                            'source': 'perplexity'
                        })

            else:
                # If Perplexity fails, add basic variations
                print(f"[Perplexity] ❌ [{i+1}/{len(keywords)}] Failed for '{keyword}': {result.get('error')}")
                print(f"[Perplexity] ⏭️  Adding seed keyword only and continuing...")
                researched.append({
                    'keyword': keyword,
                    'search_intent': 'core',
                    'relevance_score': 10,
                    'reason': 'Seed keyword',
                    'source': 'user_input'
                })

            # Small delay between requests
            time.sleep(0.5)

        print(f"\n[Perplexity] 🎉 Completed AI research!")
        print(f"[Perplexity] 📊 Total keywords discovered: {len(researched)}\n")

        return researched

    def _generate_clusters_with_youtube_data(
        self,
        seed_keywords: List[str],
        youtube_titles: List[str],
        youtube_tags: List[str],
        ai_research_keywords: List[Dict[str, Any]],
        custom_instructions: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Generate clusters using Claude with combined YouTube data + AI research.

        Args:
            seed_keywords: Original user keywords
            youtube_titles: Unique video titles from YouTube
            youtube_tags: Unique tags from YouTube videos
            ai_research_keywords: Keywords discovered via Perplexity
            custom_instructions: Optional user instructions

        Returns:
            List of cluster objects
        """

        # Prepare data for injection
        seed_keywords_str = "\n".join([f"- {kw}" for kw in seed_keywords])

        # Sample YouTube titles (max 100 to avoid token limits)
        youtube_titles_str = "\n".join([f"- {title}" for title in youtube_titles[:100]])
        if not youtube_titles_str:
            youtube_titles_str = "(No YouTube video data available)"

        # Sample YouTube tags (max 50)
        youtube_tags_str = ", ".join(youtube_tags[:50])
        if not youtube_tags_str:
            youtube_tags_str = "(No tags available)"

        # Format AI research keywords
        ai_keywords_str = "\n".join([
            f"- {kw['keyword']} (intent: {kw['search_intent']}, score: {kw['relevance_score']})"
            for kw in ai_research_keywords[:50]
        ])
        if not ai_keywords_str:
            ai_keywords_str = "(No AI research data available)"

        # Custom instructions
        custom_str = custom_instructions if custom_instructions else "No additional instructions provided."

        # Load prompt template and inject data
        final_prompt = load_prompt_template('enhanced_cluster_generation_prompt', {
            'SEED_KEYWORDS': seed_keywords_str,
            'YOUTUBE_TITLES': youtube_titles_str,
            'YOUTUBE_TAGS': youtube_tags_str,
            'AI_RESEARCH_KEYWORDS': ai_keywords_str,
            'CUSTOM_INSTRUCTIONS': custom_str
        })

        # Call Claude API
        print(f"\n[Claude] 🤖 Preparing to call Claude Sonnet 4.5...")
        print(f"[Claude] 📊 Data summary:")
        print(f"[Claude]   - Seed keywords: {len(seed_keywords)}")
        print(f"[Claude]   - YouTube titles: {len(youtube_titles[:100])} (using top 100)")
        print(f"[Claude]   - YouTube tags: {len(youtube_tags[:50])} (using top 50)")
        print(f"[Claude]   - AI research keywords: {len(ai_research_keywords[:50])} (using top 50)")
        print(f"[Claude] ⏳ Calling API (this may take 30-60 seconds)...\n")

        result = self.claude_client.generate(
            prompt=final_prompt,
            max_tokens=4000,
            temperature=0.7,
            response_format="json"
        )

        if result['success'] and result['parsed_json']:
            clusters = result['parsed_json']

            # Validate it's a list
            if not isinstance(clusters, list):
                print(f"[Claude] ❌ Invalid response format (expected list, got {type(clusters).__name__})")
                print(f"[Claude] ⏭️  Falling back to basic clustering...")
                return self._fallback_clustering(seed_keywords, youtube_titles)

            print(f"\n[Claude] ✅ SUCCESS! Generated {len(clusters)} semantic clusters")
            print(f"[Claude] 💰 API Cost: ${result['usage']['total_cost']}")
            print(f"[Claude] 📝 Tokens used: {result['usage']['input_tokens']} input + {result['usage']['output_tokens']} output\n")

            return clusters

        else:
            print(f"\n[Claude] ❌ API call failed: {result.get('error')}")
            print(f"[Claude] ⏭️  Falling back to basic clustering...")
            return self._fallback_clustering(seed_keywords, youtube_titles)

    def _fallback_clustering(self, seed_keywords: List[str], youtube_titles: List[str]) -> List[Dict[str, Any]]:
        """
        Fallback clustering method when AI is unavailable.

        Creates basic clusters from seed keywords.
        """
        print("[Cluster Generator] Using fallback clustering (AI unavailable)")

        clusters = []

        for keyword in seed_keywords:
            # Find related YouTube titles
            related_titles = [
                title for title in youtube_titles
                if keyword.lower() in title.lower()
            ][:10]

            cluster = {
                'cluster_name': f'{keyword.title()} Complete Guide',
                'video_topic': f'Everything About {keyword.title()}',
                'keywords': [
                    keyword,
                    f'{keyword} tutorial',
                    f'{keyword} guide',
                    f'{keyword} tips',
                    f'how to use {keyword}'
                ],
                'priority': 'HIGH' if len(related_titles) > 20 else 'MEDIUM',
                'video_type': 'tutorial',
                'estimated_videos': min(len(related_titles) // 10 + 1, 5),
                'rationale': f'Fallback cluster based on {len(related_titles)} related YouTube videos.',
                'youtube_insights': {
                    'related_video_count': len(related_titles),
                    'sample_titles': related_titles[:3],
                    'trending_angle': 'N/A (fallback mode)'
                }
            }

            clusters.append(cluster)

        return clusters

    def _validate_clusters(self, clusters: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Validate and enrich cluster objects.

        Ensures all required fields are present and adds defaults.
        """
        validated = []

        for cluster in clusters:
            # Must have cluster_name
            if not cluster.get('cluster_name'):
                continue

            # Must have at least 2 keywords
            keywords = cluster.get('keywords', [])
            if len(keywords) < 2:
                continue

            # Add defaults for missing fields
            cluster.setdefault('video_topic', cluster['cluster_name'])

            priority = cluster.get('priority', 'MEDIUM').upper()
            if priority not in ['HIGH', 'MEDIUM', 'LOW']:
                priority = 'MEDIUM'
            cluster['priority'] = priority

            video_type = cluster.get('video_type', 'tutorial').lower()
            if video_type not in ['tutorial', 'comparison', 'review', 'guide', 'overview']:
                video_type = 'tutorial'
            cluster['video_type'] = video_type

            cluster.setdefault('estimated_videos', min(len(keywords), 5))
            cluster.setdefault('rationale', 'Clustered by semantic similarity')
            cluster.setdefault('hidden', False)
            cluster.setdefault('created_at', datetime.utcnow().isoformat() + 'Z')

            # Generate ID if missing
            if not cluster.get('id'):
                name_slug = cluster['cluster_name'].lower().replace(' ', '-')[:30]
                timestamp = str(int(time.time()))[-6:]
                cluster['id'] = f'{name_slug}-{timestamp}'

            validated.append(cluster)

        return validated

    def _save_clusters(self, clusters: List[Dict[str, Any]]) -> bool:
        """
        Save clusters to workspace storage.

        Appends to existing clusters.json file.
        """
        try:
            clusters_file = self.workspace_path / "clusters.json"

            # Load existing clusters
            if clusters_file.exists():
                with open(clusters_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    existing_clusters = data.get('clusters', [])
            else:
                existing_clusters = []

            # Append new clusters
            all_clusters = existing_clusters + clusters

            # Save back
            with open(clusters_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'version': '1.0',
                    'clusters': all_clusters
                }, f, indent=2, ensure_ascii=False)

            return True

        except Exception as e:
            print(f"Error saving clusters: {e}")
            return False

    def save_clusters(self, clusters: List[Dict[str, Any]]) -> bool:
        """
        Public method to save clusters (for API compatibility).
        Wraps the private _save_clusters method.
        """
        return self._save_clusters(clusters)

    def get_all_clusters(self, include_hidden: bool = False) -> List[Dict[str, Any]]:
        """Get all clusters from storage."""
        try:
            clusters_file = self.workspace_path / "clusters.json"

            if not clusters_file.exists():
                return []

            with open(clusters_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                clusters = data.get('clusters', [])

            if not include_hidden:
                clusters = [c for c in clusters if not c.get('hidden', False)]

            return clusters

        except Exception as e:
            print(f"Error loading clusters: {e}")
            return []

    def _log_progress(self, callback: Optional[callable], progress: int, message: str):
        """Helper to log progress if callback provided."""
        if callback:
            callback(progress, message)
        else:
            print(f"[{progress}%] {message}")


# For backward compatibility / testing
if __name__ == "__main__":
    print("=" * 60)
    print("Enhanced Cluster Generator - Test Run")
    print("=" * 60)

    generator = EnhancedClusterGenerator()

    test_keywords = ["ai video tools", "productivity apps", "marketing automation"]

    print(f"\nTesting with keywords: {test_keywords}")
    print("\nRunning enhanced clustering workflow...")

    result = generator.generate_clusters_from_keywords(test_keywords)

    print("\n" + "=" * 60)
    print("RESULT:")
    print("=" * 60)
    print(json.dumps(result, indent=2))
