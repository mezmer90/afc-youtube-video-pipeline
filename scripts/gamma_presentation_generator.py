"""
Gamma Presentation Generator for YouTube Video Pipeline Engine
Generates professional presentations using Gamma AI API with Claude AI pre-planning
"""

from pathlib import Path
from typing import Optional, Dict, Any, List
import json
import time
import requests
from datetime import datetime

from scripts.config import get_workspace_config_path
from scripts.api_client import OpenRouterClient
from scripts.project_manager import ProjectManager
from scripts.utils import read_markdown, read_json, write_json, get_date, load_prompt_template


class GammaPresentationGenerator:
    """
    Generates professional presentations using Gamma AI with Claude AI decision layer.
    All planning and decision-making is done by Claude API before sending to Gamma.
    """

    def __init__(self):
        """Initialize Gamma presentation generator"""
        self.api_client = OpenRouterClient(require_api_key=False)
        self.project_manager = ProjectManager()

        # Load Gamma configuration
        self.gamma_config = self._load_gamma_config()

        print("[OK] Gamma presentation generator initialized")

    def _load_gamma_config(self) -> Dict[str, Any]:
        """Load Gamma API configuration from workspace"""
        config_path = get_workspace_config_path('gamma-config.json')
        config = read_json(config_path, default={})

        if not config.get('api_key'):
            print("[WARNING] Gamma API key not configured. Please configure in Settings.")

        return config

    def generate_presentation(
        self,
        project_id: str,
        custom_instructions: Optional[str] = None,
        progress_callback: Optional[callable] = None,
        presentation_length: str = "standard"
    ) -> Dict[str, Any]:
        """
        Generate presentation using Gamma AI with Claude pre-planning.

        Args:
            project_id: Project ID
            custom_instructions: Additional instructions for generation
            progress_callback: Function to call with progress updates
            presentation_length: Desired presentation length:
                - "quick": 10-15 slides (5-10 min talk)
                - "short": 15-25 slides (10-15 min talk)
                - "standard": 25-40 slides (15-25 min talk)
                - "comprehensive": 40-60 slides (25-40 min talk)
                - "ultra": 60-75 slides (40+ min talk)

        Returns:
            dict: Result with success status, files, and metadata
        """
        print(f"\n{'='*80}")
        print(f"Generating Gamma AI Presentation: {project_id}")
        print(f"{'='*80}\n")

        # Validate Gamma API key
        if not self.gamma_config.get('api_key'):
            return {
                'success': False,
                'error': 'Gamma API key not configured. Please add it in Settings.'
            }

        # Load project
        project_data = self.project_manager.get_project(project_id)
        if not project_data:
            return {
                'success': False,
                'error': f'Project not found: {project_id}'
            }

        # Check if script exists
        project_dir = self.project_manager.get_project_dir(project_id)
        script_path = project_dir / 'script.md'

        if not script_path.exists():
            return {
                'success': False,
                'error': 'Script file not found. Generate script first.'
            }

        # Load script
        script_content = read_markdown(script_path)
        script_length = len(script_content)

        print(f"[OK] Project: {project_data['title']}")
        print(f"[OK] Script length: {script_length:,} characters")
        print(f"[OK] Subscription: {self.gamma_config.get('subscription', 'pro').upper()}")
        print(f"[OK] Image model: {self.gamma_config.get('image_model', 'flux-1-pro')}")

        try:
            # Step 1: AI Pre-Planning Phase
            if progress_callback:
                progress_callback({
                    'stage': 'planning',
                    'message': 'Analyzing script and planning presentation structure...',
                    'progress': 10
                })

            print("\n[PHASE 1] AI Pre-Planning with Claude...")
            print("="*60)

            plan = self._ai_preplanning(
                project_data=project_data,
                script_content=script_content,
                custom_instructions=custom_instructions,
                presentation_length=presentation_length
            )

            if not plan.get('success'):
                return {
                    'success': False,
                    'error': f"AI planning failed: {plan.get('error', 'Unknown error')}"
                }

            print(f"[OK] Presentation plan created")
            print(f"[OK] Format: {plan['format']}")
            print(f"[OK] Dimensions: {plan['dimensions']}")
            print(f"[OK] Cards: {plan['cards_num']}")
            print(f"[OK] Tone: {plan['tone']}")
            print(f"[OK] Image style: {plan['image_style']}")

            # Step 2: Create Gamma Generation
            if progress_callback:
                progress_callback({
                    'stage': 'generating',
                    'message': 'Sending to Gamma AI for generation...',
                    'progress': 30
                })

            print("\n[PHASE 2] Creating Gamma Generation...")
            print("="*60)

            generation_id = self._create_gamma_generation(plan)

            if not generation_id:
                return {
                    'success': False,
                    'error': 'Failed to create Gamma generation'
                }

            print(f"[OK] Generation created: {generation_id}")

            # Step 3: Poll for Completion (10-minute timeout)
            if progress_callback:
                progress_callback({
                    'stage': 'polling',
                    'message': 'Waiting for Gamma to complete generation...',
                    'progress': 40
                })

            print("\n[PHASE 3] Waiting for Completion (up to 10 minutes)...")
            print("="*60)

            result = self._poll_generation_status(
                generation_id=generation_id,
                timeout_minutes=10,
                progress_callback=progress_callback
            )

            if not result.get('success'):
                return {
                    'success': False,
                    'error': f"Generation failed: {result.get('error', 'Unknown error')}"
                }

            print(f"[OK] Generation completed!")
            print(f"[OK] Gamma URL: {result['gamma_url']}")

            # Step 4: Download Exports (PDF and PPTX)
            if progress_callback:
                progress_callback({
                    'stage': 'downloading',
                    'message': 'Downloading PDF and PPTX exports...',
                    'progress': 90
                })

            print("\n[PHASE 4] Downloading Exports...")
            print("="*60)

            export_files = self._download_exports(
                project_dir=project_dir,
                pdf_url=result.get('pdf_url'),
                pptx_url=result.get('pptx_url')
            )

            # Step 5: Update Usage Statistics
            self._update_usage_stats(
                credits_used=plan.get('estimated_credits', 0),
                generation_id=generation_id,
                project_id=project_id
            )

            # Save generation metadata
            metadata = {
                'generation_id': generation_id,
                'gamma_url': result['gamma_url'],
                'pdf_file': export_files.get('pdf'),
                'pptx_file': export_files.get('pptx'),
                'generated_date': get_date(),
                'project_id': project_id,
                'plan': plan,
                'credits_used': plan.get('estimated_credits', 0)
            }

            metadata_path = project_dir / 'gamma_presentation.json'
            write_json(metadata_path, metadata)

            if progress_callback:
                progress_callback({
                    'stage': 'completed',
                    'message': 'Presentation generated successfully!',
                    'progress': 100
                })

            print("\n" + "="*80)
            print("[OK] Gamma Presentation Generated Successfully!")
            print("="*80)
            print(f"Gamma URL: {result['gamma_url']}")
            if export_files.get('pdf'):
                print(f"PDF File: {export_files['pdf']}")
            if export_files.get('pptx'):
                print(f"PPTX File: {export_files['pptx']}")
            print(f"Credits Used: {plan.get('estimated_credits', 0)}")
            print("="*80 + "\n")

            return {
                'success': True,
                'gamma_url': result['gamma_url'],
                'pdf_file': export_files.get('pdf'),
                'pptx_file': export_files.get('pptx'),
                'generation_id': generation_id,
                'credits_used': plan.get('estimated_credits', 0),
                'plan': plan
            }

        except Exception as e:
            print(f"\n[ERROR] Presentation generation failed: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def _ai_preplanning(
        self,
        project_data: Dict[str, Any],
        script_content: str,
        custom_instructions: Optional[str] = None,
        presentation_length: str = "standard"
    ) -> Dict[str, Any]:
        """
        Use Claude AI to analyze script and make ALL decisions before Gamma API call.
        Handles large scripts by splitting across multiple calls with context continuity.
        """
        print("[AI Planning] Analyzing script and making presentation decisions...")
        print(f"[AI Planning] Presentation length preference: {presentation_length.upper()}")

        # Get subscription limits
        subscription = self.gamma_config.get('subscription', 'pro')
        base_max_cards = 60 if subscription == 'pro' else 75

        # Adjust max_cards based on presentation_length preference
        length_multipliers = {
            "quick": 0.25,       # 10-15 slides (15 max for pro, 19 for others)
            "short": 0.5,        # 15-25 slides (30 max for pro, 37 for others)
            "standard": 0.75,    # 25-40 slides (45 max for pro, 56 for others)
            "comprehensive": 1.0, # 40-60 slides (60 max for pro, 75 for others)
            "ultra": 1.25        # 60-75 slides (75 max for pro, 93 for others - capped at subscription limit)
        }
        multiplier = length_multipliers.get(presentation_length.lower(), 0.75)
        max_cards = min(int(base_max_cards * multiplier), base_max_cards if presentation_length.lower() != "ultra" else 75)

        print(f"[AI Planning] Max cards adjusted to {max_cards} based on '{presentation_length}' length")

        # Check if script needs to be split
        script_length = len(script_content)
        needs_splitting = script_length > 15000  # Split if over 15k chars

        if needs_splitting:
            print(f"[AI Planning] Large script detected ({script_length:,} chars)")
            print("[AI Planning] Will use multi-part analysis with context continuity")
            return self._multipart_ai_planning(
                project_data=project_data,
                script_content=script_content,
                max_cards=max_cards,
                custom_instructions=custom_instructions,
                presentation_length=presentation_length
            )
        else:
            print(f"[AI Planning] Standard script size ({script_length:,} chars)")
            return self._single_part_ai_planning(
                project_data=project_data,
                script_content=script_content,
                max_cards=max_cards,
                custom_instructions=custom_instructions,
                presentation_length=presentation_length
            )

    def _single_part_ai_planning(
        self,
        project_data: Dict[str, Any],
        script_content: str,
        max_cards: int,
        custom_instructions: Optional[str] = None,
        presentation_length: str = "standard"
    ) -> Dict[str, Any]:
        """Single AI call for standard-sized scripts"""

        planning_prompt = self._build_planning_prompt(
            project_title=project_data['title'],
            script_content=script_content,
            max_cards=max_cards,
            image_model=self.gamma_config.get('image_model', 'flux-1-pro'),
            custom_instructions=custom_instructions,
            is_multipart=False,
            presentation_length=presentation_length
        )

        try:
            print("[AI] Calling Claude API for presentation planning...")
            response = self.api_client.generate(
                prompt=planning_prompt,
                max_tokens=3000,
                temperature=0.7
            )

            plan = self._parse_planning_response(response)

            if plan:
                # Add script content as text for Gamma API
                plan['text'] = script_content
                plan['success'] = True
                return plan
            else:
                return {
                    'success': False,
                    'error': 'Failed to parse AI planning response'
                }

        except Exception as e:
            return {
                'success': False,
                'error': f'AI planning failed: {str(e)}'
            }

    def _multipart_ai_planning(
        self,
        project_data: Dict[str, Any],
        script_content: str,
        max_cards: int,
        custom_instructions: Optional[str] = None,
        presentation_length: str = "standard"
    ) -> Dict[str, Any]:
        """
        Multi-part AI analysis for large scripts with context continuity.
        Each part knows about the others to maintain coherent decision-making.
        """
        print("[AI Multi-Part] Splitting large script into coherent parts...")

        # Split script into chunks (roughly 12k chars each with overlap)
        chunks = self._split_script_intelligently(script_content, chunk_size=12000, overlap=1000)

        print(f"[AI Multi-Part] Script split into {len(chunks)} parts")

        # Analyze each part with context about the whole
        part_analyses = []

        for i, chunk in enumerate(chunks, 1):
            print(f"[AI Multi-Part] Analyzing part {i}/{len(chunks)}...")

            planning_prompt = self._build_planning_prompt(
                project_title=project_data['title'],
                script_content=chunk,
                max_cards=max_cards,
                image_model=self.gamma_config.get('image_model', 'flux-1-pro'),
                custom_instructions=custom_instructions,
                is_multipart=True,
                part_number=i,
                total_parts=len(chunks),
                presentation_length=presentation_length
            )

            try:
                response = self.api_client.generate(
                    prompt=planning_prompt,
                    max_tokens=2000,
                    temperature=0.7
                )

                part_analysis = self._parse_planning_response(response)
                if part_analysis:
                    part_analyses.append(part_analysis)

                # Rate limiting - wait 1 second between calls
                if i < len(chunks):
                    time.sleep(1)

            except Exception as e:
                print(f"[ERROR] Part {i} analysis failed: {e}")
                continue

        if not part_analyses:
            return {
                'success': False,
                'error': 'All multi-part analyses failed'
            }

        # Synthesize final plan from all parts
        print("[AI Multi-Part] Synthesizing final presentation plan...")
        final_plan = self._synthesize_multipart_plan(part_analyses, script_content, max_cards)

        final_plan['success'] = True
        return final_plan

    def _split_script_intelligently(self, script: str, chunk_size: int = 12000, overlap: int = 1000) -> List[str]:
        """
        Split script into chunks at natural boundaries (section headers).
        Includes overlap to maintain context continuity.
        """
        # Try to split at ## headers for natural boundaries
        sections = []
        current_chunk = ""

        lines = script.split('\n')

        for line in lines:
            if line.startswith('## ') and len(current_chunk) > chunk_size:
                # Save current chunk
                sections.append(current_chunk)
                # Start new chunk with overlap (last 1000 chars)
                current_chunk = current_chunk[-overlap:] + '\n' + line + '\n'
            else:
                current_chunk += line + '\n'

        # Add final chunk
        if current_chunk:
            sections.append(current_chunk)

        return sections

    def _synthesize_multipart_plan(
        self,
        part_analyses: List[Dict],
        full_script: str,
        max_cards: int
    ) -> Dict[str, Any]:
        """Synthesize final plan from multiple part analyses"""

        # Take format/dimensions from first part (should be consistent)
        final_plan = {
            'format': part_analyses[0].get('format', 'presentation'),
            'dimensions': part_analyses[0].get('dimensions', '16x9').replace(':', 'x'),  # Safety: convert 16:9 -> 16x9 if AI uses old format
            'tone': part_analyses[0].get('tone', 'professional'),
            'audience': part_analyses[0].get('audience', 'general'),
        }

        # Average cards from all parts (but respect max)
        avg_cards = sum(p.get('cards_num', 30) for p in part_analyses) // len(part_analyses)
        final_plan['cards_num'] = min(avg_cards, max_cards)

        # Take image decisions from all parts (most common choices)
        image_models = [p.get('image_model') for p in part_analyses if p.get('image_model')]
        final_plan['image_model'] = max(set(image_models), key=image_models.count) if image_models else self.gamma_config.get('image_model', 'flux-1-pro')

        image_styles = [p.get('image_style') for p in part_analyses if p.get('image_style')]
        final_plan['image_style'] = max(set(image_styles), key=image_styles.count) if image_styles else 'professional'

        # Use full script as text
        final_plan['text'] = full_script[:100000]  # Gamma API limit

        # Estimate credits (sum of all parts)
        final_plan['estimated_credits'] = sum(p.get('estimated_credits', 0) for p in part_analyses)

        return final_plan

    def _build_planning_prompt(
        self,
        project_title: str,
        script_content: str,
        max_cards: int,
        image_model: str,
        custom_instructions: Optional[str],
        is_multipart: bool,
        part_number: int = 1,
        total_parts: int = 1,
        presentation_length: str = "standard"
    ) -> str:
        """Build AI planning prompt"""

        multipart_context = ""
        if is_multipart:
            multipart_context = f"""
IMPORTANT: This is part {part_number} of {total_parts} of a large script.
You are analyzing this section to help make decisions for the COMPLETE presentation.
Keep context continuity in mind - this is part of a larger whole.
"""

        # Length guidance for Claude
        length_guidance = {
            "quick": "Target 10-15 slides for a 5-10 minute presentation.",
            "short": "Target 15-25 slides for a 10-15 minute presentation.",
            "standard": "Target 25-40 slides for a 15-25 minute presentation.",
            "comprehensive": "Target 40-60 slides for a 25-40 minute presentation.",
            "ultra": "Target 60-75 slides for a 40+ minute presentation."
        }
        length_instruction = length_guidance.get(presentation_length.lower(), length_guidance["standard"])

        prompt = load_prompt_template('gamma_presentation_planning_prompt', {
            'PROJECT_TITLE': project_title,
            'SCRIPT_CONTENT': script_content,
            'MAX_CARDS': str(max_cards),
            'IMAGE_MODEL': image_model,
            'CUSTOM_INSTRUCTIONS': custom_instructions if custom_instructions else 'None',
            'PRESENTATION_LENGTH': presentation_length,
            'IS_MULTIPART': str(is_multipart),
            'PART_NUMBER': str(part_number) if is_multipart else '',
            'TOTAL_PARTS': str(total_parts) if is_multipart else ''
        })

        return prompt

    def _parse_planning_response(self, response: str) -> Optional[Dict[str, Any]]:
        """Parse AI planning response"""
        try:
            # Try to extract JSON from response
            import re
            json_match = re.search(r'\{[\s\S]+\}', response)
            if json_match:
                json_str = json_match.group(0)
                plan = json.loads(json_str)

                # Validate required fields
                required = ['format', 'dimensions', 'cards_num', 'tone']
                if all(field in plan for field in required):
                    return plan

            print(f"[WARNING] Failed to parse AI response as JSON")
            return None

        except json.JSONDecodeError as e:
            print(f"[ERROR] JSON decode error: {e}")
            return None

    def _create_gamma_generation(self, plan: Dict[str, Any]) -> Optional[str]:
        """Create Gamma generation using the AI-planned parameters"""

        api_key = self.gamma_config.get('api_key')
        if not api_key:
            print("[ERROR] Gamma API key not configured")
            return None

        url = 'https://public-api.gamma.app/v0.2/generations'
        headers = {
            'X-API-KEY': api_key,
            'Content-Type': 'application/json'
        }

        # Build payload from AI plan according to Gamma API spec
        # FULL POWER MODE: Generate complete presentations with all cards
        testing_mode = False  # Set to True to limit to 2 cards for testing

        # Enforce subscription limits (Pro: 60 cards, Ultra: 75 cards)
        subscription = self.gamma_config.get('subscription', 'pro')
        max_cards_limit = 60 if subscription == 'pro' else 75

        # Get planned cards and enforce limit
        planned_cards = plan.get('cards_num', 30)
        cards_num = 2 if testing_mode else min(planned_cards, max_cards_limit)

        # Log warning if plan exceeded subscription limit
        if planned_cards > max_cards_limit and not testing_mode:
            print(f"[WARNING] AI planned {planned_cards} cards, but {subscription.upper()} subscription limits to {max_cards_limit} cards")
            print(f"[WARNING] Adjusted to {cards_num} cards to comply with subscription limits")

        payload = {
            'inputText': plan.get('text', ''),
            'textMode': 'generate',
            'format': plan.get('format', 'presentation'),
            'numCards': cards_num,
            'textOptions': {
                'tone': plan.get('tone', 'professional'),
                'audience': plan.get('audience', 'general')
            },
            'imageOptions': {
                'source': 'aiGenerated',
                'model': plan.get('image_model', self.gamma_config.get('image_model', 'flux-1-pro')),
                'style': plan.get('image_style', 'professional')
            },
            'cardOptions': {
                'dimensions': plan.get('dimensions', '16x9').replace(':', 'x')  # Safety: convert 16:9 -> 16x9 if needed
            }
        }

        # Add export format if enabled (prioritize PDF if both enabled)
        if self.gamma_config.get('export_pdf', True):
            payload['exportAs'] = 'pdf'
        elif self.gamma_config.get('export_pptx', True):
            payload['exportAs'] = 'pptx'

        print(f"[Gamma API] Creating generation...")
        if testing_mode:
            print(f"[TESTING MODE] Limited to {cards_num} cards (originally planned: {plan.get('cards_num', 30)})")
        print(f"[Gamma API] Payload: {json.dumps(payload, indent=2)}")

        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)

            if response.status_code == 200 or response.status_code == 201:
                result = response.json()
                print(f"[Gamma API] Full response: {json.dumps(result, indent=2)}")
                generation_id = result.get('generationId')  # API returns 'generationId' not 'id'

                if not generation_id:
                    print(f"[Gamma API] [ERROR] Response missing 'generationId' field!")
                    print(f"[Gamma API] Response keys: {list(result.keys())}")
                    return None

                # Log warnings if present
                if result.get('warnings'):
                    print(f"[Gamma API] [WARNING] {result['warnings']}")

                print(f"[Gamma API] [OK] Generation created: {generation_id}")
                return generation_id
            else:
                print(f"[Gamma API] [ERROR] Status {response.status_code}: {response.text}")
                return None

        except Exception as e:
            print(f"[Gamma API] [ERROR] Request failed: {e}")
            return None

    def _poll_generation_status(
        self,
        generation_id: str,
        timeout_minutes: int = 10,
        progress_callback: Optional[callable] = None
    ) -> Dict[str, Any]:
        """
        Poll Gamma API for generation status with extended timeout.

        Args:
            generation_id: Gamma generation ID
            timeout_minutes: Maximum time to wait (default 10 minutes)
            progress_callback: Optional callback for progress updates

        Returns:
            dict: Result with success status and URLs
        """
        api_key = self.gamma_config.get('api_key')
        url = f'https://public-api.gamma.app/v0.2/generations/{generation_id}'
        headers = {
            'X-API-KEY': api_key
        }

        start_time = time.time()
        timeout_seconds = timeout_minutes * 60
        poll_interval = 5  # Poll every 5 seconds as recommended

        print(f"[Polling] Starting (timeout: {timeout_minutes} minutes)")

        iteration = 0
        while True:
            iteration += 1
            elapsed = time.time() - start_time

            if elapsed > timeout_seconds:
                return {
                    'success': False,
                    'error': f'Timeout: Generation did not complete within {timeout_minutes} minutes'
                }

            try:
                response = requests.get(url, headers=headers, timeout=10)

                if response.status_code == 200:
                    result = response.json()
                    status = result.get('status', 'unknown')

                    print(f"[Polling] Iteration {iteration}: {status} ({int(elapsed)}s elapsed)")

                    if status == 'completed':
                        print(f"[Polling] [OK] Generation completed!")

                        # Debug: Log all available fields in completion response
                        print(f"[Polling] [DEBUG] Full completion response: {json.dumps(result, indent=2)}")

                        # API can return exportUrl (generic) or pdfUrl/pptxUrl (specific)
                        gamma_url = result.get('gammaUrl')
                        pdf_url = result.get('pdfUrl') or result.get('exportUrl')  # exportUrl is used for PDF exports
                        pptx_url = result.get('pptxUrl')

                        print(f"[Polling] [DEBUG] Extracted URLs:")
                        print(f"  - gammaUrl: {gamma_url}")
                        print(f"  - pdfUrl/exportUrl: {pdf_url}")
                        print(f"  - pptxUrl: {pptx_url}")

                        return {
                            'success': True,
                            'gamma_url': gamma_url,
                            'pdf_url': pdf_url,
                            'pptx_url': pptx_url
                        }
                    elif status == 'failed':
                        return {
                            'success': False,
                            'error': f"Generation failed: {result.get('error', 'Unknown error')}"
                        }
                    else:
                        # Still processing - update progress
                        progress_pct = 40 + int((elapsed / timeout_seconds) * 50)
                        if progress_callback:
                            progress_callback({
                                'stage': 'polling',
                                'message': f'Gamma is generating... ({int(elapsed)}s elapsed)',
                                'progress': min(progress_pct, 89)
                            })

                else:
                    print(f"[Polling] [WARNING] Status {response.status_code}: {response.text}")

            except Exception as e:
                print(f"[Polling] [ERROR] Request failed: {e}")

            # Wait before next poll
            time.sleep(poll_interval)

    def _download_exports(
        self,
        project_dir: Path,
        pdf_url: Optional[str],
        pptx_url: Optional[str]
    ) -> Dict[str, str]:
        """
        Download PDF and PPTX exports from temporary URLs.
        URLs expire quickly, so download immediately!
        """
        export_files = {}

        # Debug: Show export configuration
        print(f"[Download] Export config: PDF={self.gamma_config.get('export_pdf', True)}, PPTX={self.gamma_config.get('export_pptx', True)}")
        print(f"[Download] URLs provided: PDF={'Yes' if pdf_url else 'No'}, PPTX={'Yes' if pptx_url else 'No'}")

        # Download PDF if enabled and URL provided
        if self.gamma_config.get('export_pdf', True) and pdf_url:
            print("[Download] Downloading PDF export...")
            try:
                pdf_response = requests.get(pdf_url, timeout=60)
                if pdf_response.status_code == 200:
                    pdf_path = project_dir / 'gamma_presentation.pdf'
                    pdf_path.write_bytes(pdf_response.content)
                    export_files['pdf'] = str(pdf_path)
                    print(f"[Download] [OK] PDF saved: {pdf_path.name}")
                else:
                    print(f"[Download] [ERROR] PDF download failed: {pdf_response.status_code}")
            except Exception as e:
                print(f"[Download] [ERROR] PDF download exception: {e}")
        elif not pdf_url:
            print("[Download] [SKIPPED] PDF - No URL provided by Gamma API")
        elif not self.gamma_config.get('export_pdf', True):
            print("[Download] [SKIPPED] PDF - Export disabled in config")

        # Download PPTX if enabled and URL provided
        if self.gamma_config.get('export_pptx', True) and pptx_url:
            print("[Download] Downloading PPTX export...")
            try:
                pptx_response = requests.get(pptx_url, timeout=60)
                if pptx_response.status_code == 200:
                    pptx_path = project_dir / 'gamma_presentation.pptx'
                    pptx_path.write_bytes(pptx_response.content)
                    export_files['pptx'] = str(pptx_path)
                    print(f"[Download] [OK] PPTX saved: {pptx_path.name}")
                else:
                    print(f"[Download] [ERROR] PPTX download failed: {pptx_response.status_code}")
            except Exception as e:
                print(f"[Download] [ERROR] PPTX download exception: {e}")
        elif not pptx_url:
            print("[Download] [SKIPPED] PPTX - No URL provided by Gamma API")
        elif not self.gamma_config.get('export_pptx', True):
            print("[Download] [SKIPPED] PPTX - Export disabled in config")

        return export_files

    def _update_usage_stats(
        self,
        credits_used: int,
        generation_id: str,
        project_id: str
    ):
        """Update Gamma usage statistics in workspace config"""
        usage_path = get_workspace_config_path('gamma-usage.json')
        usage = read_json(usage_path, default={
            'total_generations': 0,
            'total_credits': 0,
            'history': []
        })

        # Update totals
        usage['total_generations'] += 1
        usage['total_credits'] += credits_used
        usage['last_generation'] = datetime.now().isoformat()

        # Add to history
        usage['history'].append({
            'generation_id': generation_id,
            'project_id': project_id,
            'credits_used': credits_used,
            'date': datetime.now().isoformat()
        })

        # Keep only last 100 history entries
        usage['history'] = usage['history'][-100:]

        # Save updated stats
        write_json(usage_path, usage)
        print(f"[Usage] Updated: {usage['total_generations']} generations, {usage['total_credits']} total credits")


# CLI interface
def run_gamma_cli():
    """Command-line interface for generating Gamma presentations."""
    import argparse

    parser = argparse.ArgumentParser(description='Generate Gamma AI presentation from script')
    parser.add_argument('--project-id', required=True, help='Project ID')
    parser.add_argument('--custom-instructions', help='Custom instructions for generation')

    args = parser.parse_args()

    # Initialize generator
    generator = GammaPresentationGenerator()

    # Generate presentation
    result = generator.generate_presentation(
        project_id=args.project_id,
        custom_instructions=args.custom_instructions
    )

    if result['success']:
        print("\n[OK] Gamma presentation generation complete!")
        print(f"[OK] View online: {result['gamma_url']}")
        if result.get('pdf_file'):
            print(f"[OK] PDF: {result['pdf_file']}")
        if result.get('pptx_file'):
            print(f"[OK] PPTX: {result['pptx_file']}")
        print(f"[OK] Credits used: {result['credits_used']}")
        return 0
    else:
        print(f"\n[ERROR] Presentation generation failed: {result.get('error')}")
        return 1


if __name__ == '__main__':
    import sys

    # Check if running as CLI
    if len(sys.argv) > 1:
        sys.exit(run_gamma_cli())
    else:
        # Test mode
        print("Gamma Presentation Generator")
        print("="*60)
        print("\nTo generate a presentation, run:")
        print("  python -m scripts.gamma_presentation_generator --project-id <PROJECT_ID>")
        print("\n[OK] Generator ready!")
