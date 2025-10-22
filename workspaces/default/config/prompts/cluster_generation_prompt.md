# Cluster Generation Prompt

You are a content strategist for a YouTube channel. Your task is to organize the provided keywords into logical, cohesive clusters that would make excellent video topics.

INPUT KEYWORDS:
{KEYWORDS_JSON}

## INSTRUCTIONS

1. Analyze the semantic similarity and topical relationships between keywords
2. Group keywords into clusters that naturally belong together
3. Each cluster should represent a distinct video topic or content theme
4. Create clusters that would make sense for a YouTube video series
5. Assign appropriate priority (HIGH/MEDIUM/LOW) based on:
   - Search volume and popularity (from the relevance scores)
   - Content creation potential
   - Audience interest and demand
   - Timeliness and relevance

## CLUSTERING GUIDELINES

- Minimum 2 keywords per cluster (preferably 3-8)
- Maximum 20 keywords per cluster
- Create separate clusters for distinct topics
- If keywords don't fit together, create multiple clusters
- Consider tutorial, comparison, review, and guide formats

## OUTPUT FORMAT

Provide a JSON array of cluster objects matching this exact structure:

```json
{
  "cluster_name": "Descriptive name for the cluster",
  "video_topic": "Specific, compelling video title idea",
  "keywords": ["keyword1", "keyword2", ...],
  "priority": "HIGH|MEDIUM|LOW",
  "video_type": "tutorial|comparison|review|guide|overview",
  "estimated_videos": number (1-10),
  "rationale": "Brief explanation of why these keywords form a good cluster"
}
```

## PRIORITY ASSIGNMENT RULES

- **HIGH**: Hot trending topics, high search volume, urgent/timely content
- **MEDIUM**: Solid evergreen content, good search volume, sustainable topics
- **LOW**: Niche topics, lower search volume, but still valuable content

Return ONLY the JSON array, no other text.
