"""Task Success Synthesizer (Metric M-03: S_task).

Pure synthesizer implementing the discrete ternary operational gate:
S_task in {1, 0, null}

Governed by the Run-Level Outcome Matrix in Document 15 §3.5 and Document 13 §2:
- Pipeline crash / timeout: S_task = 0 ("FAILED_PIPELINE_TERMINATION")
- Missing constraints: S_task = null ("INDETERMINATE_MISSING_CONSTRAINT_EVALUATION")
- Constraint violation: S_task = 0 ("FAILED_DETERMINISTIC_CONSTRAINTS")
- Missing quality score: S_task = null ("INDETERMINATE_MISSING_QUALITY_EVALUATION")
- Quality failure: S_task = 0 ("FAILED_OUTPUT_QUALITY")
- Verified success: S_task = 1 ("PASSED")
"""

from typing import Optional, Tuple
from pydantic import BaseModel, Field


DEFAULT_TAU_RULES: float = 0.85
DEFAULT_TAU_QUAL: float = 0.70


class TaskSuccessResult(BaseModel):
    """Structured result of task success synthesis."""

    task_success: Optional[bool] = Field(
        None, description="Ternary gate: True (1), False (0), or None (indeterminate/unobserved)"
    )
    task_success_reason: str = Field(
        ..., description="Standard diagnostic reason code"
    )
    r_pipeline: int = Field(..., ge=0, le=1, description="M-01 pipeline status")
    c_rules: Optional[float] = Field(None, description="M-02 constraint score")
    q_out: Optional[float] = Field(None, description="M-04 quality score")
    tau_rules: float = Field(default=DEFAULT_TAU_RULES, description="Constraint threshold")
    tau_qual: float = Field(default=DEFAULT_TAU_QUAL, description="Quality threshold")
    is_evaluable: bool = Field(
        ..., description="True if task_success is definitive (True or False)"
    )


def synthesize_task_success(
    r_pipeline: int,
    c_rules: Optional[float],
    q_out: Optional[float],
    tau_rules: float = DEFAULT_TAU_RULES,
    tau_qual: float = DEFAULT_TAU_QUAL,
) -> TaskSuccessResult:
    """Synthesize overall operational task success S_task.

    Formula (Metric M-03):
        S_task = R_pipeline * I(C_rules >= tau_rules) * I(Q_out >= tau_qual)

    Precedence and Outcome Matrix:
        1. Pipeline Termination Precedence:
           r_pipeline == 0 -> False, "FAILED_PIPELINE_TERMINATION"
        2. Missing Constraints Precedence:
           c_rules is None -> None, "INDETERMINATE_MISSING_CONSTRAINT_EVALUATION"
        3. Constraint Failure Precedence:
           c_rules < tau_rules -> False, "FAILED_DETERMINISTIC_CONSTRAINTS"
        4. Missing Quality Evaluation Precedence:
           q_out is None -> None, "INDETERMINATE_MISSING_QUALITY_EVALUATION"
        5. Quality Failure Precedence:
           q_out < tau_qual -> False, "FAILED_OUTPUT_QUALITY"
        6. Verified Operational Success:
           -> True, "PASSED"

    Args:
        r_pipeline: Pipeline completion flag (1=Completed, 0=Failed/Timed Out).
        c_rules: Deterministic constraint score in [0.0, 1.0] or None.
        q_out: Composite output quality score in [0.0, 1.0] or None.
        tau_rules: Deterministic constraint threshold (default 0.85).
        tau_qual: Quality threshold (default 0.70).

    Returns:
        TaskSuccessResult with ternary task_success flag and diagnostic reason.
    """
    if r_pipeline == 0:
        success: Optional[bool] = False
        reason = "FAILED_PIPELINE_TERMINATION"
    elif c_rules is None:
        success = None
        reason = "INDETERMINATE_MISSING_CONSTRAINT_EVALUATION"
    elif c_rules < tau_rules:
        success = False
        reason = "FAILED_DETERMINISTIC_CONSTRAINTS"
    elif q_out is None:
        success = None
        reason = "INDETERMINATE_MISSING_QUALITY_EVALUATION"
    elif q_out < tau_qual:
        success = False
        reason = "FAILED_OUTPUT_QUALITY"
    else:
        success = True
        reason = "PASSED"

    return TaskSuccessResult(
        task_success=success,
        task_success_reason=reason,
        r_pipeline=r_pipeline,
        c_rules=c_rules,
        q_out=q_out,
        tau_rules=tau_rules,
        tau_qual=tau_qual,
        is_evaluable=(success is not None),
    )


def classify_unobserved_or_abandoned_replicate(
    state: str,
) -> TaskSuccessResult:
    """Classify absent or unresolved scheduled replicates without penalizing agents.

    Rules (Document 15 §3.5):
        - UNOBSERVED: prescribed repetition had zero execution record at batch finalization.
        - ABANDONED: execution record remained unresolved (PENDING/RUNNING) at finalization.
        - Neither may be assigned S_task = 0 or counted as agent reasoning failures.

    Args:
        state: "UNOBSERVED" or "ABANDONED".

    Returns:
        TaskSuccessResult with task_success=None and appropriate reason code.
    """
    clean_state = state.strip().upper()
    if clean_state == "UNOBSERVED":
        reason = "UNOBSERVED_SCHEDULED_REPETITION"
    elif clean_state == "ABANDONED":
        reason = "ABANDONED_EXECUTION_UNRESOLVED_AT_FINALIZATION"
    else:
        reason = f"UNKNOWN_INFRASTRUCTURE_STATE_{clean_state}"

    return TaskSuccessResult(
        task_success=None,
        task_success_reason=reason,
        r_pipeline=0,
        c_rules=None,
        q_out=None,
        tau_rules=DEFAULT_TAU_RULES,
        tau_qual=DEFAULT_TAU_QUAL,
        is_evaluable=False,
    )

