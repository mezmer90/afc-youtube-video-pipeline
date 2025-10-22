"""Create template review files with headers"""
from pathlib import Path

templates = {
    "cluster_generation": {
        "status": "✅ Already Templated (working)",
        "purpose": "Groups keywords into thematic clusters for video topics",
        "phase": "Phase 2 - Keyword Research & Clustering",
        "variables": "- `{KEYWORDS_JSON}` - JSON array of all keywords",
        "review_focus": """- ✅ Are the clustering guidelines clear?
- ✅ Is the priority assignment rubric well-defined?
- ✅ Should we add examples of good clusters?
- ✅ Are the video type options comprehensive?

**Possible Improvements:**
- Add examples of HIGH vs MEDIUM vs LOW priority
- Clarify when to split vs merge clusters
- Add guidance on estimated_videos calculation"""
    },
    "research": {
        "status": "✅ Already Templated (ENHANCED Oct 2025)",
        "purpose": "Generates comprehensive research from 15-20 scraped URLs with inline citations",
        "phase": "Phase 3 - Enhanced Research Pipeline",
        "variables": """- `{{TOPIC}}` - Video topic
- `{{SELECTED_KEYWORDS}}` - 1-3 user-selected keywords
- `{{SCRAPED_CONTENT}}` - Full text from 15-20 URLs
- `{{SCRAPED_CONTENT_COUNT}}` - Number of sources
- `{{CITATIONS}}` - URLs from Perplexity
- `{{EXCLUSIONS}}` - Topics/tools to avoid""",
        "review_focus": """- ✅ Are the 9 research sections appropriate?
- ✅ Is the citation requirement clear and enforced?
- ✅ Should we add more examples of good citations?
- ✅ Are the research guidelines comprehensive?

**Possible Improvements:**
- Add citation format examples
- Clarify when to cite (every claim? just stats?)
- Add section-by-section guidance

**⚠️ NOTE:** This prompt was just enhanced (Oct 2025). Review carefully to ensure new features are well-documented."""
    },
    "script_tutorial": {
        "status": "✅ Already Templated (working)",
        "purpose": "Generates tutorial-style video script with timestamps and action items",
        "phase": "Phase 4 - Script Generation",
        "variables": """- `{{TOPIC}}` - Video topic
- `{{RESEARCH}}` - Full research markdown
- `{{DURATION}}` - Target duration (e.g., "15-20 minutes")
- `{{NEGATIVE_PROMPTS}}` - Things to avoid mentioning""",
        "review_focus": """- ✅ Are the scriptwriting guidelines comprehensive?
- ✅ Is the on-screen demonstration guidance clear?
- ✅ Should we add more examples of good scripts?
- ✅ Are the timing and pacing guidelines sufficient?

**Possible Improvements:**
- Add example script sections
- Clarify "conversational" tone with examples
- Add more B-roll guidance"""
    },
    "prerequisites": {
        "status": "✅ Already Templated (working)",
        "purpose": "Extracts prerequisites (tools, accounts, files) from script",
        "phase": "Phase 5 - Prerequisites Extraction",
        "variables": """- `{{TOPIC}}` - Video topic
- `{{SCRIPT}}` - Full script content""",
        "review_focus": """- ✅ Are the categories comprehensive?
- ✅ Are the "Good vs Bad" examples helpful?
- ✅ Should we add more examples?
- ✅ Is the JSON format clear?

**Possible Improvements:**
- Add examples of tricky prerequisites
- Clarify required vs optional logic
- Add guidance on timestamp extraction"""
    },
    "metadata": {
        "status": "✅ Already Templated (working)",
        "purpose": "Generates YouTube SEO-optimized metadata (title, description, tags)",
        "phase": "Phase 8 - Metadata Generation",
        "variables": """- `{{TOPIC}}` - Video topic
- `{{SCRIPT}}` - Full script with timestamps
- `{{CHANNEL_INFO}}` - Channel branding (name, links, standard tags)""",
        "review_focus": """- ✅ Are the title requirements clear? (100 chars, front-load keywords)
- ✅ Is the description structure appropriate?
- ✅ Are the tag guidelines comprehensive?
- ✅ Should we add more examples?

**Possible Improvements:**
- Add examples of HIGH CTR titles
- Clarify hashtag strategy (3-5 max in description)
- Add thumbnail text examples"""
    }
}

def create_template_file(name, info):
    prompts_dir = Path("E:/claude-code/ai-freedom-club-youtube/workspaces/default/config/prompts")
    output_dir = Path("E:/claude-code/ai-freedom-club-youtube/prompts-review")

    source_file = prompts_dir / f"{name}_prompt.md"
    if not source_file.exists():
        print(f"  SKIP {name} (source not found)")
        return

    with open(source_file, 'r', encoding='utf-8') as f:
        prompt_content = f.read()

    header = f"""# {name.replace('_', ' ').title()} Prompt

**Status:** {info['status']}
**Location:** `workspaces/default/config/prompts/{name}_prompt.md`
**Purpose:** {info['purpose']}
**When Used:** {info['phase']}
**Model:** claude-sonnet-4.5
**Temperature:** Default (varies by task)
**Max Tokens:** Default (varies by task)

---

## CHANGES MADE:
[Leave your notes here after reviewing]

---

## QUESTIONS:
[Add any questions or concerns here]

---

## VARIABLES:

{info['variables']}

---

## REVIEW FOCUS:

{info['review_focus']}

---

## CURRENT PROMPT TEXT:

{prompt_content}
"""

    output_file = output_dir / f"TEMPLATE_{name}_prompt.md"
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(header)

    print(f"  OK Created {output_file.name}")

print("Creating template review files...\n")

for name, info in templates.items():
    create_template_file(name, info)

print("\nDone!")
