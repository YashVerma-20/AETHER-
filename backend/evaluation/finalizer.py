"""AETHER Experiment Batch Lifecycle & Finalizer Service.

Implements the authoritative batch lifecycle state machine:
    OPEN -> FINALIZING -> FINALIZED
with row-level locking, active run resolution to ABANDONED, and safe rollback on failure
according to Document 21 §6.
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from sqlalchemy.orm import Session

from backend.evaluation.exceptions import (
    AccountingMismatchError,
    BatchClosedError,
    BatchLifecycleError,
)
from backend.models import ExperimentBatch, ExperimentalRun

logger = logging.getLogger(__name__)

VALID_BATCH_STATUSES = frozenset({"OPEN", "FINALIZING", "FINALIZED"})


def create_experiment_batch(
    db: Session,
    name: str,
    description: Optional[str] = None,
    audit_metadata: Optional[Dict[str, Any]] = None,
) -> ExperimentBatch:
    """Create a new experiment batch initialized in OPEN state.

    Args:
        db: SQLAlchemy database session.
        name: Human-readable batch identifier.
        description: Optional research batch description.
        audit_metadata: Optional structured metadata dict.

    Returns:
        Persisted ExperimentBatch record in 'OPEN' status.
    """
    batch = ExperimentBatch(
        id=uuid.uuid4(),
        name=name,
        description=description,
        status="OPEN",
        audit_metadata=audit_metadata or {},
    )
    db.add(batch)
    db.flush()
    return batch


def get_experiment_batch(
    db: Session,
    batch_id: Union[UUID, str],
) -> Optional[ExperimentBatch]:
    """Retrieve an ExperimentBatch by ID.

    Args:
        db: SQLAlchemy database session.
        batch_id: Batch UUID or string representation.

    Returns:
        ExperimentBatch or None.
    """
    batch_uuid = UUID(str(batch_id)) if not isinstance(batch_id, UUID) else batch_id
    return db.query(ExperimentBatch).filter(ExperimentBatch.id == batch_uuid).one_or_none()


def can_accept_records(
    db: Session,
    batch_id: Union[UUID, str],
) -> bool:
    """Return True if the batch exists and is strictly in OPEN status.

    Args:
        db: SQLAlchemy database session.
        batch_id: Batch UUID.

    Returns:
        Boolean indicating readiness to accept new replicates or evaluations.
    """
    batch = get_experiment_batch(db, batch_id)
    return batch is not None and batch.status == "OPEN"


def assert_batch_open(
    db: Session,
    batch_id: Optional[Union[UUID, str]],
) -> None:
    """Verify that a batch is OPEN; raise BatchClosedError if closed or finalizing.

    Args:
        db: SQLAlchemy database session.
        batch_id: Optional batch UUID. If None, operation is unbatched.

    Raises:
        BatchClosedError: If batch status is not strictly 'OPEN'.
    """
    if batch_id is None:
        return
    batch = get_experiment_batch(db, batch_id)
    if batch is None:
        raise ValueError(f"Experiment batch {batch_id} not found.")
    if batch.status != "OPEN":
        raise BatchClosedError(
            f"Experiment batch {batch_id} has status '{batch.status}' and cannot accept modifications."
        )


def initiate_batch_finalization(
    db: Session,
    batch_id: Union[UUID, str],
    finalized_by: str = "system",
) -> ExperimentBatch:
    """Acquire exclusive row lock on batch and transition OPEN -> FINALIZING.

    Freezes new dispatch and replicate submissions immediately.

    Args:
        db: SQLAlchemy database session.
        batch_id: Target batch UUID.
        finalized_by: Identity of requesting user or subsystem.

    Returns:
        Locked ExperimentBatch in 'FINALIZING' status.

    Raises:
        ValueError: If batch not found.
        BatchLifecycleError: If batch status is not 'OPEN'.
    """
    batch_uuid = UUID(str(batch_id)) if not isinstance(batch_id, UUID) else batch_id
    batch = (
        db.query(ExperimentBatch)
        .filter(ExperimentBatch.id == batch_uuid)
        .with_for_update()
        .one_or_none()
    )
    if batch is None:
        raise ValueError(f"Experiment batch {batch_uuid} not found.")

    if batch.status != "OPEN":
        raise BatchLifecycleError(
            f"Cannot initiate finalization on batch in status '{batch.status}'. Expected 'OPEN'."
        )

    batch.status = "FINALIZING"
    batch.finalization_started_at = datetime.now(timezone.utc)
    batch.finalized_by = finalized_by
    db.flush()
    return batch


def finalize_experiment_batch(
    db: Session,
    batch_id: Union[UUID, str],
    finalized_by: str = "system",
    resolve_active_runs: bool = True,
    expected_scheduled_runs: Optional[int] = None,
    audit_notes: Optional[Dict[str, Any]] = None,
) -> ExperimentBatch:
    """Atomically finalize an experimental batch with full rollback on failure.

    Execution Flow (Document 21 §6.1):
      1. Acquire exclusive row lock on ExperimentBatch (FOR UPDATE).
      2. Verify status is 'OPEN' (or 'FINALIZING' if already initiated).
      3. Set status = 'FINALIZING' if currently 'OPEN'.
      4. Resolve all active/unresolved runs (PENDING, RUNNING) to 'ABANDONED'.
      5. Verify scheduled execution counts if expected_scheduled_runs is specified.
      6. Transition to 'FINALIZED', record finalized_at timestamp, and seal.
      7. On any failure or exception, roll back completely: status reverts to 'OPEN'.

    Args:
        db: SQLAlchemy database session.
        batch_id: Target batch UUID.
        finalized_by: Identity of finalizer.
        resolve_active_runs: Transition pending/running runs to ABANDONED (default True).
        expected_scheduled_runs: Optional total scheduled count to verify (e.g. 540).
        audit_notes: Optional additional audit details to store.

    Returns:
        Sealed ExperimentBatch in 'FINALIZED' status.

    Raises:
        ValueError: If batch not found.
        BatchLifecycleError: If batch is already FINALIZED.
        AccountingMismatchError: If expected_scheduled_runs does not match.
    """
    batch_uuid = UUID(str(batch_id)) if not isinstance(batch_id, UUID) else batch_id

    # Use a savepoint to ensure rollback safety if an error occurs
    with db.begin_nested():
        batch = (
            db.query(ExperimentBatch)
            .filter(ExperimentBatch.id == batch_uuid)
            .with_for_update()
            .one_or_none()
        )
        if batch is None:
            raise ValueError(f"Experiment batch {batch_uuid} not found.")

        if batch.status == "FINALIZED":
            raise BatchLifecycleError(
                f"Experiment batch {batch_uuid} is already FINALIZED and cannot be re-finalized."
            )

        # Transition OPEN -> FINALIZING
        if batch.status == "OPEN":
            batch.status = "FINALIZING"
            batch.finalization_started_at = datetime.now(timezone.utc)
            batch.finalized_by = finalized_by
            db.flush()

        # Tier 2: Active Run Resolution (Lock and transition to ABANDONED)
        abandoned_count = 0
        if resolve_active_runs:
            active_runs = (
                db.query(ExperimentalRun)
                .filter(
                    ExperimentalRun.batch_id == batch_uuid,
                    ExperimentalRun.status.in_(["PENDING", "RUNNING"]),
                )
                .with_for_update()
                .all()
            )
            now = datetime.now(timezone.utc)
            for r in active_runs:
                r.status = "ABANDONED"
                r.error_message = "ABANDONED_EXECUTION_UNRESOLVED_AT_FINALIZATION"
                if r.completed_at is None:
                    r.completed_at = now
                abandoned_count += 1
            db.flush()

        # Tier 4: Total Run Count Verification if specified
        if expected_scheduled_runs is not None:
            total_runs = (
                db.query(ExperimentalRun)
                .filter(ExperimentalRun.batch_id == batch_uuid)
                .count()
            )
            if total_runs != expected_scheduled_runs:
                raise AccountingMismatchError(
                    f"Finalization accounting mismatch: batch has {total_runs} runs recorded, "
                    f"expected {expected_scheduled_runs} scheduled runs."
                )

        # Tier 5: Commit FINALIZED state
        batch.status = "FINALIZED"
        batch.finalized_at = datetime.now(timezone.utc)
        batch.finalized_by = finalized_by

        current_audit = dict(batch.audit_metadata or {})
        current_audit["abandoned_runs_at_finalization"] = abandoned_count
        if audit_notes:
            current_audit["notes"] = audit_notes
        batch.audit_metadata = current_audit

        db.flush()

    return batch


def rollback_finalization_to_open(
    db: Session,
    batch_id: Union[UUID, str],
) -> ExperimentBatch:
    """Manually rollback a FINALIZING batch to OPEN if an unhandled abort occurred.

    Args:
        db: SQLAlchemy database session.
        batch_id: Target batch UUID.

    Returns:
        ExperimentBatch in 'OPEN' status.

    Raises:
        ValueError: If batch not found.
        BatchLifecycleError: If batch status is not 'FINALIZING'.
    """
    batch_uuid = UUID(str(batch_id)) if not isinstance(batch_id, UUID) else batch_id
    batch = (
        db.query(ExperimentBatch)
        .filter(ExperimentBatch.id == batch_uuid)
        .with_for_update()
        .one_or_none()
    )
    if batch is None:
        raise ValueError(f"Experiment batch {batch_uuid} not found.")

    if batch.status != "FINALIZING":
        raise BatchLifecycleError(
            f"Cannot rollback batch in status '{batch.status}'. Only 'FINALIZING' batches can be reopened."
        )

    batch.status = "OPEN"
    batch.finalization_started_at = None
    db.flush()
    return batch

