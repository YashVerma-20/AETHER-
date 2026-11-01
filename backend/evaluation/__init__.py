"""AETHER Evaluation and Metrics Engine.

Provides pure evaluation functions, metric calculators, rubric evaluators,
and task success synthesis according to Phase 5 frozen specifications.
"""

from backend.evaluation.constraints import (
    evaluate_deterministic_constraints,
    ConstraintEvaluationResult,
)
from backend.evaluation.rubric import (
    evaluate_rubric_quality,
    RubricEvaluationResult,
    APPROVED_RUBRIC_ANCHORS,
    RUBRIC_WEIGHTS,
)
from backend.evaluation.metrics import (
    calculate_pipeline_completion,
    calculate_wall_clock_latency,
    calculate_token_consumption,
    calculate_agent_utilization,
    calculate_efficiency_index,
    evaluate_pareto_dominance,
    TelemetryCalculationResult,
)
from backend.evaluation.synthesizer import (
    synthesize_task_success,
    TaskSuccessResult,
    DEFAULT_TAU_RULES,
    DEFAULT_TAU_QUAL,
)
from backend.evaluation.mock_judge import (
    MockLLMJudge,
    MockJudgeResponse,
)

__all__ = [
    "evaluate_deterministic_constraints",
    "ConstraintEvaluationResult",
    "evaluate_rubric_quality",
    "RubricEvaluationResult",
    "APPROVED_RUBRIC_ANCHORS",
    "RUBRIC_WEIGHTS",
    "calculate_pipeline_completion",
    "calculate_wall_clock_latency",
    "calculate_token_consumption",
    "calculate_agent_utilization",
    "calculate_efficiency_index",
    "evaluate_pareto_dominance",
    "TelemetryCalculationResult",
    "synthesize_task_success",
    "TaskSuccessResult",
    "DEFAULT_TAU_RULES",
    "DEFAULT_TAU_QUAL",
    "MockLLMJudge",
    "MockJudgeResponse",
]

