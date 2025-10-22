# Video Analysis User Context (Conditional Section)

**Purpose:** User preferences and filtering rules for video analysis
**Used When:** User has configured preferences (things_i_like_to_make, content_style, etc.)

---

## VARIABLES:

- `{THINGS_I_LIKE}` - User's keyword preferences from "Things I Like to Make"
- `{CORE_TOPICS}` - Fallback if no things_i_like_to_make specified
- `{CONTENT_STYLE}` - Preferred content style
- `{AUDIENCE_LEVEL}` - Target audience level

---

## PROMPT:

USER'S PROFILE - "THINGS I LIKE TO MAKE":
{THINGS_I_LIKE}

PRODUCTION STYLE:
- Screen recording videos (tutorials, walkthroughs, demos)
- Presentation-style content (slides + screen share)
- Face-to-camera videos showing things on screen
- Simple, fast production - NO high-production studio content
- High quality but time-efficient (2-6 hours max per video)
- Educational and useful content - NOT pure entertainment

PREFERENCES:
- Preferred Content Style: {CONTENT_STYLE}
- Target Audience Level: {AUDIENCE_LEVEL}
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
