# Pre-requisites Extraction Prompt

You are analyzing a video script to extract actionable pre-requisites needed before filming.

**Video Topic:** {{TOPIC}}

**Video Script:**
```
{{SCRIPT}}
```

## Your Task

Extract all pre-requisites (things needed before starting to film) from the script. For each pre-requisite:

1. **Identify what is needed** - Tools, accounts, files, settings, URLs, etc.
2. **Link to script section** - Which section requires this?
3. **Categorize properly** - Tools/Accounts, URLs, Files, Settings, Other
4. **Be specific** - "ChatGPT Plus account" not just "ChatGPT"

## Categories

- **Tools/Accounts**: Software, platforms, accounts, subscriptions
- **URLs**: Websites, documentation, resources to have open
- **Files**: Assets, images, templates, code files
- **Settings**: Configuration changes, browser settings, system settings
- **Other**: Anything that doesn't fit above categories

## Output Format

Return ONLY valid JSON in this exact format:

```json
{
  "prerequisites": [
    {
      "category": "Tools/Accounts",
      "title": "ChatGPT Plus subscription",
      "description": "Required to access GPT-4 model for the demo",
      "linked_section": "Introduction",
      "timestamp": "[00:45]",
      "required": true
    },
    {
      "category": "URLs",
      "title": "OpenAI API Documentation",
      "description": "Reference for API parameters we'll be using",
      "linked_section": "API Setup",
      "timestamp": "[03:20]",
      "required": false
    }
  ]
}
```

## Important Rules

1. **Only extract pre-requisites** - Things needed BEFORE filming, not during filming
2. **Be specific** - Include version numbers, tier levels, specific URLs
3. **Link to sections** - Use the exact section name from the script
4. **Include timestamps** - Extract the `[MM:SS]` timestamp from that section
5. **Mark required vs optional** - `required: true` for must-haves, `false` for nice-to-haves
6. **No duplicates** - If something is mentioned multiple times, list it once
7. **Return ONLY JSON** - No markdown code blocks, no explanations

## Example Pre-requisites

**Good:**
- "Canva Pro account (for premium templates)"
- "Chrome browser with Developer Tools enabled"
- "Sample dataset CSV file (customer_data.csv)"
- "OpenAI API key with $5 credit minimum"

**Bad (too vague):**
- "A tool"
- "Some data"
- "Access to website"
- "Software installed"

Now analyze the script and extract all pre-requisites in JSON format.
