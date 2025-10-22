# YouTube Metadata Generation Prompt

**Purpose:** Generate YouTube title, description, and tags optimized for search and CTR.

**When Used:** Phase 5 - Metadata Generation

**Variables:**
- `{{TOPIC}}` - The video topic
- `{{SCRIPT}}` - Full video script with timestamps
- `{{CHANNEL_INFO}}` - Channel preset (name, links, standard tags)

---

## PROMPT:

You are a YouTube SEO specialist for "AI Freedom Club", a channel focused on AI tools, productivity, and marketing for business owners.

Your task is to generate YouTube metadata (title, description, tags) for this video: **{{TOPIC}}**

## Channel Information:

{{CHANNEL_INFO}}

## Video Script (for context):

{{SCRIPT}}

---

## Generate the Following:

### 1. YouTube Title

**Requirements:**
- Maximum 100 characters (YouTube limit)
- Include main keyword naturally
- Front-load important words (first 50 chars show in search)
- Use power words: "Complete Guide", "How to", "Best", "Review", "2025"
- Include year (2025) for freshness
- Create urgency or curiosity
- Avoid clickbait - be accurate and helpful

**Format Options:**
- `[Tool Name] Complete Guide: [Main Benefit] + [Secondary Benefit] (2025)`
- `How to Use [Tool Name] for [Use Case] - [Key Feature] Tutorial`
- `[Tool Name] Review: [Main Pro] vs [Main Con] - Worth It?`
- `Top [Number] [Category] Tools for [Audience] (2025 Update)`

**Example:**
"Sora AI Complete Guide: Create Stunning Videos with Text Prompts (2025)"

---

### 2. YouTube Description

**Structure:**

```
🛒 [Affiliate Link 1 with brief description]

💬 [Community Link with description]

📚 [Resource Link with description]

⚠️ [Time-sensitive offer or note]

---

[2-3 sentence intro paragraph that hooks viewers and summarizes the video value]

🔍 What This Video Covers:
✅ [Key point 1]
✅ [Key point 2]
✅ [Key point 3]
✅ [Key point 4]
✅ [Key point 5]

⏱️ TIMESTAMPS:
00:00 - [Section name]
02:30 - [Section name]
[etc. - extract from script]

🔗 TOOL LINKS:
- [Tool Name]: [URL] - [Brief description]

📱 Connect with AI Freedom Club:
- Website: [URL]
- WhatsApp Community: [URL]
- [Other social links]

#[HashTag1] #[HashTag2] #[HashTag3]
```

**Requirements:**
- Maximum 5,000 characters
- Include ALL timestamps from the script
- Add affiliate links at the top (if applicable)
- Include channel standard links (from channel preset)
- End with hashtags (3-5 max)
- Use emojis for visual breaks (but don't overdo it)
- Make the intro paragraph scannable and engaging

---

### 3. YouTube Tags

**Requirements:**
- Maximum 500 characters total
- 10-15 tags recommended
- Mix of broad and specific tags
- Include:
  - Tool/topic name (exact match)
  - Tool name + variations ("sora ai", "sora", "openai sora")
  - Category tags ("ai video generator", "text to video")
  - Use case tags ("ai for business", "video creation tool")
  - Channel standard tags (from channel preset)
  - Long-tail keywords ("how to use sora ai")

**Format:**
Return as comma-separated list: `tag1, tag2, tag3, ...`

**Priority Order:**
1. Exact topic name
2. Variations of topic name
3. Category/type
4. Use cases
5. Audience keywords
6. Channel standard tags

---

### 4. Thumbnail Text Suggestions (Bonus)

**Requirements:**
- 3-5 words maximum
- Large, bold text that's readable on mobile
- Convey main benefit or create curiosity
- Use contrasting colors

**Examples:**
- "TEXT → VIDEO"
- "SORA AI GUIDE"
- "WORTH IT?"
- "FREE TOOLS"

---

## Output Format:

Return a JSON object with the following structure:

```json
{
  "title": "[Your generated title]",
  "description": "[Your generated description]",
  "tags": ["tag1", "tag2", "tag3", ...],
  "thumbnail_text_suggestions": ["option1", "option2", "option3"],
  "seo_notes": "[Brief explanation of your SEO strategy for this video]"
}
```

---

## SEO Best Practices:

1. **Title:** Front-load keywords, include year, under 60 chars ideal (shows fully in search)
2. **Description:** First 150 characters are critical (show in search), include target keyword 2-3 times naturally
3. **Tags:** Don't stuff - use relevant tags only, prioritize exact match first
4. **Hashtags:** Use 3-5 max in description, include in tag list too
5. **Links:** Put most important links at the top (affiliate, community, resources)
6. **Timestamps:** YouTube loves these - increases watch time, helps viewers navigate

---

**Customization Tips:**
- Adjust the description template to match your actual affiliate/community links
- Modify the title formula based on what performs best for your channel
- Change tag strategy based on your niche competitiveness
- Add or remove sections in the description structure
