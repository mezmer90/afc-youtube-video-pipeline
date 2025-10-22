# 📝 AI Prompts - YouTube Video Pipeline Engine

This folder contains all AI prompts used throughout the video creation pipeline. You can edit these prompts directly without touching any Python code.

## 📁 Prompt Files

### Research Phase
- **`research_prompt.md`** - Main research generation prompt
- Uses variables: `{{TOPIC}}`, `{{KEYWORDS}}`, `{{EXCLUSIONS}}`

### Script Generation Phase
- **`script_tutorial_prompt.md`** - Tutorial-style video scripts
- **`script_review_prompt.md`** - Tool review video scripts
- **`script_comparison_prompt.md`** - Comparison video scripts
- **`script_listicle_prompt.md`** - "Top 10 Tools" listicle scripts
- Uses variables: `{{TOPIC}}`, `{{RESEARCH}}`, `{{DURATION}}`, `{{NEGATIVE_PROMPTS}}`

### Metadata Generation Phase
- **`metadata_prompt.md`** - YouTube title, description, tags generation
- Uses variables: `{{TOPIC}}`, `{{SCRIPT}}`, `{{CHANNEL_INFO}}`

## ✏️ How to Edit Prompts

1. Open any `.md` file in this folder
2. Edit the prompt text (keep the `{{VARIABLE}}` placeholders intact)
3. Save the file
4. Next time you run the pipeline, it will use your updated prompt

## 🔧 Template Variables

These variables are automatically replaced when the prompt is used:

- `{{TOPIC}}` - The video topic/title
- `{{KEYWORDS}}` - Related keywords from research
- `{{RESEARCH}}` - Full research markdown content
- `{{DURATION}}` - Target video duration (e.g., "15-20 minutes")
- `{{NEGATIVE_PROMPTS}}` - Things to avoid/exclude
- `{{EXCLUSIONS}}` - Global exclusion list (topics, tools, keywords)
- `{{SCRIPT}}` - Video script content
- `{{CHANNEL_INFO}}` - YouTube channel preset (name, links, style)

## 💡 Tips for Writing Good Prompts

1. **Be specific** - Clearly define what you want the AI to generate
2. **Include examples** - Show the AI the format/style you want
3. **Set constraints** - Specify length, tone, structure
4. **Use your brand voice** - Match your channel's personality
5. **Test and iterate** - Try different prompts, see what works best

## 🚀 Example Customization

**Before:**
```
Generate a comprehensive research document about {{TOPIC}}.
```

**After (more specific):**
```
Generate a comprehensive research document about {{TOPIC}} for business owners who want practical, actionable insights. Focus on:
- Real-world use cases
- Pricing comparison
- Ease of use for non-technical users
- ROI and time savings

Avoid overly technical jargon and focus on practical applications.
```

## ⚠️ Important Notes

- **DO NOT** remove `{{VARIABLE}}` placeholders - the system needs these
- **DO NOT** rename these files - Python scripts reference them by name
- **DO** experiment with different phrasings to get better AI output
- **DO** save backups before making major changes

---

**Need help?** Check the main documentation or reach out!
