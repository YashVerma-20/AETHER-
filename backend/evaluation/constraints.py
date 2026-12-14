"""Deterministic Constraint Evaluator (Metric M-02: C_rules).

Evaluates target outputs against explicit programmatic constraints:
word/sentence counts, required/forbidden terms, JSON structure, and Python AST syntax.
Operates as a pure function with zero database or network dependencies.
"""

import ast
import json
import re
from typing import Any, Dict, List, Optional, Set
from pydantic import BaseModel, Field

# Approved M-02 textual deliverable constraint keys
SUPPORTED_TEXTUAL_CONSTRAINT_KEYS: Set[str] = {
    "max_words",
    "min_words",
    "max_sentences",
    "min_sentences",
    "forbidden_terms",
    "forbidden_keywords",
    "required_sections",
    "required_keywords",
    "required_terms",
    "valid_json",
    "require_json",
    "valid_python",
    "python_ast",
    "require_python",
    "regex_patterns",
}


class ConstraintEvaluationResult(BaseModel):
    """Structured result of deterministic constraint evaluation."""

    constraint_score: float = Field(
        ..., ge=0.0, le=1.0, description="M-02 score: proportion of rules passed [0.0, 1.0]"
    )
    total_rules: int = Field(..., ge=0, description="Total number of evaluated rules (N_rules)")
    passed_rules: int = Field(..., ge=0, description="Count of satisfied rules")
    all_passed: bool = Field(..., description="True if constraint_score == 1.0")
    rule_results: Dict[str, bool] = Field(
        default_factory=dict, description="Mapping of rule_name -> pass/fail boolean"
    )
    details: Dict[str, Any] = Field(
        default_factory=dict, description="Diagnostic telemetry per rule (e.g., actual vs expected)"
    )
    diagnostic_reasons: List[str] = Field(
        default_factory=list, description="Explanations for failed constraints"
    )


def _count_words(text: str) -> int:
    """Count words in text using whitespace splitting."""
    return len(text.strip().split()) if text.strip() else 0


def _count_sentences(text: str) -> int:
    """Count sentences in text using punctuation boundaries."""
    # Split on sentence ending punctuation followed by space or end of string
    sentences = [s.strip() for s in re.split(r"[.!?]+(?:\s+|$)", text) if s.strip()]
    return len(sentences)


def _extract_code_block(text: str) -> str:
    """Extract code from Markdown code blocks if present, or return raw text."""
    pattern = r"```(?:\w+)?\s*\n(.*?)\n```"
    match = re.search(pattern, text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def evaluate_deterministic_constraints(
    output_text: Optional[str],
    constraints: Optional[Dict[str, Any]] = None,
) -> ConstraintEvaluationResult:
    """Evaluate explicit task constraints against the target output.

    Formula (Metric M-02):
        C_rules = 1.0 if N_rules == 0 else (1 / N_rules) * sum(c_k)

    Missing Data Rule:
        If execution produced no output (empty string or None), C_rules = 0.0.

    Args:
        output_text: The isolated output text produced by the run.
        constraints: Dictionary of constraint specifications from task definition.

    Returns:
        ConstraintEvaluationResult with compliance score, per-rule status, and diagnostics.
    """
    if constraints is None:
        constraints = {}

    # If no output was produced
    if output_text is None or not output_text.strip():
        # If there are no constraints either, empty output satisfies zero constraints
        if not constraints:
            return ConstraintEvaluationResult(
                constraint_score=1.0,
                total_rules=0,
                passed_rules=0,
                all_passed=True,
                rule_results={},
                details={"reason": "No constraints defined for task"},
                diagnostic_reasons=[],
            )
        # Missing output fails all defined constraints
        rule_results = {k: False for k in constraints}
        return ConstraintEvaluationResult(
            constraint_score=0.0,
            total_rules=len(constraints),
            passed_rules=0,
            all_passed=False,
            rule_results=rule_results,
            details={"error": "Output is empty or null"},
            diagnostic_reasons=["Output is empty or null; failed all programmatic constraints"],
        )

    # If no rules are defined, score is vacuously 1.0
    if not constraints:
        return ConstraintEvaluationResult(
            constraint_score=1.0,
            total_rules=0,
            passed_rules=0,
            all_passed=True,
            rule_results={},
            details={"note": "Task has zero programmatic constraints"},
            diagnostic_reasons=[],
        )

    rule_results: Dict[str, bool] = {}
    details: Dict[str, Any] = {}
    diagnostic_reasons: List[str] = []

    text = output_text.strip()

    for rule_key, rule_val in constraints.items():
        # 1. max_words
        if rule_key in ("max_words", "word_count_max"):
            actual_words = _count_words(text)
            passed = actual_words <= rule_val
            rule_results[rule_key] = passed
            details[rule_key] = {"actual": actual_words, "expected_max": rule_val}
            if not passed:
                diagnostic_reasons.append(
                    f"Word count {actual_words} exceeds maximum allowed ({rule_val})"
                )

        # 2. min_words
        elif rule_key in ("min_words", "word_count_min"):
            actual_words = _count_words(text)
            passed = actual_words >= rule_val
            rule_results[rule_key] = passed
            details[rule_key] = {"actual": actual_words, "expected_min": rule_val}
            if not passed:
                diagnostic_reasons.append(
                    f"Word count {actual_words} falls below minimum required ({rule_val})"
                )

        # 3. max_sentences
        elif rule_key == "max_sentences":
            actual_sentences = _count_sentences(text)
            passed = actual_sentences <= rule_val
            rule_results[rule_key] = passed
            details[rule_key] = {"actual": actual_sentences, "expected_max": rule_val}
            if not passed:
                diagnostic_reasons.append(
                    f"Sentence count {actual_sentences} exceeds maximum allowed ({rule_val})"
                )

        # 4. min_sentences
        elif rule_key == "min_sentences":
            actual_sentences = _count_sentences(text)
            passed = actual_sentences >= rule_val
            rule_results[rule_key] = passed
            details[rule_key] = {"actual": actual_sentences, "expected_min": rule_val}
            if not passed:
                diagnostic_reasons.append(
                    f"Sentence count {actual_sentences} falls below minimum required ({rule_val})"
                )

        # 5. forbidden_terms / forbidden_keywords
        elif rule_key in ("forbidden_terms", "forbidden_keywords"):
            terms = rule_val if isinstance(rule_val, list) else [rule_val]
            found = [t for t in terms if re.search(r"\b" + re.escape(t) + r"\b", text, re.IGNORECASE)]
            passed = len(found) == 0
            rule_results[rule_key] = passed
            details[rule_key] = {"forbidden_found": found, "tested_terms": terms}
            if not passed:
                diagnostic_reasons.append(
                    f"Output contains forbidden terms: {', '.join(found)}"
                )

        # 6. required_sections / required_keywords / required_terms
        elif rule_key in ("required_sections", "required_keywords", "required_terms"):
            terms = rule_val if isinstance(rule_val, list) else [rule_val]
            missing = [t for t in terms if not re.search(re.escape(t), text, re.IGNORECASE)]
            passed = len(missing) == 0
            rule_results[rule_key] = passed
            details[rule_key] = {"missing_required": missing, "tested_terms": terms}
            if not passed:
                diagnostic_reasons.append(
                    f"Output missing required sections/terms: {', '.join(missing)}"
                )

        # 7. valid_json / json_schema
        elif rule_key in ("valid_json", "require_json"):
            try:
                # Strip markdown code blocks if present
                clean_json_str = _extract_code_block(text)
                json.loads(clean_json_str)
                passed = True
                details[rule_key] = {"valid": True}
            except Exception as e:
                passed = False
                details[rule_key] = {"valid": False, "error": str(e)}
                diagnostic_reasons.append(f"Output failed valid JSON syntax parsing: {e}")
            rule_results[rule_key] = passed

        # 8. valid_python / python_ast
        elif rule_key in ("valid_python", "python_ast", "require_python"):
            code = _extract_code_block(text)
            try:
                ast.parse(code)
                passed = True
                details[rule_key] = {"ast_parsed": True}
            except SyntaxError as e:
                passed = False
                details[rule_key] = {"ast_parsed": False, "syntax_error": str(e), "lineno": e.lineno}
                diagnostic_reasons.append(f"Python code has syntax error at line {e.lineno}: {e.msg}")
            rule_results[rule_key] = passed

        # 9. regex_patterns (dict of pattern_name -> regex string)
        elif rule_key == "regex_patterns":
            patterns = rule_val if isinstance(rule_val, dict) else {"pattern": rule_val}
            failed_patterns = []
            for p_name, p_regex in patterns.items():
                if not re.search(p_regex, text, re.MULTILINE):
                    failed_patterns.append(p_name)
            passed = len(failed_patterns) == 0
            rule_results[rule_key] = passed
            details[rule_key] = {"failed_patterns": failed_patterns}
            if not passed:
                diagnostic_reasons.append(
                    f"Output failed regex patterns: {', '.join(failed_patterns)}"
                )

        # Unsupported or unrecognized constraint rule
        else:
            rule_results[rule_key] = False
            details[rule_key] = {
                "supported": False,
                "error": f"Unsupported or unrecognized textual constraint rule '{rule_key}'",
            }
            diagnostic_reasons.append(
                f"Unsupported constraint rule '{rule_key}': rule is not recognized by M-02 textual evaluator"
            )

    total = len(rule_results)
    passed_count = sum(1 for p in rule_results.values() if p)
    score = (passed_count / total) if total > 0 else 1.0
    score = round(score, 6)

    return ConstraintEvaluationResult(
        constraint_score=score,
        total_rules=total,
        passed_rules=passed_count,
        all_passed=(passed_count == total),
        rule_results=rule_results,
        details=details,
        diagnostic_reasons=diagnostic_reasons,
    )
