"""AETHER Evaluation and Metrics Engine.

Provides pure evaluation functions, metric calculators, rubric evaluators,
task success synthesis, evaluation result persistence, experiment batch lifecycle,
task-level aggregation, and historical performance experience store updates
according to Phase 5 frozen specifications.
"""

from backend.evaluation.constraints import (
    evaluate_deterministic_constraints,
    ConstraintEvaluationResult,
    SUPPORTED_TEXTUAL_CONSTRAINT_KEYS,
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
from backend.evaluation.exceptions import (
    EvaluationServiceError,
    ParentRunNotFoundError,
    InvalidEvaluatorTypeError,
    BatchClosedError,
    BatchLifecycleError,
    AccountingMismatchError,
    EvaluationSequenceCollisionError,
)
from backend.evaluation.persistence import (
    persist_evaluation_result,
    get_latest_evaluation_result,
    get_all_evaluations_for_run,
)
from backend.evaluation.finalizer import (
    create_experiment_batch,
    get_experiment_batch,
    can_accept_records,
    assert_batch_open,
    initiate_batch_finalization,
    finalize_experiment_batch,
    rollback_finalization_to_open,
)
from backend.evaluation.aggregator import (
    FiveStateAccounting,
    aggregate_task_condition,
    evaluate_cell_pareto_dominance,
    find_pareto_frontier,
    calculate_sample_mean_std,
)
from backend.evaluation.historical_worker import (
    HistoricalUpdateStatus,
    EligibilityGate,
    EligibilityEvaluation,
    HistoricalUpdateResult,
    HistoricalBatchSummary,
    evaluate_run_eligibility,
    apply_historical_update,
    process_run_for_historical_store,
    process_historical_updates,
    resolve_topology_signature,
    extract_run_latency,
    extract_run_tokens,
)
from backend.evaluation.feedback_integration import (
    ExecutionFeedback,
    FeedbackStatus,
    FeedbackValidationResult,
    FeedbackIntegrationResult,
    collect_execution_feedback,
    validate_execution_feedback,
    integrate_execution_feedback,
    ExecutionFeedbackIntegrator,
)

__all__ = [
    # Evaluators & Synthesis
    "evaluate_deterministic_constraints",
    "ConstraintEvaluationResult",
    "SUPPORTED_TEXTUAL_CONSTRAINT_KEYS",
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
    # Service Exceptions
    "EvaluationServiceError",
    "ParentRunNotFoundError",
    "InvalidEvaluatorTypeError",
    "BatchClosedError",
    "BatchLifecycleError",
    "AccountingMismatchError",
    "EvaluationSequenceCollisionError",
    # Persistence Service
    "persist_evaluation_result",
    "get_latest_evaluation_result",
    "get_all_evaluations_for_run",
    # Batch Lifecycle Service
    "create_experiment_batch",
    "get_experiment_batch",
    "can_accept_records",
    "assert_batch_open",
    "initiate_batch_finalization",
    "finalize_experiment_batch",
    "rollback_finalization_to_open",
    # Aggregation & Pareto Service
    "FiveStateAccounting",
    "aggregate_task_condition",
    "evaluate_cell_pareto_dominance",
    "find_pareto_frontier",
    "calculate_sample_mean_std",
    # Historical Store Worker & Service
    "HistoricalUpdateStatus",
    "EligibilityGate",
    "EligibilityEvaluation",
    "HistoricalUpdateResult",
    "HistoricalBatchSummary",
    "evaluate_run_eligibility",
    "apply_historical_update",
    "process_run_for_historical_store",
    "process_historical_updates",
    "resolve_topology_signature",
    "extract_run_latency",
    "extract_run_tokens",
    # Execution Feedback Integration (Phase 7.4)
    "ExecutionFeedback",
    "FeedbackStatus",
    "FeedbackValidationResult",
    "FeedbackIntegrationResult",
    "collect_execution_feedback",
    "validate_execution_feedback",
    "integrate_execution_feedback",
    "ExecutionFeedbackIntegrator",
]
