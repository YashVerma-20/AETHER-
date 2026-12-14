"""AETHER Deterministic Task Analyzer (Phase 6.1).

Extracts structured operational task representations required by Group B (heuristic)
and Group C (adaptive) team selection routers.

Core Principles:
1. Benchmark Precedence: Authoritative metadata from the registered 60-task benchmark
   catalog takes absolute precedence when a registered task is identified (Confidence = 1.0).
2. Transparent Custom Analysis: Custom / ad-hoc tasks are analyzed via deterministic
   lexical, syntactic, and structural heuristics.
3. Explicit Ambiguity Representation: Conflicting, sparse, or uncertain signals are
   never silently promoted to high confidence; ambiguities are explicitly logged.
4. Absolute Isolation from History: Task analysis does not import, query, or access
   historical performance records or empirical aggregates.
"""

import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from backend.routing.schemas import TaskAnalysisResult, utcnow

logger = logging.getLogger(__name__)

# Canonical Benchmark Domain Names
DOMAIN_TECHNICAL_REASONING = "Technical Reasoning"
DOMAIN_SYNTHESIS_SUMMARIZATION = "Synthesis & Summarization"
DOMAIN_STRUCTURED_EXTRACTION = "Structured Extraction"
DOMAIN_ANALYSIS_CRITIQUE = "Analysis & Critique"
DOMAIN_GENERAL = "General"

BENCHMARK_DOMAINS = [
    DOMAIN_TECHNICAL_REASONING,
    DOMAIN_SYNTHESIS_SUMMARIZATION,
    DOMAIN_STRUCTURED_EXTRACTION,
    DOMAIN_ANALYSIS_CRITIQUE,
]

# Lexical Domain Indicator Dictionaries (for Custom Tasks)
DOMAIN_KEYWORD_PATTERNS: Dict[str, List[str]] = {
    DOMAIN_TECHNICAL_REASONING: [
        r"\bbitwise\b", r"\balgorithm\b", r"\bbinary\b", r"\bhexadecimal\b",
        r"\bmath(ematical)?\b", r"\bstate machine\b", r"\bfifo\b", r"\bsnapshot\b",
        r"\bconcurrency\b", r"\bdistributed\b", r"\bprotocol\b", r"\blatency\b",
        r"\bcache\b", r"\bproof\b", r"\barithmetic\b", r"\bequation\b",
        r"\bcomplexity\b", r"\bbig-o\b", r"\bmatrix\b", r"\bvector\b",
        r"\bhash\b", r"\bpointer\b", r"\bdeadlock\b", r"\btwo's complement\b",
    ],
    DOMAIN_STRUCTURED_EXTRACTION: [
        r"\bextract(ion)?\b", r"\bjson\b", r"\btable\b", r"\bcsv\b",
        r"\bregex\b", r"\bvwap\b", r"\bschema\b", r"\bparse\b",
        r"\btabular\b", r"\bfield(s)?\b", r"\bunstructured\b", r"\bkey-value\b",
        r"\bdelimited\b", r"\bcolumn\b", r"\brow\b", r"\bentit(y|ies)\b",
    ],
    DOMAIN_SYNTHESIS_SUMMARIZATION: [
        r"\bsummar(y|ize|ization)\b", r"\bsynthesis\b", r"\bexecutive summary\b",
        r"\boverview\b", r"\bconsolidate\b", r"\bdigest\b", r"\babstract\b",
        r"\bbrief\b", r"\bdistill\b", r"\bkey takeaways\b", r"\bcore findings\b",
    ],
    DOMAIN_ANALYSIS_CRITIQUE: [
        r"\bcritique\b", r"\btrade-?off(s)?\b", r"\bfallacy\b", r"\bbias\b",
        r"\bevaluate\b", r"\bassess(ment)?\b", r"\bcompar(e|ative|ison)\b",
        r"\bstrengths and weaknesses\b", r"\bmethodolog(y|ical)\b",
        r"\bcounter-?argument\b", r"\bflaw\b", r"\bvalidity\b", r"\blimitation(s)?\b",
    ],
}


class TaskAnalyzer:
    """Deterministic analyzer extracting task characteristics and requirements."""

    def __init__(self, catalog_path: Optional[Union[str, Path]] = None):
        """Initialize analyzer with optional path to frozen benchmark catalog."""
        self._catalog_tasks: Dict[str, Dict[str, Any]] = {}
        self._catalog_by_id: Dict[str, Dict[str, Any]] = {}
        self._load_benchmark_catalog(catalog_path)

    def _load_benchmark_catalog(self, catalog_path: Optional[Union[str, Path]] = None) -> None:
        """Load benchmark catalog from disk if available to support authoritative lookups."""
        default_path = Path("metadata/benchmark_catalog_v1.0.json")
        path_to_try = Path(catalog_path) if catalog_path else default_path

        if path_to_try.is_file():
            try:
                with open(path_to_try, "r", encoding="utf-8") as f:
                    data = json.load(f)
                tasks = data.get("tasks", [])
                for t in tasks:
                    t_key = t.get("task_key")
                    t_id = t.get("task_id")
                    if t_key:
                        self._catalog_tasks[t_key] = t
                    if t_id:
                        self._catalog_by_id[t_id] = t
                logger.info("Loaded %d registered benchmark tasks into TaskAnalyzer from %s", len(tasks), path_to_try)
            except Exception as exc:
                logger.warning("Could not load benchmark catalog from %s: %s", path_to_try, exc)

    def analyze_task(
        self,
        task_prompt: str,
        task_key: Optional[str] = None,
        task_id: Optional[str] = None,
        declared_category: Optional[str] = None,
        declared_complexity: Optional[int] = None,
        deterministic_constraints: Optional[Dict[str, Any]] = None,
        latency_budget_ms: Optional[int] = None,
        token_budget: Optional[int] = None,
        db_task: Optional[Any] = None,
    ) -> TaskAnalysisResult:
        """Analyze a task and produce a structured TaskAnalysisResult.

        Priority 1: Authoritative registered benchmark task metadata (from catalog or DB).
        Priority 2: Deterministic inference for custom tasks with explicit ambiguity tracking.
        """
        # 1. Check for Pre-Registered Benchmark Task
        registered_task_meta = None
        if task_key and task_key in self._catalog_tasks:
            registered_task_meta = self._catalog_tasks[task_key]
        elif task_id and task_id in self._catalog_by_id:
            registered_task_meta = self._catalog_by_id[task_id]
        elif db_task and getattr(db_task, "protocol_split", "") in ("CALIBRATION", "HELD_OUT"):
            # Construct authoritative metadata dict from DB task object
            registered_task_meta = {
                "task_key": getattr(db_task, "task_key", None),
                "domain": getattr(db_task, "category", None),
                "complexity_level": getattr(db_task, "complexity_level", None),
                "deterministic_constraints": getattr(db_task, "deterministic_constraints", {}) or {},
                "expected_output_format": getattr(db_task, "expected_output_format", ""),
            }

        if registered_task_meta:
            return self._analyze_registered_benchmark_task(
                meta=registered_task_meta,
                latency_budget_ms=latency_budget_ms,
                token_budget=token_budget,
            )

        # 2. Custom Task Deterministic Inference
        return self._analyze_custom_task(
            task_prompt=task_prompt,
            task_key=task_key,
            declared_category=declared_category,
            declared_complexity=declared_complexity,
            deterministic_constraints=deterministic_constraints or {},
            latency_budget_ms=latency_budget_ms,
            token_budget=token_budget,
        )

    def _analyze_registered_benchmark_task(
        self,
        meta: Dict[str, Any],
        latency_budget_ms: Optional[int],
        token_budget: Optional[int],
    ) -> TaskAnalysisResult:
        """Construct authoritative analysis result for a registered benchmark task."""
        domain = meta.get("domain") or meta.get("category") or DOMAIN_GENERAL
        complexity = int(meta.get("complexity_level", 2))
        constraints = meta.get("deterministic_constraints") or {}
        output_format_str = meta.get("expected_output_format", "")

        # Deterministically infer output type category from registered format
        expected_output_type = self._infer_output_type(output_format_str, constraints)

        # Derive required capabilities deterministically
        required_caps = self._derive_required_capabilities(domain, complexity, constraints)

        return TaskAnalysisResult(
            task_key=meta.get("task_key"),
            domain=domain,
            complexity_level=complexity,
            required_capabilities=required_caps,
            expected_output_type=expected_output_type,
            deterministic_constraints=constraints,
            latency_budget_ms=latency_budget_ms,
            token_budget=token_budget,
            confidence=1.0,  # Authoritative source of truth has 100% confidence
            ambiguities=[],
            metadata_source="BENCHMARK_CATALOG",
            analyzed_at=utcnow(),
        )

    def _analyze_custom_task(
        self,
        task_prompt: str,
        task_key: Optional[str],
        declared_category: Optional[str],
        declared_complexity: Optional[int],
        deterministic_constraints: Dict[str, Any],
        latency_budget_ms: Optional[int],
        token_budget: Optional[int],
    ) -> TaskAnalysisResult:
        """Perform transparent deterministic analysis on custom/ad-hoc tasks."""
        ambiguities: List[str] = []
        confidence_penalties: float = 0.0

        clean_prompt = task_prompt.strip()
        if not clean_prompt or len(clean_prompt) < 15:
            ambiguities.append("Task prompt is extremely short or vague (< 15 characters).")
            confidence_penalties += 0.40

        # Domain Classification
        inferred_domain, domain_confidence, domain_ambiguities = self._classify_domain(
            prompt=clean_prompt,
            declared_category=declared_category,
        )
        ambiguities.extend(domain_ambiguities)
        confidence_penalties += (1.0 - domain_confidence) * 0.40

        # Complexity Classification
        inferred_complexity, comp_confidence, comp_ambiguities = self._classify_complexity(
            prompt=clean_prompt,
            declared_complexity=declared_complexity,
            constraints=deterministic_constraints,
        )
        ambiguities.extend(comp_ambiguities)
        confidence_penalties += (1.0 - comp_confidence) * 0.30

        # Output Type Inference
        expected_output_type = self._infer_output_type(clean_prompt, deterministic_constraints)

        # Derive Capabilities
        required_caps = self._derive_required_capabilities(
            domain=inferred_domain,
            complexity=inferred_complexity,
            constraints=deterministic_constraints,
        )

        # Check constraint validity
        if not deterministic_constraints:
            ambiguities.append("No explicit deterministic constraints specified; deliverable formatting unconstrained.")
            confidence_penalties += 0.10

        # Compute bounded confidence (never claiming 1.0 for unverified custom tasks)
        raw_confidence = 0.90 - confidence_penalties
        final_confidence = max(0.30, min(0.85, round(raw_confidence, 2)))

        return TaskAnalysisResult(
            task_key=task_key,
            domain=inferred_domain,
            complexity_level=inferred_complexity,
            required_capabilities=required_caps,
            expected_output_type=expected_output_type,
            deterministic_constraints=deterministic_constraints,
            latency_budget_ms=latency_budget_ms,
            token_budget=token_budget,
            confidence=final_confidence,
            ambiguities=ambiguities,
            metadata_source="DETERMINISTIC_INFERENCE",
            analyzed_at=utcnow(),
        )

    def _classify_domain(
        self,
        prompt: str,
        declared_category: Optional[str],
    ) -> Tuple[str, float, List[str]]:
        """Determine task domain using deterministic regex pattern scoring."""
        ambiguities: List[str] = []
        domain_scores: Dict[str, int] = {d: 0 for d in BENCHMARK_DOMAINS}

        prompt_lower = prompt.lower()
        for domain, patterns in DOMAIN_KEYWORD_PATTERNS.items():
            for pat in patterns:
                matches = len(re.findall(pat, prompt_lower))
                domain_scores[domain] += matches

        sorted_scores = sorted(domain_scores.items(), key=lambda x: x[1], reverse=True)
        top_domain, top_score = sorted_scores[0]
        second_domain, second_score = sorted_scores[1]

        # Case 1: Declared category provided and valid
        if declared_category:
            norm_declared = declared_category.strip()
            # Match declared against benchmark domains (case-insensitive)
            matched = next((d for d in BENCHMARK_DOMAINS if d.lower() == norm_declared.lower()), None)
            if matched:
                if top_score > 0 and top_domain != matched:
                    ambiguities.append(
                        f"Declared category '{declared_category}' conflicts with inferred lexical dominance '{top_domain}'."
                    )
                    return matched, 0.70, ambiguities
                return matched, 0.85, ambiguities

        # Case 2: Zero domain signals found
        if top_score == 0:
            ambiguities.append("No domain-specific keyword signals matched; defaulted to 'General'.")
            return DOMAIN_GENERAL, 0.45, ambiguities

        # Case 3: Tied top signals
        if top_score == second_score:
            ambiguities.append(
                f"Conflicting domain indicators: equal score ({top_score}) for '{top_domain}' and '{second_domain}'."
            )
            return top_domain, 0.55, ambiguities

        # Case 4: Weak distinction
        if top_score - second_score == 1 and second_score > 0:
            ambiguities.append(
                f"Weak domain separation between '{top_domain}' ({top_score}) and '{second_domain}' ({second_score})."
            )
            return top_domain, 0.70, ambiguities

        # Case 5: Clear dominant signal
        return top_domain, 0.90, ambiguities

    def _classify_complexity(
        self,
        prompt: str,
        declared_complexity: Optional[int],
        constraints: Dict[str, Any],
    ) -> Tuple[int, float, List[str]]:
        """Determine task complexity tier (1=Low, 2=Moderate, 3=High)."""
        ambiguities: List[str] = []

        # Feature signals
        char_length = len(prompt)
        constraint_count = len(constraints)
        has_code_block = "```" in prompt
        has_math_or_equations = bool(re.search(r"(\$|\\\(|\b\d+\s*[\+\-\*\/\^=]\s*\d+\b)", prompt))
        section_count = len(constraints.get("required_sections", []))

        # Complexity Scoring Matrix
        complexity_score = 0
        if char_length > 1000:
            complexity_score += 3
        elif char_length > 400:
            complexity_score += 2
        else:
            complexity_score += 1

        if constraint_count >= 4 or section_count >= 3:
            complexity_score += 3
        elif constraint_count >= 2:
            complexity_score += 2
        else:
            complexity_score += 1

        if has_code_block or has_math_or_equations:
            complexity_score += 2

        # Map aggregate score to Tier 1, 2, or 3
        if complexity_score <= 3:
            inferred_tier = 1
        elif complexity_score <= 6:
            inferred_tier = 2
        else:
            inferred_tier = 3

        # Validate against declared complexity if passed
        if declared_complexity in (1, 2, 3):
            if declared_complexity != inferred_tier:
                ambiguities.append(
                    f"Declared complexity tier {declared_complexity} diverges from inferred tier {inferred_tier} (score={complexity_score})."
                )
                return declared_complexity, 0.70, ambiguities
            return declared_complexity, 0.90, ambiguities

        # Check for conflicting signals (e.g. short prompt with high constraints)
        if char_length < 250 and constraint_count >= 3:
            ambiguities.append("Conflicting complexity indicators: compact prompt with dense constraint schema.")
            return inferred_tier, 0.65, ambiguities

        return inferred_tier, 0.85, ambiguities

    def _infer_output_type(self, format_hint: str, constraints: Dict[str, Any]) -> str:
        """Infer expected output document format."""
        hint_lower = (format_hint or "").lower()
        required_sections = constraints.get("required_sections", [])

        if "json" in hint_lower or "{" in hint_lower or constraints.get("schema"):
            return "JSON_OBJECT"
        if "table" in hint_lower or "csv" in hint_lower or "tabular" in hint_lower:
            return "TABULAR_DATA"
        if "markdown" in hint_lower or required_sections or "###" in hint_lower:
            return "MARKDOWN_DOCUMENT"
        if "code" in hint_lower or "```" in hint_lower:
            return "CODE_IMPLEMENTATION"
        return "STRUCTURED_REPORT"

    def _derive_required_capabilities(
        self,
        domain: str,
        complexity: int,
        constraints: Dict[str, Any],
    ) -> List[str]:
        """Derive required capabilities deterministically from domain and constraints."""
        caps: Set[str] = {"content_synthesis", "constraint_compliance"}

        # Domain-driven capabilities
        if domain == DOMAIN_TECHNICAL_REASONING:
            caps.add("deductive_reasoning")
            caps.add("fact_extraction")
            caps.add("technical_writing")
        elif domain == DOMAIN_STRUCTURED_EXTRACTION:
            caps.add("fact_extraction")
            caps.add("formatting")
        elif domain == DOMAIN_SYNTHESIS_SUMMARIZATION:
            caps.add("context_synthesis")
            caps.add("fact_extraction")
        elif domain == DOMAIN_ANALYSIS_CRITIQUE:
            caps.add("implication_analysis")
            caps.add("tradeoff_evaluation")
        else:
            caps.add("fact_extraction")

        # Complexity-driven capabilities
        if complexity >= 2:
            caps.add("implication_analysis")
        if complexity == 3:
            caps.add("tradeoff_evaluation")
            caps.add("defect_detection")

        # Constraint-driven capabilities
        if constraints:
            caps.add("constraint_verification")
            if "required_sections" in constraints:
                caps.add("formatting")

        return sorted(list(caps))

