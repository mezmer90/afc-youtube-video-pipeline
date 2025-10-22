"""
Prompt Audit Script
Comprehensive analysis of all AI/LLM prompts used throughout the application.

This script scans the codebase to find:
1. Direct OpenRouter API calls with hardcoded prompts
2. Template-based calls using load_prompt_template()
3. All variables/placeholders used
4. Context and purpose of each prompt

Output: PROMPT_AUDIT_REPORT.md - A comprehensive markdown report
"""

import ast
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from collections import defaultdict


@dataclass
class PromptUsage:
    """Represents a single usage of a prompt in the codebase"""
    file_path: str
    line_number: int
    function_name: str
    class_name: Optional[str]
    prompt_type: str  # 'template', 'hardcoded', 'direct_api'
    prompt_content: str  # Template name or actual prompt text
    variables: List[str] = field(default_factory=list)
    parameters: Dict[str, Any] = field(default_factory=dict)
    context_lines: List[str] = field(default_factory=list)
    purpose: str = ""


class PromptAuditor:
    """Analyzes Python files to find all AI prompt usages"""

    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.prompts: List[PromptUsage] = []
        self.template_files: Dict[str, str] = {}  # template_name -> content

        # Patterns to detect
        self.api_patterns = [
            'OpenRouterClient',
            'ClaudeClient',
            'PerplexityClient',
            'generate_with_prompt_template',
            'load_prompt_template',
            '_make_request',
            'chat/completions'
        ]

    def scan_codebase(self):
        """Scan all Python files in scripts/ and app/ directories"""
        print("\n" + "="*80)
        print("PROMPT AUDIT - Scanning Codebase")
        print("="*80 + "\n")

        # Directories to scan
        scan_dirs = [
            self.base_dir / 'scripts',
            self.base_dir / 'app'
        ]

        python_files = []
        for scan_dir in scan_dirs:
            if scan_dir.exists():
                python_files.extend(scan_dir.rglob('*.py'))

        print(f"Found {len(python_files)} Python files to analyze\n")

        # Also load existing prompt templates
        self._load_prompt_templates()

        # Scan each file
        for py_file in python_files:
            if '_backups' in str(py_file) or '_archived' in str(py_file):
                continue  # Skip backup directories

            self._scan_file(py_file)

        print(f"\nScan complete! Found {len(self.prompts)} prompt usages\n")

    def _load_prompt_templates(self):
        """Load all existing prompt template files"""
        prompts_dir = self.base_dir / 'prompts'
        if not prompts_dir.exists():
            return

        for prompt_file in prompts_dir.glob('*.md'):
            if prompt_file.name == 'README.md':
                continue

            template_name = prompt_file.stem
            content = prompt_file.read_text(encoding='utf-8')
            self.template_files[template_name] = content

        print(f"Loaded {len(self.template_files)} existing prompt templates")

    def _scan_file(self, file_path: Path):
        """Scan a single Python file for prompt usages"""
        try:
            content = file_path.read_text(encoding='utf-8')
            lines = content.split('\n')

            # Try to parse as AST for structured analysis
            try:
                tree = ast.parse(content)
                self._analyze_ast(tree, file_path, lines)
            except SyntaxError:
                # If AST parsing fails, fall back to regex
                self._analyze_with_regex(content, file_path, lines)

        except Exception as e:
            print(f"[WARNING] Failed to scan {file_path}: {e}")

    def _analyze_ast(self, tree: ast.AST, file_path: Path, lines: List[str]):
        """Analyze file using AST for better accuracy"""

        class PromptVisitor(ast.NodeVisitor):
            def __init__(self, auditor, file_path, lines):
                self.auditor = auditor
                self.file_path = file_path
                self.lines = lines
                self.current_class = None
                self.current_function = None

            def visit_ClassDef(self, node):
                old_class = self.current_class
                self.current_class = node.name
                self.generic_visit(node)
                self.current_class = old_class

            def visit_FunctionDef(self, node):
                old_function = self.current_function
                self.current_function = node.name
                self.generic_visit(node)
                self.current_function = old_function

            def visit_Call(self, node):
                # Check if this is a prompt-related call
                func_name = self._get_func_name(node.func)

                if 'load_prompt_template' in func_name:
                    self._handle_template_call(node)
                elif 'generate_with_prompt_template' in func_name:
                    self._handle_generate_call(node)
                elif 'chat/completions' in str(node) or 'messages' in [kw.arg for kw in node.keywords]:
                    self._handle_direct_api_call(node)

                self.generic_visit(node)

            def _get_func_name(self, node):
                """Extract function name from call node"""
                if isinstance(node, ast.Name):
                    return node.id
                elif isinstance(node, ast.Attribute):
                    return node.attr
                return ""

            def _handle_template_call(self, node):
                """Handle load_prompt_template() calls"""
                prompt_name = None
                variables = {}

                for arg in node.args:
                    if isinstance(arg, ast.Constant):
                        prompt_name = arg.value
                        break

                for kw in node.keywords:
                    if kw.arg == 'prompt_name' and isinstance(kw.value, ast.Constant):
                        prompt_name = kw.value.value
                    elif kw.arg == 'variables' and isinstance(kw.value, ast.Dict):
                        # Extract variable names
                        variables = {k.value: None for k in kw.value.keys if isinstance(k, ast.Constant)}

                if prompt_name:
                    self.auditor._add_prompt_usage(
                        file_path=self.file_path,
                        line_number=node.lineno,
                        function_name=self.current_function or "module_level",
                        class_name=self.current_class,
                        prompt_type='template',
                        prompt_content=prompt_name,
                        variables=list(variables.keys()),
                        context_lines=self._get_context(node.lineno)
                    )

            def _handle_generate_call(self, node):
                """Handle generate_with_prompt_template() calls"""
                prompt_name = None
                variables = {}
                parameters = {}

                for kw in node.keywords:
                    if kw.arg == 'prompt_name' and isinstance(kw.value, ast.Constant):
                        prompt_name = kw.value.value
                    elif kw.arg == 'variables' and isinstance(kw.value, ast.Dict):
                        variables = {k.value: None for k in kw.value.keys if isinstance(k, ast.Constant)}
                    elif kw.arg in ['max_tokens', 'temperature']:
                        if isinstance(kw.value, ast.Constant):
                            parameters[kw.arg] = kw.value.value

                if prompt_name:
                    self.auditor._add_prompt_usage(
                        file_path=self.file_path,
                        line_number=node.lineno,
                        function_name=self.current_function or "module_level",
                        class_name=self.current_class,
                        prompt_type='template',
                        prompt_content=prompt_name,
                        variables=list(variables.keys()),
                        parameters=parameters,
                        context_lines=self._get_context(node.lineno)
                    )

            def _handle_direct_api_call(self, node):
                """Handle direct API calls with hardcoded prompts"""
                # Look for message content in the call
                for kw in node.keywords:
                    if kw.arg == 'messages' and isinstance(kw.value, ast.List):
                        # Try to extract prompt content
                        self.auditor._add_prompt_usage(
                            file_path=self.file_path,
                            line_number=node.lineno,
                            function_name=self.current_function or "module_level",
                            class_name=self.current_class,
                            prompt_type='direct_api',
                            prompt_content="[Direct API call - see code]",
                            context_lines=self._get_context(node.lineno, radius=10)
                        )

            def _get_context(self, line_number, radius=5):
                """Get surrounding lines for context"""
                start = max(0, line_number - radius - 1)
                end = min(len(self.lines), line_number + radius)
                return self.lines[start:end]

        visitor = PromptVisitor(self, file_path, lines)
        visitor.visit(tree)

    def _analyze_with_regex(self, content: str, file_path: Path, lines: List[str]):
        """Fallback: analyze using regex patterns"""

        # Pattern 1: load_prompt_template calls
        template_pattern = r'load_prompt_template\s*\(\s*["\']([^"\']+)["\']'
        for match in re.finditer(template_pattern, content):
            line_num = content[:match.start()].count('\n') + 1
            template_name = match.group(1)

            self._add_prompt_usage(
                file_path=file_path,
                line_number=line_num,
                function_name=self._find_function_name(lines, line_num),
                class_name=None,
                prompt_type='template',
                prompt_content=template_name,
                context_lines=lines[max(0, line_num-3):min(len(lines), line_num+3)]
            )

        # Pattern 2: generate_with_prompt_template calls
        generate_pattern = r'generate_with_prompt_template\s*\(\s*prompt_name\s*=\s*["\']([^"\']+)["\']'
        for match in re.finditer(generate_pattern, content):
            line_num = content[:match.start()].count('\n') + 1
            template_name = match.group(1)

            self._add_prompt_usage(
                file_path=file_path,
                line_number=line_num,
                function_name=self._find_function_name(lines, line_num),
                class_name=None,
                prompt_type='template',
                prompt_content=template_name,
                context_lines=lines[max(0, line_num-3):min(len(lines), line_num+3)]
            )

    def _find_function_name(self, lines: List[str], line_num: int) -> str:
        """Find the function name containing the given line"""
        for i in range(line_num - 1, -1, -1):
            line = lines[i].strip()
            if line.startswith('def '):
                func_match = re.match(r'def\s+(\w+)', line)
                if func_match:
                    return func_match.group(1)
        return "unknown"

    def _add_prompt_usage(self, **kwargs):
        """Add a prompt usage to the list"""
        usage = PromptUsage(**kwargs)

        # Infer purpose from function name and class name
        purpose = self._infer_purpose(usage)
        usage.purpose = purpose

        # Extract variables from template if available
        if usage.prompt_type == 'template' and usage.prompt_content in self.template_files:
            template_content = self.template_files[usage.prompt_content]
            template_vars = re.findall(r'\{([A-Z_]+)\}', template_content)
            usage.variables.extend([v for v in template_vars if v not in usage.variables])

        self.prompts.append(usage)

    def _infer_purpose(self, usage: PromptUsage) -> str:
        """Infer the purpose of a prompt from context"""
        context = f"{usage.class_name or ''} {usage.function_name} {usage.file_path}".lower()

        if 'trend' in context:
            return "Trends Analysis"
        elif 'cluster' in context:
            return "Cluster Generation"
        elif 'topic' in context:
            return "Topics Generation"
        elif 'research' in context:
            return "Research & Web Scraping"
        elif 'script' in context:
            return "Script Generation"
        elif 'prerequisite' in context:
            return "Prerequisites Extraction"
        elif 'recording' in context:
            return "Recording Guide"
        elif 'metadata' in context:
            return "Metadata Generation"
        elif 'gamma' in context or 'presentation' in context:
            return "Gamma Presentation"
        else:
            return "Other/Unknown"

    def generate_report(self, output_path: Path):
        """Generate comprehensive markdown report"""

        # Group prompts by purpose
        by_purpose = defaultdict(list)
        for prompt in self.prompts:
            by_purpose[prompt.purpose].append(prompt)

        # Generate report
        report = self._generate_markdown_report(by_purpose)

        # Write to file
        output_path.write_text(report, encoding='utf-8')
        print(f"\n{'='*80}")
        print(f"Report generated: {output_path}")
        print(f"{'='*80}\n")

    def _generate_markdown_report(self, by_purpose: Dict[str, List[PromptUsage]]) -> str:
        """Generate markdown content for the report"""

        lines = []

        # Header
        lines.append("# PROMPT AUDIT REPORT")
        lines.append("")
        lines.append(f"**Generated:** {self._get_timestamp()}")
        lines.append("")
        lines.append("This report documents all AI/LLM prompt usages throughout the application.")
        lines.append("")

        # Executive Summary
        lines.append("## Executive Summary")
        lines.append("")
        lines.append(f"- **Total Prompt Usages:** {len(self.prompts)}")
        lines.append(f"- **Existing Templates:** {len(self.template_files)}")
        lines.append(f"- **Template-Based Calls:** {sum(1 for p in self.prompts if p.prompt_type == 'template')}")
        lines.append(f"- **Direct API Calls:** {sum(1 for p in self.prompts if p.prompt_type == 'direct_api')}")
        lines.append("")

        lines.append("### Breakdown by Feature:")
        lines.append("")
        for purpose in sorted(by_purpose.keys()):
            count = len(by_purpose[purpose])
            lines.append(f"- **{purpose}:** {count} usages")
        lines.append("")

        # Template Status
        lines.append("## Existing Prompt Templates")
        lines.append("")
        if self.template_files:
            for template_name in sorted(self.template_files.keys()):
                content = self.template_files[template_name]
                variables = re.findall(r'\{([A-Z_]+)\}', content)
                unique_vars = sorted(set(variables))

                lines.append(f"### `{template_name}.md`")
                lines.append("")
                if unique_vars:
                    lines.append(f"**Variables:** `{', '.join(unique_vars)}`")
                else:
                    lines.append("**Variables:** None")
                lines.append("")

                # Count usages
                usage_count = sum(1 for p in self.prompts if p.prompt_content == template_name)
                lines.append(f"**Used in:** {usage_count} locations")
                lines.append("")
        else:
            lines.append("*No template files found*")
            lines.append("")

        # Detailed breakdown by purpose
        lines.append("---")
        lines.append("")
        lines.append("## Detailed Breakdown by Feature")
        lines.append("")

        for purpose in sorted(by_purpose.keys()):
            prompts = by_purpose[purpose]

            lines.append(f"## {purpose}")
            lines.append("")
            lines.append(f"**Total usages:** {len(prompts)}")
            lines.append("")

            for i, prompt in enumerate(prompts, 1):
                lines.append(f"### {i}. {prompt.function_name}()")
                lines.append("")
                lines.append(f"- **File:** `{prompt.file_path}`:{prompt.line_number}")
                if prompt.class_name:
                    lines.append(f"- **Class:** `{prompt.class_name}`")
                lines.append(f"- **Type:** {prompt.prompt_type}")

                if prompt.prompt_type == 'template':
                    lines.append(f"- **Template:** `{prompt.prompt_content}.md`")
                    if prompt.prompt_content in self.template_files:
                        lines.append(f"  - ✅ Template exists")
                    else:
                        lines.append(f"  - ⚠️ Template MISSING")
                else:
                    lines.append(f"- **Prompt:** {prompt.prompt_content}")

                if prompt.variables:
                    lines.append(f"- **Variables:** `{', '.join(sorted(set(prompt.variables)))}`")

                if prompt.parameters:
                    lines.append(f"- **Parameters:**")
                    for key, value in prompt.parameters.items():
                        lines.append(f"  - `{key}`: {value}")

                # Context snippet
                if prompt.context_lines:
                    lines.append("")
                    lines.append("**Code Context:**")
                    lines.append("```python")
                    for line in prompt.context_lines[:10]:  # Limit to 10 lines
                        lines.append(line.rstrip())
                    lines.append("```")

                lines.append("")
                lines.append("**Recommended Action:**")
                if prompt.prompt_type == 'template':
                    if prompt.prompt_content in self.template_files:
                        lines.append("- ✅ Already using template system - review and optimize prompt")
                    else:
                        lines.append("- ❌ Create missing template file")
                elif prompt.prompt_type == 'direct_api':
                    lines.append("- 🔄 Convert to template-based system")
                else:
                    lines.append("- ⚠️ Investigate hardcoded prompt")

                lines.append("")
                lines.append("---")
                lines.append("")

        # Recommendations
        lines.append("## Recommendations")
        lines.append("")

        missing_templates = [p for p in self.prompts if p.prompt_type == 'template' and p.prompt_content not in self.template_files]
        direct_calls = [p for p in self.prompts if p.prompt_type == 'direct_api']

        lines.append("### Priority 1: Missing Templates")
        lines.append("")
        if missing_templates:
            missing_names = sorted(set(p.prompt_content for p in missing_templates))
            for name in missing_names:
                lines.append(f"- Create `prompts/{name}.md`")
            lines.append("")
        else:
            lines.append("✅ All referenced templates exist!")
            lines.append("")

        lines.append("### Priority 2: Convert Direct API Calls")
        lines.append("")
        if direct_calls:
            lines.append(f"Found {len(direct_calls)} direct API calls that should use templates:")
            lines.append("")
            for call in direct_calls:
                lines.append(f"- `{call.file_path}:{call.line_number}` in `{call.function_name}()`")
            lines.append("")
        else:
            lines.append("✅ No direct API calls found - all using template system!")
            lines.append("")

        lines.append("### Priority 3: Prompt Optimization")
        lines.append("")
        lines.append("Review existing templates for:")
        lines.append("- Variable consistency")
        lines.append("- Clear instructions")
        lines.append("- Example outputs")
        lines.append("- Error handling")
        lines.append("")

        return "\n".join(lines)

    def _get_timestamp(self):
        """Get current timestamp"""
        from datetime import datetime
        return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def main():
    """Main entry point"""
    base_dir = Path(__file__).parent.parent

    auditor = PromptAuditor(base_dir)
    auditor.scan_codebase()

    # Generate report
    report_path = base_dir / 'PROMPT_AUDIT_REPORT.md'
    auditor.generate_report(report_path)

    print("✅ Audit complete!")
    print(f"📄 Review the report: {report_path}")


if __name__ == '__main__':
    main()
