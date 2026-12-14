"""AETHER Evaluation Result Persistence Service.

Provides concurrency-safe, append-only persistence of offline evaluation records
for experimental runs across AUTOMATED, HUMAN, and ADJUDICATED evaluator types.
Enforces parent-run row locking before sequence allocation according to Document 21 §5.1.
"""

import logging
import time
import uuid
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.evaluation.exceptions import (
    BatchClosedError,
    EvaluationSequenceCollisionError,
    InvalidEvaluatorTypeError,
    ParentRunNotFoundError,
)
from backend.models import EvaluationResult, ExperimentBatch, ExperimentalRun

logger = logging.getLogger(__name__)

VALID_EVALUATOR_TYPES = frozenset({"AUTOMATED", "HUMAN", "ADJUDICATED"})
VALID_EVALUATION_STATUSES = frozenset({"SUCCESS", "INCOMPLETE", "FAILED"})


def persist_evaluation_result(
    db: Session,
    run_id: Union[UUID, str],
    evaluator_type: str,
    rubric_version: str = "v1.0",
    model_name: Optional[str] = None,
    model_prompt_version: Optional[str] = None,
    evaluator_id: Optional[str] = None,
    rubric_correctness: Optional[float] = None,
    rubric_completeness: Optional[float] = None,
    rubric_coherence: Optional[float] = None,
    rubric_relevance: Optional[float] = None,
    rubric_quality_score: Optional[float] = None,
    constraint_success: Optional[bool] = None,
    constraint_score: Optional[float] = None,
    constraint_details: Optional[Dict[str, Any]] = None,
    pipeline_completion: bool = True,
    task_success: Optional[bool] = None,
    task_success_reason: Optional[str] = None,
    telemetry_snapshot: Optional[Dict[str, Any]] = None,
    status: str = "SUCCESS",
    error_message: Optional[str] = None,
    max_retries: int = 3,
) -> EvaluationResult:
    """Persist an evaluation result record with safe sequence allocation and row locking.

    Steps (Document 21 §5.1):
      1. Acquire exclusive lock on parent ExperimentalRun row (FOR UPDATE).
      2. Verify batch state: reject if batch is FINALIZING or FINALIZED.
      3. Allocate monotonic evaluation_sequence for (run_id, evaluator_type).
      4. Insert immutable EvaluationResult record.
      5. Retry up to max_retries on sequence collision (SQLSTATE 23505).

    Args:
        db: SQLAlchemy database session.
        run_id: Target experimental run UUID.
        evaluator_type: Must be 'AUTOMATED', 'HUMAN', or 'ADJUDICATED'.
        rubric_version: Rubric specification version (default 'v1.0').
        model_name: Name of evaluator LLM if applicable.
        model_prompt_version: Version of judge prompt template.
        evaluator_id: Human auditor ID, model ID, or adjudicated session ID.
        rubric_correctness: Correctness score in [0.0, 1.0].
        rubric_completeness: Completeness score in [0.0, 1.0].
        rubric_coherence: Coherence score in [0.0, 1.0].
        rubric_relevance: Relevance score in [0.0, 1.0].
        rubric_quality_score: Weighted composite quality score.
        constraint_success: Deterministic rules binary outcome.
        constraint_score: Deterministic rules compliance ratio.
        constraint_details: Per-rule constraint evaluation details.
        pipeline_completion: Whether pipeline completed without crash.
        task_success: Overall operational task success (True/False/None).
        task_success_reason: Diagnostic reason string.
        telemetry_snapshot: Captured wall-clock and token telemetry snapshot.
        status: Evaluation status ('SUCCESS', 'INCOMPLETE', 'FAILED').
        error_message: Error text if status is FAILED.
        max_retries: Retry attempts on sequence collision (default 3).

    Returns:
        Persisted EvaluationResult record.

    Raises:
        InvalidEvaluatorTypeError: If evaluator_type is not recognized.
        ValueError: If status is not recognized.
        ParentRunNotFoundError: If run_id does not exist.
        BatchClosedError: If parent run belongs to a finalized/finalizing batch.
        EvaluationSequenceCollisionError: If collision retry limit is exhausted.
    """
    if evaluator_type not in VALID_EVALUATOR_TYPES:
        raise InvalidEvaluatorTypeError(
            f"Invalid evaluator_type '{evaluator_type}'. Must be one of {sorted(VALID_EVALUATOR_TYPES)}."
        )

    if status not in VALID_EVALUATION_STATUSES:
        raise ValueError(
            f"Invalid evaluation status '{status}'. Must be one of {sorted(VALID_EVALUATION_STATUSES)}."
        )

    run_uuid = UUID(str(run_id)) if not isinstance(run_id, UUID) else run_id

    # Step 1: Acquire exclusive row lock on parent ExperimentalRun
    run = (
        db.query(ExperimentalRun)
        .filter(ExperimentalRun.id == run_uuid)
        .with_for_update()
        .one_or_none()
    )
    if run is None:
        raise ParentRunNotFoundError(f"Experimental run {run_uuid} does not exist.")

    # Step 2: Validate batch state if associated with a batch
    if run.batch_id is not None:
        batch = (
            db.query(ExperimentBatch)
            .filter(ExperimentBatch.id == run.batch_id)
            .one_or_none()
        )
        if batch and batch.status in ("FINALIZING", "FINALIZED"):
            raise BatchClosedError(
                f"Cannot persist evaluation result for run {run_uuid}: "
                f"parent batch {batch.id} has status '{batch.status}'."
            )

    # Step 3: Sequence allocation & insertion with retry on collision
    for attempt in range(max_retries):
        try:
            with db.begin_nested():
                current_max = (
                    db.query(func.coalesce(func.max(EvaluationResult.evaluation_sequence), 0))
                    .filter(
                        EvaluationResult.run_id == run_uuid,
                        EvaluationResult.evaluator_type == evaluator_type,
                    )
                    .scalar()
                    or 0
                )
                next_sequence = current_max + 1

                record = EvaluationResult(
                    id=uuid.uuid4(),
                    run_id=run_uuid,
                    evaluator_type=evaluator_type,
                    evaluation_sequence=next_sequence,
                    rubric_version=rubric_version,
                    model_name=model_name,
                    model_prompt_version=model_prompt_version,
                    evaluator_id=evaluator_id,
                    rubric_correctness=rubric_correctness,
                    rubric_completeness=rubric_completeness,
                    rubric_coherence=rubric_coherence,
                    rubric_relevance=rubric_relevance,
                    rubric_quality_score=rubric_quality_score,
                    constraint_success=constraint_success,
                    constraint_score=constraint_score,
                    constraint_details=constraint_details,
                    pipeline_completion=pipeline_completion,
                    task_success=task_success,
                    task_success_reason=task_success_reason,
                    telemetry_snapshot=telemetry_snapshot,
                    status=status,
                    error_message=error_message,
                )
                db.add(record)
                db.flush()
                return record
        except IntegrityError as exc:
            if attempt == max_retries - 1:
                logger.error(
                    "Sequence allocation collision limit reached for run_id=%s, evaluator_type=%s",
                    run_uuid,
                    evaluator_type,
                )
                raise EvaluationSequenceCollisionError(
                    f"Failed to allocate sequence for run {run_uuid} ({evaluator_type}) after {max_retries} attempts."
                ) from exc
            time.sleep(0.025 * (2**attempt))

    raise EvaluationSequenceCollisionError("Sequence allocation loop terminated unexpectedly.")


def get_latest_evaluation_result(
    db: Session,
    run_id: Union[UUID, str],
    evaluator_type: str = "AUTOMATED",
) -> Optional[EvaluationResult]:
    """Retrieve the latest successful evaluation result for a run and evaluator type.

    Strictly partitions by evaluator_type with zero cross-type substitution (Doc 21 §5.2).

    Args:
        db: SQLAlchemy database session.
        run_id: Target experimental run UUID.
        evaluator_type: Partition key ('AUTOMATED', 'HUMAN', 'ADJUDICATED').

    Returns:
        Latest EvaluationResult with status='SUCCESS' or None.
    """
    run_uuid = UUID(str(run_id)) if not isinstance(run_id, UUID) else run_id
    return (
        db.query(EvaluationResult)
        .filter(
            EvaluationResult.run_id == run_uuid,
            EvaluationResult.evaluator_type == evaluator_type,
            EvaluationResult.status == "SUCCESS",
        )
        .order_by(EvaluationResult.evaluation_sequence.desc())
        .first()
    )


def get_all_evaluations_for_run(
    db: Session,
    run_id: Union[UUID, str],
    evaluator_type: Optional[str] = None,
) -> List[EvaluationResult]:
    """Retrieve all evaluation records for an experimental run ordered chronologically.

    Args:
        db: SQLAlchemy database session.
        run_id: Target experimental run UUID.
        evaluator_type: Optional filter by evaluator type.

    Returns:
        List of EvaluationResult records ordered by evaluation_sequence ascending.
    """
    run_uuid = UUID(str(run_id)) if not isinstance(run_id, UUID) else run_id
    query = db.query(EvaluationResult).filter(EvaluationResult.run_id == run_uuid)
    if evaluator_type is not None:
        query = query.filter(EvaluationResult.evaluator_type == evaluator_type)
    return query.order_by(EvaluationResult.evaluation_sequence.asc()).all()

