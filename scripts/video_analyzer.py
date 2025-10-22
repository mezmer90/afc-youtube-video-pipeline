"""
Video Analyzer with Claude AI

Analyzes trending videos to:
1. Detect emerging topics (2-3+ channels covering same topic)
2. Calculate copyability score (how easy to replicate)
3. Categorize videos (Quick Wins, Emerging Topics, Breakouts)
"""

import sys
import io
import json
import requests
from pathlib import Path
from typing import List, Dict, Any, Optional
from collections import defaultdict
from scripts.utils import load_prompt_template

# Force UTF-8 encoding for console output (fixes Windows emoji issues)
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    except:
        pass  # If this fails, we'll handle encoding errors individually


class VideoAnalyzer:
    """
    Claude AI-powered video analysis for trend detection and copyability scoring.
    """

    def __init__(self, workspace_id: str = "default"):
        self.workspace_id = workspace_id
        self.workspace_path = Path(f"workspaces/{workspace_id}")

        # Load OpenRouter config
        config_file = self.workspace_path / "config" / "openrouter-config.json"

        if config_file.exists():
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                self.api_key = config.get('api_key', '')
                self.model = config.get('model', 'anthropic/claude-sonnet-4.5')
        else:
            self.api_key = ''
            self.model = 'anthropic/claude-sonnet-4.5'

        self.api_url = "https://openrouter.ai/api/v1/chat/completions"

    def analyze_videos(
        self,
        videos: List[Dict],
        focus: str = "quick_wins",
        user_preferences: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Analyze videos using Claude AI.

        Args:
            videos: List of video dictionaries from YouTube
            focus: "quick_wins" or "balanced"

        Returns:
            Analysis result with categorized videos
        """

        if not self.api_key:
            # Fallback to rule-based analysis if no API key
            return self._rule_based_analysis(videos, focus)

        # Pre-filter: Remove obvious non-English videos
        try:
            videos = self._filter_non_english_videos(videos)
        except (UnicodeEncodeError, UnicodeDecodeError) as e:
            print("[WARNING] Encoding error during language filtering, continuing anyway...")

        # Prepare video data for Claude
        video_summaries = self._prepare_video_summaries(videos)

        # Create analysis prompt
        prompt = self._create_analysis_prompt(video_summaries, focus, user_preferences)

        # Call Claude API
        try:
            response = requests.post(
                self.api_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": self.model,
                    "messages": [
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    "max_tokens": 4000,
                    "temperature": 0.3  # Lower for analytical tasks
                },
                timeout=60
            )

            response.raise_for_status()
            result = response.json()

            # Parse Claude's analysis
            analysis_text = result['choices'][0]['message']['content']
            analysis = self._parse_claude_analysis(analysis_text, videos)

            return analysis

        except Exception as e:
            # Safely print error (avoid encoding issues with special characters)
            try:
                error_msg = str(e).encode('ascii', 'ignore').decode('ascii')
                print(f"[WARNING] Claude API failed: {error_msg}. Using rule-based analysis.")
            except:
                print("[WARNING] Claude API failed (error message unreadable). Using rule-based analysis.")
            return self._rule_based_analysis(videos, focus)

    def _prepare_video_summaries(self, videos: List[Dict]) -> List[Dict]:
        """Prepare concise video summaries for Claude."""
        summaries = []

        for video in videos[:1000]:  # Max 1000 videos
            summaries.append({
                'video_id': video['video_id'],
                'title': video['title'],
                'channel': video['channel_title'],
                'subs': int(video.get('subscriber_count', 0)),
                'views': int(video.get('view_count', 0)),
                'engagement_rate': video.get('engagement_rate', 0),
                'velocity': video.get('velocity_score', 0),
                'hours_old': video.get('hours_since_publish', 0),
                'source': video.get('source', 'unknown')
            })

        return summaries

    def _filter_non_english_videos(self, videos: List[Dict]) -> List[Dict]:
        """
        Filter out obvious non-English videos based on title/description.
        Uses simple heuristics to detect non-Latin scripts and common non-English patterns.
        """
        filtered = []

        for video in videos:
            title = video.get('title', '')

            # Check for non-Latin scripts (Chinese, Japanese, Korean, Arabic, etc.)
            has_non_latin = any(ord(char) > 0x0370 for char in title if not char.isascii())

            # Common non-English indicators in titles
            non_english_tags = ['#indonesia', '#bahasa', '#hindi', '#español', '#português',
                               '#français', '#deutsch', '#日本', '#中文', '#한국', '#العربية']
            has_non_english_tag = any(tag.lower() in title.lower() for tag in non_english_tags)

            # If video looks English (or unclear), keep it
            if not has_non_latin and not has_non_english_tag:
                filtered.append(video)
            else:
                # Safely print non-English titles (avoid encoding errors)
                try:
                    safe_title = title[:60].encode('ascii', 'ignore').decode('ascii')
                    print(f"[Filtered non-English] {safe_title}...")
                except:
                    pass  # Skip printing if encoding fails

        try:
            print(f"[Language Filter] Kept {len(filtered)}/{len(videos)} videos (removed {len(videos)-len(filtered)} non-English)")
        except:
            pass  # Skip printing if encoding fails

        return filtered

    def _create_analysis_prompt(self, video_summaries: List[Dict], focus: str, user_preferences: Optional[Dict[str, str]] = None) -> str:
        """Create analysis prompt for Claude."""

        # Build user context section
        user_context = ""
        if user_preferences:
            core_topics = user_preferences.get('core_topics', '')
            content_style = user_preferences.get('content_style', 'any')
            audience_level = user_preferences.get('audience_level', 'any')
            things_i_like_to_make = user_preferences.get('things_i_like_to_make', '')

            if core_topics or content_style != 'any' or audience_level != 'any' or things_i_like_to_make:
                user_context = f"""
USER'S PROFILE - "THINGS I LIKE TO MAKE":
{things_i_like_to_make if things_i_like_to_make else f'Core Topics: {core_topics or "Open to discovering new topics"}'}

PRODUCTION STYLE:
- Screen recording videos (tutorials, walkthroughs, demos)
- Presentation-style content (slides + screen share)
- Face-to-camera videos showing things on screen
- Simple, fast production - NO high-production studio content
- High quality but time-efficient (2-6 hours max per video)
- Educational and useful content - NOT pure entertainment

PREFERENCES:
- Preferred Content Style: {content_style}
- Target Audience Level: {audience_level}
- Language: English ONLY
- Format: Educational, practical, actionable

CRITICAL FILTERING RULES - You MUST exclude:
1. [X] Non-English videos (any foreign language content)
2. [X] Pure entertainment content (vlogs, reaction videos, comedy sketches, pranks)
3. [X] High-production studio content (professional sets, complex editing, cinematic)
4. [X] Videos requiring specialized equipment or locations
5. [X] Content COMPLETELY unrelated to the keyword topics (e.g., cooking, gaming, sports, fashion)

IMPORTANT - What to INCLUDE even if slightly tangential:
[OK] AI news and breaking developments (OpenAI lawsuits, new AI tool launches, industry updates)
[OK] New tools/platforms in the marketing/AI space (even if not explicitly listed)
[OK] Trending topics that can be adapted to your niche (e.g., "viral AI trend" -> "how marketers can use this")
[OK] Adjacent topics that your audience cares about (productivity, business growth, tech news for entrepreneurs)

The rule is: "Could I adapt this topic to serve my marketing agency audience?" If yes, include it.

CRITICAL TASK: Filter these videos through the lens of "things I like to make". Only return videos that:
1. Match topics I'm genuinely interested in creating content about (see keyword list above)
2. Can be replicated with screen recording, presentation, or simple face-to-camera setup
3. Are in ENGLISH language only
4. Are educational/useful, NOT entertainment
5. Are EASY TO REPLICATE (high copyability score 7+)
6. Require minimal production time (simple format, no complex editing)
7. Will actually help me win - get views, grow my channel

Think like a strategic content creator: "Would I actually make this video with my screen recording setup? Would it perform well for ME?"
"""

        prompt = load_prompt_template('video_analysis_prompt', {
            'VIDEO_COUNT': str(len(video_summaries)),
            'FOCUS': focus.replace('_', ' '),
            'USER_CONTEXT': user_context,
            'VIDEO_DATA_JSON': json.dumps(video_summaries[:100], indent=2)
        })

        return prompt

    def _parse_claude_analysis(self, analysis_text: str, videos: List[Dict]) -> Dict:
        """Parse Claude's JSON response and enrich with full video data."""

        try:
            # Extract JSON from response
            if "```json" in analysis_text:
                json_start = analysis_text.find("```json") + 7
                json_end = analysis_text.find("```", json_start)
                json_str = analysis_text[json_start:json_end].strip()
            else:
                json_str = analysis_text

            analysis = json.loads(json_str)

            # Create video lookup
            video_map = {v['video_id']: v for v in videos}

            # Enrich categories with full video data
            for category in ['quick_wins', 'breakouts']:
                if category in analysis:
                    for item in analysis[category]:
                        vid = item.get('video_id')
                        if vid and vid in video_map:
                            item['video_data'] = video_map[vid]

            # Enrich emerging topics
            if 'emerging_topics' in analysis:
                for topic in analysis['emerging_topics']:
                    topic['videos'] = [
                        video_map[vid] for vid in topic.get('video_ids', [])
                        if vid in video_map
                    ]

            # Enrich filtered_out videos
            if 'filtered_out' in analysis:
                for item in analysis['filtered_out']:
                    vid = item.get('video_id')
                    if vid and vid in video_map:
                        item['video_data'] = video_map[vid]

            return {
                'success': True,
                'analysis': analysis,
                'analyzed_count': len(videos),
                'filtered_count': len(analysis.get('filtered_out', []))
            }

        except Exception as e:
            # Safely print error (avoid encoding issues)
            try:
                error_msg = str(e).encode('ascii', 'ignore').decode('ascii')
                print(f"[ERROR] Failed to parse Claude analysis: {error_msg}")
            except:
                print("[ERROR] Failed to parse Claude analysis (error message unreadable)")
            return self._rule_based_analysis(videos, 'quick_wins')

    def _rule_based_analysis(self, videos: List[Dict], focus: str) -> Dict:
        """Fallback rule-based analysis if Claude API unavailable."""

        print("[Analyzer] Using rule-based analysis (no Claude API)")

        # Detect emerging topics (simple keyword matching)
        topic_groups = defaultdict(list)

        for video in videos:
            title_lower = video['title'].lower()
            words = [w for w in title_lower.split() if len(w) > 4]

            for word in words[:3]:
                topic_groups[word].append(video)

        # Find emerging topics (2+ channels)
        emerging_topics = []
        for topic, topic_videos in topic_groups.items():
            unique_channels = len(set(v['channel_id'] for v in topic_videos))
            if unique_channels >= 2 and len(topic_videos) >= 2:
                emerging_topics.append({
                    'topic': topic,
                    'channel_count': unique_channels,
                    'video_count': len(topic_videos),
                    'videos': topic_videos[:3]
                })

        # Quick wins (high engagement, simple format signals)
        quick_wins = []
        for video in videos:
            # Simple copyability heuristics
            title = video['title'].lower()
            simple_formats = ['how to', 'tutorial', 'guide', 'tips', 'vs', 'review', 'best']
            copyability = sum(3 for fmt in simple_formats if fmt in title)
            copyability = min(copyability, 10)

            if copyability >= 6 and int(video.get('view_count', 0)) > 20000:
                quick_wins.append({
                    'video_id': video['video_id'],
                    'copyability_score': copyability,
                    'video_data': video,
                    'why_easy': 'Simple format pattern detected',
                    'estimated_views': '20k-100k',
                    'production_time': '2-6 hours'
                })

        # Small breakouts
        breakouts = []
        for video in videos:
            subs = int(video.get('subscriber_count', 0))
            views = int(video.get('view_count', 0))

            if subs < 100000 and views > 50000:
                breakouts.append({
                    'video_id': video['video_id'],
                    'subs': subs,
                    'views': views,
                    'video_data': video,
                    'opportunity': f"Small channel ({subs:,} subs) got {views:,} views"
                })

        # Sort and limit
        quick_wins.sort(key=lambda x: x['copyability_score'], reverse=True)
        breakouts.sort(key=lambda x: x['views'], reverse=True)
        emerging_topics.sort(key=lambda x: x['channel_count'], reverse=True)

        return {
            'success': True,
            'analysis': {
                'emerging_topics': emerging_topics[:10],
                'quick_wins': quick_wins[:20],
                'breakouts': breakouts[:20]
            },
            'analyzed_count': len(videos),
            'method': 'rule_based'
        }


# Testing
if __name__ == "__main__":
    print("Video Analyzer - Test")

    analyzer = VideoAnalyzer()

    # Mock video data
    test_videos = [
        {
            'video_id': 'test1',
            'title': 'How to Use AI Tools for Marketing',
            'channel_title': 'Channel A',
            'channel_id': 'ch1',
            'subscriber_count': '50000',
            'view_count': '100000',
            'engagement_rate': 0.05,
            'velocity_score': 2000
        },
        {
            'video_id': 'test2',
            'title': 'AI Tools Tutorial - Complete Guide',
            'channel_title': 'Channel B',
            'channel_id': 'ch2',
            'subscriber_count': '30000',
            'view_count': '80000',
            'engagement_rate': 0.04,
            'velocity_score': 1500
        }
    ]

    result = analyzer.analyze_videos(test_videos, focus="quick_wins")

    print(json.dumps(result, indent=2))
