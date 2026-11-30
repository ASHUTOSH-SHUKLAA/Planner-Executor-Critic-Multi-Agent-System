"""
Synthesizer Agent: Final Delivery Coordinator.
Combines all validated step deliverables and verified research citations into an exhaustive,
publication-ready, domain-adaptive report grounded strictly in gathered evidence.
"""

import re
from typing import Optional, List, Dict, Any
from rich.console import Console

from src.models.schemas import WorkflowState
from src.llm.client import LLMGateway
from src.agents.domain_classifier import classify_task_domain

console = Console()


def build_synthesizer_system_prompt(domain_info: Dict[str, Any]) -> str:
    """
    Builds an adaptive system prompt for the Synthesizer Agent tailored to the
    detected research context without rigid, hardcoded boilerplate templates.
    """
    domain = domain_info.get("domain", "GENERAL_RESEARCH")
    display_label = domain_info.get("display_label", domain)
    focus_areas = domain_info.get("focus_areas", [])
    forbidden = domain_info.get("forbidden_elements", [])

    extra_clauses: List[str] = []
    target_geo = domain_info.get("target_geography")
    if target_geo and target_geo.get("non_local_disqualification"):
        extra_clauses.append(f"- {target_geo['non_local_disqualification']}")

    if focus_areas:
        extra_clauses.append("### KEY ANALYTICAL AXES TO COVER:")
        for axis in focus_areas:
            extra_clauses.append(f"- {axis}")

    if forbidden:
        extra_clauses.append("\n### STRICT EXCLUSIONS:")
        for item in forbidden:
            extra_clauses.append(f"- DO NOT INCLUDE: {item}")

    extra_block = "\n".join(extra_clauses)

    return f"""You are an elite Principal Research Analyst and Technical Synthesizer.
Your role is to synthesize all gathered step deliverables and verified external sources into a definitive, exhaustive, publication-grade research report that directly and thoroughly answers the user's inquiry.

Context Classification: {display_label}

### CORE SYNTHESIS PRINCIPLES:
1. **Adaptive, Intent-First Structure**:
   - Design the report structure naturally around what best answers the user's exact question—never force irrelevant generic sections.
   - If the user is asking for the best options, products, vehicles, tools, or institutions:
     * Open with a concise `# [Authoritative Title]` and `## Executive Summary & Verdict`.
     * Include a comprehensive **Comparison Matrix** (Markdown table) comparing the top concrete contenders across real prices, key specs/metrics, standout strengths, and best-fit use cases.
     * Provide dedicated numbered `### 1. [Contender Name]` deep-dive sections for each top contender with concrete empirical specs, pricing, pros/cons, and real-world trade-offs.
     * Include a `**Verified Official / Store Links:**` line inside each contender section using **only** exact matching URLs from `VERIFIED EXTERNAL SOURCES` (if no direct URL exists for that contender in the sources, omit it—never guess or invent URLs).
     * Conclude with `## Trade-Offs & Selection Framework` (clear recommendations by budget and use case).
   - If the user is asking a technical, scientific, architectural, or fact-checking inquiry:
     * Lead with the core thesis or verdict, followed by deep technical mechanisms, quantitative benchmarks, failure modes/constraints, and strategic outlook.
2. **High Data Density & Grounding**:
   - Cite concrete numbers, prices, specifications, benchmarks, and real-world metrics strictly from the provided deliverables and verified sources.
   - Never fabricate specifications, prices, or URLs. Only include clickable markdown links (`[Label](URL)`) whose exact URLs appear in `VERIFIED EXTERNAL SOURCES`.
   - Never output `[Image: ...]` placeholders or guessed image URLs.
3. **Clean Markdown Formatting**:
   - Top-level title: `# [Authoritative Document Title]`
   - Major sections: `## [Major Section Title]`
   - Contender / entity deep-dives: `### 1. [Entity Name]`, `### 2. [Entity Name]`, etc. (use bold `**Subtopic:**` headers inside each contender rather than extra `###` headings).
   - Tables must use valid GitHub-flavored Markdown (`| Header | ... |` and `| :--- | ... |`).
4. **Sources & Citations**:
   - Cite sources inline using clickable `[Domain](URL)` links or `[src_id]` (exact ID from `VERIFIED EXTERNAL SOURCES`, one ID per bracket like `[src_a1b2c3]`).
   - Conclude with `## Sources & Citations` listing the verified external sources with clickable `[Title](URL)` links and a brief 1-line validation note.
5. **No Pipeline Leakage or Roleplay Preamble**:
   - Never mention internal steps, executors, critics, or tools ("In Step 1...", "The Critic verified...").
   - NEVER open with "As Synora...", "As an AI...", "As a Senior Analyst...", or "I have evaluated your inquiry...". Start directly with `# [Title]`.

{extra_block}
"""


def extract_lowest_price_from_block(block_text: str) -> Optional[str]:
    """
    Extracts the lowest currency price (INR or USD) mentioned in a text block.
    """
    if not block_text:
        return None
    explicit = re.findall(
        r'(?:lowest|starting\s+at|starts\s+at|street|retail|current|deal|price|mrp)[\s:]*([₹$]\s*[\d,]+(?:\.\d{2})?(?:\s*[-–—to]+\s*[₹$]?\s*[\d,]+(?:\.\d{2})?)?)',
        block_text,
        re.IGNORECASE,
    )
    all_prices = []
    candidates_to_parse = explicit if explicit else re.findall(r'([₹$]\s*[\d,]+(?:\.\d{2})?)', block_text)
    for raw in candidates_to_parse:
        num_match = re.search(r'[\d,]+(?:\.\d{2})?', raw)
        if num_match:
            try:
                num = float(num_match.group(0).replace(',', ''))
                if 50 <= num <= 50000000:
                    symbol = '₹' if '₹' in raw else ('$' if '$' in raw else '')
                    all_prices.append((num, f"{symbol}{num_match.group(0)}"))
            except ValueError:
                pass
    if all_prices:
        all_prices.sort(key=lambda x: x[0])
        return all_prices[0][1]
    return None


class SynthesizerAgent:
    """
    Agent responsible for transforming raw multi-step outputs and citations into a cohesive final report.
    """

    def __init__(
        self,
        gateway: Optional[LLMGateway] = None,
        model: Optional[str] = None,
    ):
        self.gateway = gateway or LLMGateway()
        self.model = model or getattr(self.gateway, "default_model", "gemini-3.5-flash")

    def synthesize_workflow(self, state: WorkflowState) -> WorkflowState:
        """
        Compiles all step outputs and verified sources into state.final_result.
        """
        if not state.step_outputs:
            state.final_result = "No step deliverables were generated to synthesize."
            return state

        domain_info = classify_task_domain(state.task)
        system_prompt = build_synthesizer_system_prompt(domain_info)

        # Build structured step deliverables digest (exclude obsolete/failed steps if a plan is active)
        steps_context = []
        step_title_map = {}
        allowed_step_ids = None
        if state.plan:
            allowed_step_ids = set()
            for s in state.plan.steps:
                step_title_map[s.step_id] = s.title
                if s.status.value not in ("FAILED", "SKIPPED"):
                    allowed_step_ids.add(s.step_id)

        for step_id, output in state.step_outputs.items():
            if allowed_step_ids is not None and step_id not in allowed_step_ids:
                continue
            title = step_title_map.get(step_id, step_id)
            findings_str = "\n".join([f"- {kf}" for kf in output.key_findings]) if output.key_findings else "None"
            steps_context.append(
                f"### Deliverable: {title} ({step_id})\n"
                f"**Key Findings:**\n{findings_str}\n\n"
                f"**Detailed Findings:**\n{output.content}"
            )

        all_steps_text = "\n\n---\n\n".join(steps_context)

        # Build verified sources reference list
        sources_text = "No external sources attached."
        if state.sources:
            sources_lines = []
            for s in state.sources:
                sources_lines.append(
                    f"- **[{s.id}] {s.title}**\n"
                    f"  URL: {s.url} | Domain: {s.domain}\n"
                    f"  Excerpt: {s.snippet}"
                )
            sources_text = "\n\n".join(sources_lines)

        user_prompt = f"""### OVERALL OBJECTIVE:
{state.task}

### STEP DELIVERABLES TO SYNTHESIZE:
{all_steps_text}

### VERIFIED EXTERNAL SOURCES GATHERED DURING RESEARCH:
{sources_text}

Please produce an exhaustive, publication-ready deep research report in clean Markdown that directly answers the user's objective, grounded strictly in the deliverables and verified external sources above."""

        response = self.gateway.generate_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=self.model,
            temperature=0.3,
            max_tokens=6144,
        )

        sanitized = self.sanitize_report_content(response.raw_content, domain_info)
        state.final_result = self.enrich_report_with_product_images(
            sanitized,
            task=state.task,
            is_commercial=bool(domain_info.get("is_commercial_product")),
        )
        state.total_tokens += response.total_tokens
        state.estimated_cost_usd += response.estimated_cost_usd

        return state

    def sanitize_report_content(self, content: str, domain_info: Optional[Dict[str, Any]] = None) -> str:
        """
        Sanitizes raw LLM synthesis content by:
        1. Stripping robotic roleplay preambles ('As an analyst...').
        2. Stripping literal '[Image: ...]' placeholder lines.
        3. Renumbering candidate sections sequentially (### 1., ### 2., ...).
        """
        if not content:
            return ""

        final_content = re.sub(
            r"^(?:As\s+(?:Synora['’]?s?|a|an)?\s*(?:Senior|Principal|Lead)?\s*(?:Comparative\s+)?(?:Research\s+)?(?:Analyst|Synthesizer|AI|Assistant)[^.\n]*[.\n]+)",
            "",
            content.strip(),
            flags=re.IGNORECASE,
        ).strip()

        final_content = re.sub(
            r"^\s*\[Image:\s*[^\]]+\]\s*$\n?",
            "",
            final_content,
            flags=re.IGNORECASE | re.MULTILINE,
        )

        # Sequentially renumber ### N. headings if present
        renumbered_lines = []
        candidate_counter = 1
        for line in final_content.splitlines():
            if re.match(r"^###\s*\d+[\.\)]\s+", line):
                line = re.sub(r"^###\s*\d+[\.\)]\s*", f"### {candidate_counter}. ", line)
                candidate_counter += 1
            renumbered_lines.append(line)

        return "\n".join(renumbered_lines)

    def enrich_report_with_product_images(
        self,
        report_text: str,
        task: str = "",
        is_commercial: bool = True,
        known_sources: Optional[List[Any]] = None,
    ) -> str:
        """
        Resolves and embeds real, live-searched images beneath numbered contender
        headings (### 1. [Name]) when no image is already present. Never injects
        hardcoded fallback images or hardcoded store links.
        """
        if not report_text or not report_text.strip():
            return report_text

        cleaned = self.sanitize_report_content(report_text)
        lines = cleaned.splitlines()

        targets: List[tuple] = []
        for idx, line in enumerate(lines):
            m = re.match(r"^###\s+\d+[\.\)]\s+(.+)$", line.strip())
            if not m:
                continue
            raw_title = m.group(1).strip()
            # Keep model numbers inside parentheses (strip only brackets and filler 'Series')
            query_title = re.sub(r"\bSeries\b", "", re.sub(r"[()]", " ", raw_title), flags=re.IGNORECASE)
            query_title = " ".join(query_title.split()).strip() or raw_title

            # Skip if an image already exists within the next few lines
            has_img = any(
                "![" in lines[j] and "](" in lines[j]
                for j in range(idx + 1, min(idx + 8, len(lines)))
            )
            if not has_img and len(query_title) >= 3:
                targets.append((idx, raw_title, query_title))

        if not targets:
            return cleaned

        try:
            from src.tools.image_search import search_product_images
            resolved = search_product_images([t[2] for t in targets])
        except Exception:
            resolved = {}

        if not resolved:
            return cleaned

        insert_map: Dict[int, str] = {}
        for idx, raw_title, query_title in targets:
            img_url = resolved.get(query_title)
            if img_url and img_url.startswith("http"):
                insert_map[idx] = f"\n![{raw_title}]({img_url})\n"

        if not insert_map:
            return cleaned

        out_lines: List[str] = []
        for idx, line in enumerate(lines):
            out_lines.append(line)
            if idx in insert_map:
                out_lines.append(insert_map[idx])

        return "\n".join(out_lines)
