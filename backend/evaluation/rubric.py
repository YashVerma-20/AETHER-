"""Rubric Quality Evaluator (Metric M-04: Q_out).

Evaluates target outputs using the frozen 4-dimension qualitative rubric:
Q_out = 0.35 * correctness + 0.25 * completeness + 0.20 * coherence + 0.20 * relevance.

Enforces approved discrete anchors {0.00, 0.25, 0.50, 0.75, 1.00}.
Ensures null propagation if any dimension is missing without weight renormalization.
Operates as a pure function with zero database or network dependencies.
"""

from typing import Dict, Optional, Set
from pydantic import BaseModel, Field


# Approved discrete anchors per Document 14 §1.3 and Document 13 §3
APPROVED_RUBRIC_ANCHORS: Set[float] = {0.00, 0.25, 0.50, 0.75, 1.00}

# Frozen rubric weights summing exactly to 1.00
RUBRIC_WEIGHTS: Dict[str, float] = {
    "correctness": 0.35,
    "completeness": 0.25,
    "coherence": 0.20,
    "relevance": 0.20,
}


class RubricEvaluationResult(BaseModel):
    """Structured result of rubric quality scoring."""

    evaluator_type: str = Field(
        ..., description="AUTOMATED, HUMAN, or ADJUDICATED"
    )
    evaluator_id: Optional[str] = Field(
        None, description="Identifier of human auditor or automated judge model"
    )
    rubric_version: str = Field(
        default="v1.0", description="Rubric specification version"
    )
    correctness: Optional[float] = Field(None, description="Score on factual correctness [0..1]")
    completeness: Optional[float] = Field(None, description="Score on information completeness [0..1]")
    coherence: Optional[float] = Field(None, description="Score on logical coherence [0..1]")
    relevance: Optional[float] = Field(None, description="Score on relevance and conciseness [0..1]")
    composite_quality: Optional[float] = Field(
        None, description="Weighted composite Q_out, or None if any dimension is missing"
    )
    is_complete: bool = Field(
        ..., description="True if all four dimensions are present with valid anchors"
    )
    notes: Optional[str] = Field(None, description="Optional qualitative justifications or notes")


def validate_anchor(score: Optional[float], dimension_name: str) -> None:
    """Validate that a score is either None or an approved discrete anchor.

    Raises:
        ValueError: If score is out of [0.0, 1.0] or not in APPROVED_RUBRIC_ANCHORS.
    """
    if score is None:
        return

    # Check bounds
    if score < 0.0 or score > 1.0:
        raise ValueError(
            f"Rubric dimension '{dimension_name}' score {score} is out of valid range [0.0, 1.0]"
        )

    # Check discrete anchors with float tolerance for precision
    matches = any(abs(score - anchor) < 1e-6 for anchor in APPROVED_RUBRIC_ANCHORS)
    if not matches:
        valid_anchors_str = ", ".join(f"{a:.2f}" for a in sorted(APPROVED_RUBRIC_ANCHORS))
        raise ValueError(
            f"Rubric dimension '{dimension_name}' score {score} is not an approved discrete anchor ({valid_anchors_str})"
        )


def evaluate_rubric_quality(
    correctness: Optional[float],
    completeness: Optional[float],
    coherence: Optional[float],
    relevance: Optional[float],
    evaluator_type: str = "AUTOMATED",
    evaluator_id: Optional[str] = None,
    rubric_version: str = "v1.0",
    notes: Optional[str] = None,
) -> RubricEvaluationResult:
    """Calculate composite output quality score Q_out.

    Formula (Metric M-04):
        Q_out = 0.35 * correctness + 0.25 * completeness + 0.20 * coherence + 0.20 * relevance

    Null-Propagation Rule:
        If any of the four dimensions is None / missing, composite_quality is None.
        Remaining weights are NOT renormalized.

    Anchor Scale:
        All provided scores must belong to {0.00, 0.25, 0.50, 0.75, 1.00}.

    Args:
        correctness: Factual correctness anchor rating.
        completeness: Information completeness anchor rating.
        coherence: Logical coherence anchor rating.
        relevance: Relevance and conciseness anchor rating.
        evaluator_type: "AUTOMATED", "HUMAN", or "ADJUDICATED".
        evaluator_id: Identifier of judge model or human auditor.
        rubric_version: Version of the rubric standard (default "v1.0").
        notes: Optional qualitative explanations.

    Returns:
        RubricEvaluationResult with individual dimensions and composite score.

    Raises:
        ValueError: If an anchor is invalid, out of bounds, or if human evaluation lacks evaluator_id.
    """
    valid_types = {"AUTOMATED", "HUMAN", "ADJUDICATED"}
    if evaluator_type not in valid_types:
        raise ValueError(
            f"Invalid evaluator_type '{evaluator_type}'. Must be one of {valid_types}"
        )

    if evaluator_type in ("HUMAN", "ADJUDICATED") and not evaluator_id:
        raise ValueError(
            f"evaluator_id is strictly required when evaluator_type is '{evaluator_type}'"
        )

    # Validate each anchor
    validate_anchor(correctness, "correctness")
    validate_anchor(completeness, "completeness")
    validate_anchor(coherence, "coherence")
    validate_anchor(relevance, "relevance")

    # Check if all four dimensions are present
    dimensions = [correctness, completeness, coherence, relevance]
    all_present = all(d is not None for d in dimensions)

    if all_present:
        # Calculate frozen weighted composite
        q_out = (
            RUBRIC_WEIGHTS["correctness"] * correctness
            + RUBRIC_WEIGHTS["completeness"] * completeness
            + RUBRIC_WEIGHTS["coherence"] * coherence
            + RUBRIC_WEIGHTS["relevance"] * relevance
        )
        composite = round(q_out, 6)
    else:
        # Null propagation without weight renormalization
        composite = None

    return RubricEvaluationResult(
        evaluator_type=evaluator_type,
        evaluator_id=evaluator_id,
        rubric_version=rubric_version,
        correctness=correctness,
        completeness=completeness,
        coherence=coherence,
        relevance=relevance,
        composite_quality=composite,
        is_complete=all_present,
        notes=notes,
    )

