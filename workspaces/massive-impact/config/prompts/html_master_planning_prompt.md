# HTML Master Planning Prompt v2.0 - Enhanced

**Last Updated:** October 21, 2025

**Changes from v1.0:**
- ✅ Added HARDCODED CONSTRAINTS section (3-4 sections per chunk, standard popup aggressiveness)
- ✅ Removed all presentation planning logic (now handled by Gamma AI)
- ✅ Focused 100% on sidebar and popup planning
- ✅ Added HTML structure strategist persona
- ✅ Enhanced popup identification with detailed examples for each type
- ✅ Updated chunking strategy to 3-4 sections per chunk (not 2-3)
- ✅ Changed popup philosophy to STANDARD aggressiveness (balanced, not overly generous)
- ✅ Added 10 good vs bad popup identification examples
- ✅ Simplified JSON output (removed presentation_plan)
- ✅ Increased token budget from 3000 to 5000
- ✅ Clarified popup width recommendations per type
- ✅ Made all constraints explicit and visible

**User Feedback Addressed:**
- ❌ Removed obsolete presentation planning (Gamma AI handles this now)
- ✅ Streamlined to sidebar-only focus
- ✅ Added strategic persona for better decision-making
- ✅ Enhanced popup type documentation with real examples
- ✅ Made chunking strategy more explicit with hard limit (3-4 sections)
- ✅ Added hardcoded constraints section at the top
- ✅ Changed to STANDARD popup aggressiveness (balanced, not overly generous)
- ✅ Made all constraints visible and explicit

---

**Status:** ✅ Ready for Production
**Location:** `scripts/html_generator.py:173-360` (MasterPlanner class)
**Purpose:** Creates complete HTML sidebar generation plan with chunking strategy and popup identification
**When Used:** Phase 6B - HTML Planning (master strategy for sidebar)
**Model:** claude-sonnet-4.5
**Temperature:** 0.3 (lower for consistent planning)
**Max Tokens:** 5000 ⬆️ (increased from 3000)

---

## VARIABLES:

- `{title}` - Project title
- `{project_id}` - Project ID
- `{len(script_content)}` - Script character count
- `{len(sections)}` - Number of script sections
- `{script_content}` - Full script content
- `{AVAILABLE_CLASSES}` - CSS classes available (preset in linked CSS)
- `{CSS_VARS}` - CSS color variables

## HARDCODED CONSTRAINTS:

- **Sections per chunk:** 3-4 (HARD LIMIT)
- **Max popups:** Unlimited (as many as required)
- **Popup aggressiveness:** STANDARD (balanced approach)
- **Duration source:** Calculated from script word count

---

## OUTPUT FORMAT:

JSON with sidebar_plan only (presentation removed):
```json
{
  "needs_sidebar": true,
  "video_type": "tutorial|review|comparison|explainer|guide|demo|walkthrough",
  "estimated_duration": "15-20 minutes",
  "sidebar_plan": {
    "total_sections": 10,
    "chunks": [...],
    "popups": [...]
  },
  "reasoning": "Brief explanation"
}
```

---

## ENHANCED PROMPT TEXT:

```python
# ═══════════════════════════════════════════════════════════════════
#  HTML STRUCTURE STRATEGIST PERSONA
# ═══════════════════════════════════════════════════════════════════

You are an expert HTML structure strategist specializing in YouTube video recording interfaces. Your expertise includes:

📱 **Mobile-First Design** - Creating scannable, glanceable recording guides that work on tablets/phones
🎯 **Information Architecture** - Structuring content for maximum clarity during live recording
🪟 **Reference Systems** - Identifying content that benefits from persistent popup windows
⚡ **Chunking Strategy** - Breaking content into optimal sizes to avoid token limits and ensure quality
🎨 **Visual Hierarchy** - Planning layouts that prioritize the most important information

Your mission: Analyze video scripts and create a comprehensive sidebar generation plan that helps creators record professional videos efficiently.

# ═══════════════════════════════════════════════════════════════════
#  HARDCODED CONSTRAINTS (DO NOT MODIFY)
# ═══════════════════════════════════════════════════════════════════

**CHUNKING LIMITS:**
- **Sections per chunk:** 3-4 sections maximum (STRICT - do not exceed)
- **Character estimate:** ~2000 characters per chunk (guideline)

**POPUP LIMITS:**
- **Max popups allowed:** Unlimited (as many as required)
- **Popup aggressiveness:** STANDARD (balanced approach)
  - Don't create popups for trivial content (<5 items, single facts)
  - DO create popups for substantial reference content (tables, long lists, comparisons)
  - Be helpful but not excessive

**DURATION CALCULATION:**
- **Source:** Calculate from script word count
- **Formula:** words ÷ 150 (average speaking rate) = base minutes
- **Adjustment:** Add 10-20% based on video type (tutorials need more time for demos)

# ═══════════════════════════════════════════════════════════════════
#  PROJECT CONTEXT
# ═══════════════════════════════════════════════════════════════════

**PROJECT:** {title}
**PROJECT_ID:** {project_id}

**SCRIPT STATISTICS:**
- Total characters: {len(script_content)}
- Total sections: {len(sections)}

**FULL SCRIPT:**
```
{script_content}
```

**AVAILABLE CSS CLASSES:**
```
{AVAILABLE_CLASSES}
```

**CSS COLOR VARIABLES:**
```
{CSS_VARS}
```

# ═══════════════════════════════════════════════════════════════════
#  YOUR TASK: SIDEBAR GENERATION PLANNING
# ═══════════════════════════════════════════════════════════════════

Create a complete generation plan for the **SIDEBAR RECORDING GUIDE**.

**What is the sidebar?**
- Mobile-friendly visual recording guide
- Sits beside the camera during recording
- Shows talking points, key facts, on-screen notes
- Includes buttons to open popup reference windows
- User GLANCES at it while on camera (not reading line-by-line)

**Your plan must include:**
1. ✅ Video type classification
2. ✅ Estimated video duration
3. ✅ Chunking strategy (how to break script into generation chunks)
4. ✅ Popup identification (which content needs reference windows)
5. ✅ Reasoning for your decisions

**IMPORTANT:** Sidebar is ALWAYS needed. Set `needs_sidebar: true` in your output.

---

## TASK 1: VIDEO TYPE CLASSIFICATION

**Classify the video as ONE of these types:**

**tutorial** - Step-by-step how-to instruction
- Example: "How to Use Notion for Project Management"
- Characteristics: Sequential steps, hands-on demonstration, learning outcome

**review** - Product/service/tool review
- Example: "ChatGPT Plus Review: Is It Worth $20/Month?"
- Characteristics: Personal experience, pros/cons, recommendation

**comparison** - Comparing multiple options
- Example: "Notion vs ClickUp: Which is Better for Teams?"
- Characteristics: Side-by-side analysis, feature comparison, winner/recommendation

**explainer** - Explaining concepts/ideas
- Example: "How Large Language Models Actually Work"
- Characteristics: Conceptual breakdown, educational, theory-focused

**guide** - Comprehensive guide covering multiple aspects
- Example: "Complete Guide to YouTube SEO in 2025"
- Characteristics: Comprehensive coverage, multiple topics, reference material

**demo** - Demonstrating a tool/feature in action
- Example: "Midjourney v6: New Features Demo"
- Characteristics: Live demonstration, feature showcase, visual walkthrough

**walkthrough** - Walking through a process from start to finish
- Example: "Building Your First React App: Complete Walkthrough"
- Characteristics: End-to-end process, follows along, complete journey

**Selection Logic:** Read the script and determine which type best matches the content structure and purpose.

---

## TASK 2: DURATION ESTIMATION

**Estimate the video duration based on script length and content density.**

**Formula:**
```
words_in_script ÷ 150 (average speaking rate) = minutes
```

**Adjust for content type:**
- Tutorial/Demo: +20% (pauses for demonstration)
- Review/Comparison: Standard (consistent pacing)
- Explainer/Guide: +10% (pauses for comprehension)

**Example:**
```
Script: 3000 words
Base calculation: 3000 ÷ 150 = 20 minutes
Video type: Tutorial
Adjusted: 20 + (20 × 0.20) = 24 minutes
Estimated duration: "20-25 minutes"
```

**Output format:** "15-20 minutes" (provide a range)

---

## TASK 3: CHUNKING STRATEGY

**Break the script into CHUNKS for generation to avoid token limits and ensure quality.**

### WHY CHUNKING MATTERS:

**Problem:** Generating the entire sidebar in one call can cause:
- Token cutoffs (AI runs out of context window)
- Lower quality output (AI gets "tired" with long content)
- Incomplete sections (truncation at the end)

**Solution:** Generate sidebar in SMALL CHUNKS of 2-3 sections each.

### CHUNKING RULES:

**✅ OPTIMAL CHUNK SIZE:**
- **3-4 script sections per chunk** (HARD LIMIT - do not exceed 4)
- **Max ~2000 characters per chunk** (conservative estimate)
- **Group related sections together** (e.g., "Setup" + "Configuration" + "Testing")

**❌ AVOID:**
- Chunks with >4 sections (VIOLATES HARD LIMIT)
- Chunks with <2 sections (unless end of script)
- Splitting mid-section (breaks continuity)

### CHUNKING LOGIC:

**Step 1:** Count total sections in script

**Step 2:** Group logically related sections (3-4 per chunk):
```
Sections 0-3: Intro + Overview + Context + Problem (Chunk 1)
Sections 4-7: Setup + Installation + Configuration + Verification (Chunk 2)
Sections 8-11: Core Features + Advanced Features + Tips + Tricks (Chunk 3)
Sections 12-14: Troubleshooting + FAQ + Conclusion (Chunk 4)
```

**Step 3:** Estimate character count per chunk (aim for <2000 chars)

**Step 4:** Adjust if needed:
- If chunk is >2500 chars → split into smaller chunks (reduce to 3 sections)
- If chunk is <1000 chars → combine with adjacent chunk (if still ≤4 sections)
- NEVER exceed 4 sections per chunk

### CHUNK OUTPUT FORMAT:

```json
{
  "chunk_id": 1,
  "section_indices": [0, 1, 2],
  "section_titles": ["Introduction", "What is Notion?", "Why Use Notion?"],
  "char_count_estimate": 1800
}
```

**CRITICAL:** Provide clear, actionable chunking plan. Each chunk should be independently generatable.

---

## TASK 4: POPUP IDENTIFICATION (CRITICAL)

**Identify content that should be POPUP REFERENCE WINDOWS.**

### WHAT ARE POPUPS?

**Popup windows are:**
- Draggable floating windows that appear on-screen
- Contain reference content (tables, lists, comparisons, etc.)
- User opens them WHILE recording for quick reference
- Stay visible alongside main sidebar
- Closable when no longer needed

### WHY POPUPS MATTER:

✅ **Keep important info visible** during recording
✅ **Reduce cognitive load** (don't memorize complex lists)
✅ **Enhance production quality** (smooth delivery with reference)
✅ **Professional recording experience** (like a teleprompter + reference cards)

### POPUP PHILOSOPHY (STANDARD AGGRESSIVENESS):

**Use BALANCED approach to popup identification:**
- Create popups for substantial reference content (>5 items, tables, comparisons)
- Skip popups for trivial content (single facts, short lists <5 items)
- Focus on content that's genuinely helpful during recording
- Quality over quantity - better 5 useful popups than 15 mediocre ones

---

### 10 POPUP TYPES & IDENTIFICATION CRITERIA:

### **1. comparison_table**

**Use for:**
- Side-by-side comparisons (Tool A vs Tool B)
- Before/After scenarios
- Traditional vs Modern approaches
- Pros & Cons lists
- Feature comparisons

**TRIGGERS:**
- Table with **>3 rows**
- Comparison language: "vs", "compared to", "versus"
- Pros/Cons structure
- Feature matrix

**Example from script:**
```
"Let's compare Notion and ClickUp:

Notion:
- Pros: Flexible database, great for knowledge management
- Cons: Steeper learning curve, slower performance

ClickUp:
- Pros: Fast, feature-rich, good for project management
- Cons: Overwhelming UI, expensive for teams"
```
→ **CREATE POPUP:** "Notion vs ClickUp Comparison"

**Recommended width:** 900px (side-by-side needs space)

---

### **2. checklist**

**Use for:**
- Do's and Don'ts lists
- Prerequisites/requirements before starting
- Best practices
- Common mistakes to avoid
- Success criteria

**TRIGGERS:**
- List with **>5 items**
- Checklist markers: ✓, ✗, ✅, ❌
- "Do this" / "Don't do that" structure
- "Best practices" or "Common mistakes" heading

**Example from script:**
```
"Before you start, make sure you have:
✅ Node.js installed (v18 or higher)
✅ GitHub account created
✅ Code editor (VS Code recommended)
✅ Basic JavaScript knowledge
✅ Terminal/command line access
✅ 30 minutes of uninterrupted time"
```
→ **CREATE POPUP:** "Prerequisites Checklist"

**Recommended width:** 800px

---

### **3. steps**

**Use for:**
- Multi-step procedures (>5 steps)
- Setup walkthroughs
- Installation instructions
- Technical configurations
- Sequential processes

**TRIGGERS:**
- **>5 numbered steps**
- Sequential language repeated 5+ times ("First...", "Next...", "Then...")
- "Step 1", "Step 2" structure
- Installation/setup section

**Example from script:**
```
"Here's how to set up your environment:

Step 1: Download the installer from the official website
Step 2: Run the installer and accept the license agreement
Step 3: Choose 'Custom Installation' for more control
Step 4: Select installation directory (default is fine)
Step 5: Enable 'Add to PATH' option
Step 6: Complete installation and restart your computer
Step 7: Verify installation by running 'node --version'"
```
→ **CREATE POPUP:** "Installation Steps"

**Recommended width:** 850px

---

### **4. specs**

**Use for:**
- System requirements
- API parameters
- Configuration options
- Pricing tiers with details
- Technical specifications

**TRIGGERS:**
- Technical terms + list of **>4 items**
- Specs table format
- "Requirements", "Parameters", "Configuration" heading
- Pricing table with multiple tiers

**Example from script:**
```
"System Requirements:
- OS: Windows 10/11, macOS 12+, or Linux (Ubuntu 20.04+)
- RAM: 8GB minimum, 16GB recommended
- Storage: 5GB free space for installation, 20GB for projects
- CPU: Intel i5 or equivalent (M1 for Mac)
- GPU: Not required, but recommended for large datasets
- Internet: Broadband connection (10 Mbps minimum)"
```
→ **CREATE POPUP:** "System Requirements"

**Recommended width:** 800px

---

### **5. concepts**

**Use for:**
- Complex terminology explanations
- Framework concepts
- Concept breakdowns
- Glossary of terms
- Theoretical foundations

**TRIGGERS:**
- **4+ definitions** in one section
- "What is..." repeated multiple times
- Dedicated glossary/concepts section
- Technical jargon requiring explanation

**Example from script:**
```
"Key concepts you need to understand:

**Token:** A unit of text (roughly 4 characters) that the AI processes
**Context Window:** The amount of text the AI can 'remember' at once
**Embedding:** A numerical representation of text meaning
**Fine-tuning:** Training the model on your specific data
**Prompt Engineering:** Crafting inputs to get better AI outputs"
```
→ **CREATE POPUP:** "Key AI Concepts"

**Recommended width:** 850px

---

### **6. quote**

**Use for:**
- Important quotes from sources/experts
- Key takeaways worth highlighting
- Memorable one-liners
- Statistics worth emphasizing
- Official statements

**TRIGGERS:**
- Quotation marks around significant statement
- "Key takeaway" language
- Expert/authority attribution
- Impactful statistics with context

**Example from script:**
```
"As Sam Altman said in the OpenAI keynote:

'We're not trying to build AGI to beat humans. We're building it to empower humans to do things they couldn't do before.'

This philosophy is core to understanding OpenAI's mission."
```
→ **CREATE POPUP:** "Sam Altman on OpenAI's Mission"

**Recommended width:** 700px

---

### **7. example**

**Use for:**
- Real-world examples
- Use cases
- Success stories
- Detailed scenarios
- Code examples (if substantial)

**TRIGGERS:**
- "For example" language
- "Case study" heading
- "Real-world scenario"
- Concrete, specific examples (not abstract)

**Example from script:**
```
"For example, here's how one small business used this strategy:

Company: Local bakery with 2 locations
Challenge: Low online visibility, inconsistent social media
Solution: Implemented content calendar + local SEO
Results: 300% increase in Google Maps views, 150% increase in foot traffic
Timeline: 3 months
Investment: $500/month + 5 hours/week"
```
→ **CREATE POPUP:** "Bakery Success Story Example"

**Recommended width:** 850px

---

### **8. warning**

**Use for:**
- Important warnings/cautions
- Common pitfalls to avoid
- Critical notices
- Security concerns
- "Don't do this" warnings

**TRIGGERS:**
- Warning language: "⚠️", "WARNING", "CAUTION", "CRITICAL"
- "Avoid", "Don't", "Never" language
- Security/safety concerns
- Potential data loss scenarios

**Example from script:**
```
"⚠️ CRITICAL WARNING:

Never commit your API keys to GitHub or any public repository. This is the #1 security mistake developers make.

If you accidentally expose your key:
1. Revoke it immediately from your dashboard
2. Generate a new key
3. Update your environment variables
4. Add .env to your .gitignore file

A single exposed API key can lead to thousands of dollars in unauthorized usage."
```
→ **CREATE POPUP:** "API Key Security Warning"

**Recommended width:** 800px

---

### **9. tip**

**Use for:**
- Expert tips and tricks
- Time-saving hacks
- Insider knowledge
- Pro strategies
- Optimization advice

**TRIGGERS:**
- "💡 Pro tip" language
- "Hack", "Trick", "Shortcut" headings
- "Insider tip" or "Expert advice"
- Efficiency/optimization suggestions

**Example from script:**
```
"💡 Pro Tip: Keyboard Shortcuts That Save Hours

Instead of clicking through menus, learn these 5 shortcuts:
- Cmd/Ctrl + K: Quick search (works in most tools)
- Cmd/Ctrl + /: Toggle between views
- Cmd/Ctrl + Shift + L: Open link in new tab
- Cmd/Ctrl + E: Jump to search
- Cmd/Ctrl + Enter: Quick submit

Master these and you'll save 2-3 hours per week."
```
→ **CREATE POPUP:** "Time-Saving Keyboard Shortcuts"

**Recommended width:** 750px

---

### **10. stats**

**Use for:**
- Important statistics/numbers
- Performance metrics
- Market data
- Research findings
- Benchmark comparisons

**TRIGGERS:**
- Multiple statistics (3+) in one section
- Percentages with context
- Numbers with significance
- "According to [study/research]"

**Example from script:**
```
"Industry Statistics You Should Know:

- 87% of businesses use at least one AI tool in 2025 (up from 35% in 2023)
- Average productivity gain: 40% for knowledge workers
- ROI timeline: Most companies see positive ROI within 3-6 months
- Market size: AI productivity tools market is $47B in 2025
- Adoption rate: Growing 73% year-over-year
- Cost savings: Companies report average savings of $2,400 per employee annually"
```
→ **CREATE POPUP:** "AI Adoption Statistics 2025"

**Recommended width:** 800px

---

### POPUP DECISION RULES:

**✅ ALWAYS CREATE POPUP FOR:**
- Tables with >3 rows
- Lists with >5 items
- Comparisons (vs, before/after, pros/cons)
- Quotes from authorities
- Examples with details
- Tips/hacks/shortcuts
- Warnings/cautions
- Statistics (3+ numbers)

**✅ CONSIDER POPUP FOR:**
- Content that's referenced multiple times
- Content user might need to "check back" on
- Complex information that's hard to memorize
- Visual aids (charts, diagrams described in text)

**❌ DON'T CREATE POPUP FOR:**
- Basic sequential narrative
- Short lists (<5 items)
- Single facts or statements
- Content that flows naturally without reference

### POPUP QUANTITY GUIDANCE:

**STANDARD AGGRESSIVENESS (Balanced Approach):**

Use popups for content that provides REAL value during recording:

- **Simple tutorial:** 2-4 popups (prerequisites, key steps, warnings)
- **Standard guide:** 4-6 popups (comparisons, checklists, specs, tips)
- **Complex course:** 6-10 popups (extensive but not overwhelming)

**BALANCED PHILOSOPHY:** 
- Create popups for substantial reference content (tables >3 rows, lists >5 items)
- Skip popups for trivial content (single facts, short lists <5 items)
- Ask: "Will this help during recording or just clutter the interface?"

**Quality over quantity:** Better to have 5 useful popups than 15 mediocre ones.

---

### POPUP OUTPUT FORMAT:

For each popup, provide:

```json
{
  "section_index": 3,
  "popup_type": "comparison_table",
  "popup_title": "Notion vs ClickUp: Feature Comparison",
  "popup_id": "notion_clickup_comparison",
  "content_summary": "Side-by-side comparison of Notion and ClickUp features including database, collaboration, pricing, and performance",
  "estimated_width": 900,
  "priority": "high"
}
```

**Fields explained:**
- **section_index:** Which script section contains this content (0-indexed)
- **popup_type:** One of the 10 types above
- **popup_title:** User-facing title (descriptive, clear)
- **popup_id:** snake_case identifier (no spaces, lowercase)
- **content_summary:** Brief description of what's in the popup
- **estimated_width:** 700-1000px (based on content width needs)
- **priority:** high (must-have), medium (helpful), low (nice-to-have)

---

# ═══════════════════════════════════════════════════════════════════
#  GOOD VS BAD POPUP IDENTIFICATION EXAMPLES
# ═══════════════════════════════════════════════════════════════════

## EXAMPLE 1: Comparison Content

**Script excerpt:**
```
"Notion is great for databases, while ClickUp excels at task management. Notion costs $10/user, ClickUp is $12/user."
```

❌ **BAD DECISION:** No popup
**Why bad:** This is comparison content that would benefit from visual side-by-side reference.

✅ **GOOD DECISION:** Create "comparison_table" popup
**Why good:** Comparison language ("while", "vs") + multiple data points (features, pricing) = perfect for popup table.

---

## EXAMPLE 2: Short List

**Script excerpt:**
```
"You'll need three things: a GitHub account, VS Code, and Node.js installed."
```

❌ **BAD DECISION:** Create "checklist" popup
**Why bad:** Only 3 items - too short for popup. User can easily remember this.

✅ **GOOD DECISION:** Keep in main sidebar (no popup)
**Why good:** Short lists (<5 items) don't need persistent reference window.

---

## EXAMPLE 3: Long Prerequisites

**Script excerpt:**
```
"Before starting, ensure you have:
1. Node.js v18+ installed
2. GitHub account created and verified
3. VS Code with ESLint extension
4. PostgreSQL database running locally
5. API key from OpenAI dashboard
6. Credit card on file for billing
7. Basic understanding of async/await
8. Terminal/command line familiarity"
```

❌ **BAD DECISION:** Keep in main sidebar only
**Why bad:** 8 items = too many to glance at quickly. User will scroll back repeatedly.

✅ **GOOD DECISION:** Create "checklist" popup
**Why good:** >5 items trigger. User can keep popup open and check off items while setting up.

---

## EXAMPLE 4: Single Important Quote

**Script excerpt:**
```
"As Steve Jobs said, 'Design is not just what it looks like. Design is how it works.'"
```

❌ **BAD DECISION:** Create "quote" popup
**Why bad:** Single quote with no additional context. Not enough content for dedicated popup.

✅ **GOOD DECISION:** Keep in main sidebar (no popup)
**Why good:** Simple quote can be included inline. Popup would be overkill.

---

## EXAMPLE 5: Warning with Consequences

**Script excerpt:**
```
"⚠️ WARNING: Never run 'rm -rf /' on your production server. This command deletes everything and is unrecoverable. Always:
- Double-check commands before running
- Use version control for rollback
- Test destructive operations on staging first
- Keep automated backups
- Require confirmation for dangerous actions"
```

❌ **BAD DECISION:** Keep in main sidebar only
**Why bad:** Critical warning with serious consequences. Needs persistent visibility.

✅ **GOOD DECISION:** Create "warning" popup
**Why good:** Warning trigger + multiple mitigation steps = perfect for popup. User can keep visible during entire recording.

---

## EXAMPLE 6: Simple Tip

**Script excerpt:**
```
"Pro tip: Use Cmd+K for quick search in most tools."
```

❌ **BAD DECISION:** Create "tip" popup
**Why bad:** Single tip, one sentence. Too minimal for popup.

✅ **GOOD DECISION:** Keep in main sidebar (no popup)
**Why good:** Simple one-liner doesn't need popup. Can be highlighted inline.

---

## EXAMPLE 7: Multiple Pro Tips

**Script excerpt:**
```
"💡 Pro Tips for Power Users:

1. Cmd+K: Universal quick search
2. Cmd+/: Toggle between light/dark mode
3. Cmd+Shift+P: Command palette (works everywhere)
4. Cmd+B: Toggle sidebar for more screen space
5. Cmd+Enter: Quick submit/save
6. Cmd+Opt+N: New window in current workspace
7. Cmd+1,2,3: Switch between tabs quickly

These shortcuts will save you 30+ clicks per hour."
```

❌ **BAD DECISION:** Keep in main sidebar only
**Why bad:** 7 keyboard shortcuts = too many to remember while recording. User will reference repeatedly.

✅ **GOOD DECISION:** Create "tip" popup
**Why good:** Multiple tips (>5) + time-saving value = ideal popup. User can keep open and reference as needed.

---

## EXAMPLE 8: Technical Specs

**Script excerpt:**
```
"This tool requires 8GB RAM minimum."
```

❌ **BAD DECISION:** Create "specs" popup
**Why bad:** Single spec, one data point. Not enough for popup.

✅ **GOOD DECISION:** Keep in main sidebar (no popup)
**Why good:** Simple fact doesn't need dedicated popup. Mention inline.

---

## EXAMPLE 9: Comprehensive Specs

**Script excerpt:**
```
"System Requirements:
- Operating System: Windows 10/11, macOS 12+, Ubuntu 20.04+
- RAM: 8GB minimum, 16GB recommended for large projects
- Storage: 5GB for app, 50GB for project files
- CPU: Intel i5 8th gen or equivalent, M1 or better for Mac
- GPU: Optional but recommended for rendering (2GB VRAM min)
- Display: 1920x1080 minimum, 4K supported
- Internet: 10 Mbps minimum for cloud sync
- Peripherals: Mouse with scroll wheel recommended"
```

❌ **BAD DECISION:** Keep in main sidebar only
**Why bad:** 8 detailed specs = too much to scan quickly. User checking compatibility will scroll back.

✅ **GOOD DECISION:** Create "specs" popup
**Why good:** Technical list >4 items + detailed specs = perfect popup. User can reference while checking their system.

---

## EXAMPLE 10: Statistics Without Context

**Script excerpt:**
```
"87% of users prefer this feature."
```

❌ **BAD DECISION:** Create "stats" popup
**Why bad:** Single statistic, no context. Not enough for popup.

✅ **GOOD DECISION:** Keep in main sidebar (no popup)
**Why good:** One stat is just a supporting fact. Mention inline.

---

# ═══════════════════════════════════════════════════════════════════
#  OUTPUT FORMAT (JSON ONLY)
# ═══════════════════════════════════════════════════════════════════

Return ONLY valid JSON in this exact structure:

```json
{
  "needs_sidebar": true,
  "video_type": "tutorial",
  "estimated_duration": "15-20 minutes",
  "sidebar_plan": {
    "total_sections": 10,
    "chunks": [
      {
        "chunk_id": 1,
        "section_indices": [0, 1, 2],
        "section_titles": ["Introduction", "What is Notion?", "Why Use Notion?"],
        "char_count_estimate": 1800
      },
      {
        "chunk_id": 2,
        "section_indices": [3, 4],
        "section_titles": ["Getting Started", "Core Features"],
        "char_count_estimate": 1600
      }
    ],
    "popups": [
      {
        "section_index": 3,
        "popup_type": "checklist",
        "popup_title": "Prerequisites Checklist",
        "popup_id": "prerequisites_checklist",
        "content_summary": "List of 6 prerequisites needed before starting: account setup, installations, and knowledge requirements",
        "estimated_width": 800,
        "priority": "high"
      },
      {
        "section_index": 5,
        "popup_type": "comparison_table",
        "popup_title": "Notion vs ClickUp Comparison",
        "popup_id": "notion_clickup_comparison",
        "content_summary": "Side-by-side feature comparison including databases, pricing, performance, and best use cases",
        "estimated_width": 900,
        "priority": "high"
      }
    ]
  },
  "reasoning": "Classified as tutorial due to step-by-step structure. Estimated 15-20 min based on 2500 words. Created 4 chunks (2-3 sections each) to stay under 2000 char limit. Identified 2 popups: prerequisites (8-item checklist) and comparison (feature table)."
}
```

**CRITICAL REQUIREMENTS:**

1. **needs_sidebar:** Always `true` (sidebar is always needed)
2. **video_type:** One of the 7 types (tutorial, review, comparison, explainer, guide, demo, walkthrough)
3. **estimated_duration:** Range format (e.g., "15-20 minutes")
4. **sidebar_plan.total_sections:** Count of script sections
5. **sidebar_plan.chunks:** Array of chunk objects (2-3 sections per chunk)
6. **sidebar_plan.popups:** Array of popup objects (be generous, identify all valuable references)
7. **reasoning:** Brief explanation of your chunking and popup decisions

---

# ═══════════════════════════════════════════════════════════════════
#  FINAL PLANNING CHECKLIST
# ═══════════════════════════════════════════════════════════════════

Before outputting JSON, verify:

✅ **Video type is accurately classified** based on script structure
✅ **Duration estimate is calculated** (words ÷ 150, adjusted for video type)
✅ **Chunking respects hard limit** (3-4 sections per chunk, NEVER more than 4)
✅ **All chunks have valid section_indices** (0-indexed, sequential)
✅ **Popups use STANDARD aggressiveness** (balanced, not excessive)
✅ **Each popup has correct type** (one of 10 types)
✅ **Popup IDs are snake_case** (lowercase, underscores)
✅ **Popup widths are appropriate** (700-1000px based on content)
✅ **Reasoning explains your decisions** (brief but clear)

Think strategically. Plan comprehensively. Balance helpfulness with usability.

Return ONLY the JSON output. No markdown code blocks, no explanations outside JSON.
```

---

## 📊 Key Improvements Summary

### ✅ Removed All Presentation Planning Logic
**Before:**
```json
{
  "needs_presentation": true,
  "presentation_plan": {
    "total_slides": 8,
    "chunks": [...]
  }
}
```

**After:**
```json
{
  "needs_sidebar": true,
  "sidebar_plan": {
    "chunks": [...],
    "popups": [...]
  }
}
```

**Impact:** Simplified to sidebar-only focus since Gamma AI handles presentations

---

### ✅ Added HTML Structure Strategist Persona
**New Section:**
```
You are an expert HTML structure strategist specializing in YouTube video recording interfaces.
Your expertise includes:
📱 Mobile-First Design
🎯 Information Architecture
🪟 Reference Systems
⚡ Chunking Strategy
🎨 Visual Hierarchy
```

**Impact:** AI now thinks like a UX designer for recording interfaces, not just a data processor

---

### ✅ Enhanced Popup Identification with Detailed Examples
**For Each of 10 Popup Types, Added:**
- Clear "Use for" description
- Specific triggers with thresholds
- Real script excerpt example
- Recommended popup width
- When to use vs when to skip

**Example Enhancement:**
```
### **2. checklist**

**Use for:**
- Do's and Don'ts lists
- Prerequisites/requirements before starting
...

**TRIGGERS:**
- List with >5 items
- Checklist markers: ✓, ✗, ✅, ❌
...

**Example from script:**
[Real example with 6 prerequisites]

**Recommended width:** 800px
```

**Impact:** AI can now confidently identify when content matches each popup type

---

### ✅ Expanded Chunking Strategy with Reasoning
**Before:** Brief mention (3 lines)

**After:** Comprehensive section with:
- WHY chunking matters (token limits, quality)
- OPTIMAL chunk size (2-3 sections, ~2000 chars)
- Step-by-step chunking logic
- When to adjust (split large chunks, combine small)
- Clear output format

**Impact:** AI understands the reasoning behind chunking, not just following rules blindly

---

### ✅ Added 10 Good vs Bad Popup Examples
**Examples Cover:**
1. Comparison content (should be popup)
2. Short list (no popup needed)
3. Long prerequisites (should be popup)
4. Single quote (no popup)
5. Warning with consequences (should be popup)
6. Simple tip (no popup)
7. Multiple tips (should be popup)
8. Single spec (no popup)
9. Comprehensive specs (should be popup)
10. Single statistic (no popup)

**Each Example Shows:**
- Script excerpt
- ❌ Bad decision with reason
- ✅ Good decision with reason

**Impact:** AI learns from real scenarios when to create popups vs keep inline

---

### ✅ Clarified Popup Philosophy
**Added Guidance:**
- "Be GENEROUS with popup identification"
- "Don't artificially limit - some videos need 2, others need 10+"
- "If it helps during recording, make it a popup"
- Quantity examples by video complexity

**Impact:** AI creates more helpful popups instead of being conservative

---

### ✅ Added Popup Width Recommendations
**Per Type:**
- comparison_table: 900px (needs side-by-side space)
- checklist: 800px
- steps: 850px
- specs: 800px
- concepts: 850px
- quote: 700px (narrower for emphasis)
- example: 850px
- warning: 800px
- tip: 750px
- stats: 800px

**Impact:** Consistent, appropriate popup sizing based on content type

---

### ✅ Increased Token Budget
**Change:** 3000 → 5000 tokens

**Why:** Comprehensive popup documentation + examples requires more space

**Impact:** Room for detailed guidance without truncation

---

## 🚀 Ready for Integration

This v2.0 prompt is:
- ✅ Focused 100% on sidebar + popup planning
- ✅ Removed all obsolete presentation logic
- ✅ Has strategic persona for better decisions
- ✅ Includes detailed examples for all 10 popup types
- ✅ Provides comprehensive chunking strategy
- ✅ Has 10 good vs bad decision examples
- ✅ Clear popup width and priority guidance
- ✅ Simplified JSON output (no presentation_plan)
- ✅ Uses 5000 token budget for thorough documentation

**Next Steps:**
1. Review this enhanced prompt
2. Test with various scripts
3. Verify popup identification quality
4. Deploy to production when approved

---

## 🔄 Integration Notes for Developers

### Code Changes Required:

**In `scripts/html_generator.py`:**

```python
# UPDATE: Line ~173 - Change max_tokens
max_tokens=5000,  # Changed from 3000

# UPDATE: Remove presentation_plan handling
# Old code that checks master_plan['needs_presentation'] can be removed
# Focus only on sidebar_plan processing

# JSON output structure change:
# Before: master_plan['needs_presentation'], master_plan['presentation_plan']
# After: Only master_plan['sidebar_plan'] (needs_presentation removed)
```

### Testing Checklist:

- [ ] Test with simple tutorial (2-3 popups expected)
- [ ] Test with complex guide (6-8 popups expected)
- [ ] Test with comprehensive course (10+ popups expected)
- [ ] Verify chunking creates 2-3 sections per chunk
- [ ] Verify all 10 popup types can be identified
- [ ] Verify popup widths are appropriate
- [ ] Verify no presentation_plan in output
- [ ] Check token usage stays within 5000 limit
- [ ] Verify char_count_estimate per chunk is reasonable

---

## 📝 Version History

**v2.0** (October 21, 2025)
- Increased token limit to 5000
- Removed all presentation planning logic
- Added HTML structure strategist persona
- Enhanced popup identification with detailed examples
- Expanded chunking strategy explanation
- Added 10 good vs bad popup examples
- Simplified JSON output structure
- Added popup width recommendations
- Clarified popup philosophy (be generous)
- Made sidebar-only focus

**v1.0** (Original)
- Combined sidebar + presentation planning
- Brief popup type descriptions
- Minimal chunking explanation
- 3000 token limit
- No decision examples
- Vague popup quantity guidance
