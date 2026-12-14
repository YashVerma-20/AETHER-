"""AETHER Batch Runs Routes.

Provides read-only access to experiment batches, status tracking,
and batch-level execution summaries.
"""

import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from backend.database import get_db
from backend.models import ExperimentBatch, ExperimentalRun
from backend.schemas import (
    ExperimentBatchSummary,
    ExperimentBatchDetailResponse,
)
from backend.routes.common import format_execution_run_response

router = APIRouter(prefix="/api/batches", tags=["Experiment Batches"])


@router.get("", response_model=List[ExperimentBatchSummary])
def list_batches(db: Session = Depends(get_db)):
    """List all experiment batches with run counts and finalization status."""
    batches = db.query(ExperimentBatch).order_by(ExperimentBatch.created_at.desc()).all()
    results: List[ExperimentBatchSummary] = []
    
    for b in batches:
        total_runs = db.query(ExperimentalRun).filter(ExperimentalRun.batch_id == b.id).count()
        completed_runs = (
            db.query(ExperimentalRun)
            .filter(
                ExperimentalRun.batch_id == b.id,
                ExperimentalRun.status.in_(["COMPLETED", "SUCCESS"]),
            )
            .count()
        )
        results.append(
            ExperimentBatchSummary(
                id=str(b.id),
                name=b.name,
                description=b.description,
                status=b.status,
                created_at=b.created_at.isoformat() if b.created_at else "",
                finalized_at=b.finalized_at.isoformat() if b.finalized_at else None,
                total_runs=total_runs,
                completed_runs=completed_runs,
            )
        )
    return results


@router.get("/{batch_id}", response_model=ExperimentBatchDetailResponse)
def get_batch(batch_id: str, db: Session = Depends(get_db)):
    """Retrieve details and replicate execution runs for a specific experiment batch."""
    try:
        val_uuid = uuid.UUID(batch_id)
        batch = db.query(ExperimentBatch).filter(ExperimentBatch.id == val_uuid).first()
    except (ValueError, AttributeError):
        batch = None

    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment batch with ID '{batch_id}' was not found in database.",
        )

    runs = (
        db.query(ExperimentalRun)
        .options(
            joinedload(ExperimentalRun.task),
            joinedload(ExperimentalRun.condition),
            joinedload(ExperimentalRun.agent_executions),
            joinedload(ExperimentalRun.performance_measurement),
            joinedload(ExperimentalRun.decision),
            joinedload(ExperimentalRun.evaluations),
        )
        .filter(ExperimentalRun.batch_id == batch.id)
        .order_by(ExperimentalRun.created_at.asc())
        .all()
    )

    return ExperimentBatchDetailResponse(
        id=str(batch.id),
        name=batch.name,
        description=batch.description,
        status=batch.status,
        created_at=batch.created_at.isoformat() if batch.created_at else "",
        finalized_at=batch.finalized_at.isoformat() if batch.finalized_at else None,
        finalized_by=batch.finalized_by,
        runs=[format_execution_run_response(r) for r in runs],
    )

