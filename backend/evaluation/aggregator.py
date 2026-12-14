"""AETHER Task-Level Aggregator and Pareto Analysis Service.

Computes task-condition cell aggregates across N=60 x 3 = 180 cells:
  - 5-State execution accounting: SUCCESS, FAILED, INDETERMINATE, UNOBSERVED, ABANDONED.
  - Fundamental identity enforcement: N_scheduled = N_successful + N_failed + N_indeterminate + N_unobserved + N_abandoned.
  - Task Success Rate (TSR) and Evaluation Coverage.
  - Mean and sample standard deviation for quality, wall-clock latency, and token consumption.
  - Baseline-normalized Efficiency Index (J_eff capped at 10.0).
  - Cell-level Pareto eligibility determination and tri-objective Pareto dominance analysis.

Aligned with Document 21 §7 and frozen specifications Documents 12-15.
"""

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union
from uuid import UUID

from sqlalchemy.orm import Session

from backend.evaluation.exceptions import AccountingMismatchError
from backend.evaluation.metrics import (
    calculate_efficiency_index,
    evaluate_pareto_dominance,
)
from backend.evaluation.persistence import get_latest_evaluation_result
from backend.models import (
    ExperimentalRun,
    PerformanceMeasurement,
    TaskEvaluationAggregate,
)

TIMEOUT_CEILING_MS = 180_000


@dataclass(frozen=True)
class FiveStateAccounting:
    """Rigorous 5-state execution accounting container for a task-condition cell."""

    n_scheduled: int
    n_successful: int
    n_failed: int
    n_indeterminate: int
    n_unobserved: int
    n_abandoned: int

    @property
    def n_evaluable(self) -> int:
        """N_evaluable = N_successful + N_failed."""
        return self.n_successful + self.n_failed

    @property
    def task_success_rate(self) -> Optional[float]:
        """TSR = (N_successful / N_evaluable) * 100.0 (or None if N_evaluable == 0)."""
        if self.n_evaluable == 0:
            return None
        return round((self.n_successful / self.n_evaluable) * 100.0, 4)

    @property
    def evaluation_coverage(self) -> Optional[float]:
        """Coverage = (N_evaluable / N_scheduled) * 100.0 (or None if N_scheduled == 0)."""
        if self.n_scheduled == 0:
            return None
        return round((self.n_evaluable / self.n_scheduled) * 100.0, 4)

    def validate(self) -> None:
        """Validate fundamental accounting identity.

        Raises AccountingMismatchError if sum of categories does not equal N_scheduled.
        """
        total = (
            self.n_successful
            + self.n_failed
            + self.n_indeterminate
            + self.n_unobserved
            + self.n_abandoned
        )
        if total != self.n_scheduled:
            raise AccountingMismatchError(
                f"Accounting identity violation: sum of states ({total}) != scheduled count ({self.n_scheduled}). "
                f"[successful={self.n_successful}, failed={self.n_failed}, indeterminate={self.n_indeterminate}, "
                f"unobserved={self.n_unobserved}, abandoned={self.n_abandoned}]"
            )


def calculate_sample_mean_std(values: List[float]) -> Tuple[Optional[float], Optional[float]]:
    """Calculate arithmetic mean and sample standard deviation (Bessel's correction n-1).

    Args:
        values: List of numeric float measurements.

    Returns:
        Tuple of (mean, sample_std). Both None if values is empty.
        std is 0.0 if exactly 1 value is present.
    """
    if not values:
        return None, None
    mean = sum(values) / len(values)
    if len(values) == 1:
        return round(mean, 4), 0.0
    variance = sum((x - mean) ** 2 for x in values) / (len(values) - 1)
    std = math.sqrt(variance)
    return round(mean, 4), round(std, 4)


def extract_run_latency_agg(run: ExperimentalRun) -> Optional[float]:
    """Extract M-05 wall-clock latency strictly from ExperimentalRun timestamps per Document 13/15.

    Formula:
        wall_clock_ms = (completed_at - started_at).total_seconds() * 1000

    Authoritative Sourcing:
        - Exclusively derived from ExperimentalRun.started_at and ExperimentalRun.completed_at.
        - Zero dependency on legacy PerformanceMeasurement.wall_clock_ms.
        - No fallback to alternative telemetry sources.
        - Returns None if either timestamp is missing, non-positive, or duration rounds to <= 0.
        - Capped at TIMEOUT_CEILING_MS (180,000 ms).
        - Strictly harmonized with historical_worker.extract_run_latency.
    """
    if run.started_at is None or run.completed_at is None:
        return None

    diff_s = (run.completed_at - run.started_at).total_seconds()
    if diff_s <= 0:
        return None

    duration_ms = float(int(round(diff_s * 1000)))
    if duration_ms <= 0:
        return None

    return min(duration_ms, float(TIMEOUT_CEILING_MS))


def aggregate_task_condition(
    db: Session,
    task_id: Union[UUID, str],
    condition_id: str,
    scheduled_repetitions: int = 3,
    evaluator_type: str = "AUTOMATED",
) -> TaskEvaluationAggregate:
    """Compute and persist the aggregate metrics for a (task_id, condition_id) cell.

    Execution Flow (Document 21 §7):
      1. Fetch all observed experimental runs for (task_id, condition_id).
      2. Tally repetitions: observed, completed, failed, timed-out, abandoned, unobserved.
      3. Classify each run into the 5 mutually exclusive execution accounting states.
      4. Validate accounting identity: N_scheduled = N_successful + N_failed + N_indet + N_unobs + N_aband.
      5. Compute TSR, Coverage, Mean/Std for quality, latency, tokens.
      6. Calculate Efficiency Index (J_eff).
      7. Determine aggregation_status and pareto_eligible.
      8. Persist atomically to task_evaluation_aggregates (UNIQUE task_id, condition_id).

    Args:
        db: SQLAlchemy database session.
        task_id: Task UUID.
        condition_id: Experimental condition identifier ('GROUP_A', 'GROUP_B', 'GROUP_C').
        scheduled_repetitions: Target repetition count per cell (default 3).
        evaluator_type: Evaluator type partition to draw scores from ('AUTOMATED').

    Returns:
        Updated or newly created TaskEvaluationAggregate record.

    Raises:
        AccountingMismatchError: If 5-state accounting sum fails to match scheduled_repetitions.
    """
    task_uuid = UUID(str(task_id)) if not isinstance(task_id, UUID) else task_id

    # 1. Fetch all observed experimental runs for this cell
    runs = (
        db.query(ExperimentalRun)
        .filter(
            ExperimentalRun.task_id == task_uuid,
            ExperimentalRun.condition_id == condition_id,
        )
        .order_by(ExperimentalRun.run_number.asc())
        .all()
    )

    observed_repetitions = len(runs)
    n_unobserved = max(0, scheduled_repetitions - observed_repetitions)

    completed_repetitions = 0
    failed_count = 0
    timed_out_count = 0
    in_progress_count = 0
    n_abandoned = 0
    n_successful = 0
    n_failed = 0
    n_indeterminate = 0

    quality_scores: List[float] = []
    latencies: List[float] = []
    tokens: List[float] = []

    for run in runs:
        if run.status == "ABANDONED":
            n_abandoned += 1
        elif run.status == "TIMED_OUT":
            timed_out_count += 1
            n_failed += 1
            # Apply timeout ceiling for latency
            latencies.append(float(TIMEOUT_CEILING_MS))
        elif run.status == "FAILED":
            failed_count += 1
            n_failed += 1
            # Collect latency strictly from timestamps (with legacy fallback)
            lat_val = extract_run_latency_agg(run)
            if lat_val is not None:
                latencies.append(lat_val)
        elif run.status in ("PENDING", "RUNNING"):
            in_progress_count += 1
            n_indeterminate += 1
        elif run.status == "COMPLETED":
            completed_repetitions += 1
            # Check for latest valid evaluation result
            eval_result = get_latest_evaluation_result(db, run.id, evaluator_type=evaluator_type)

            # Evaluate task success status
            if eval_result is not None:
                if eval_result.task_success is True:
                    n_successful += 1
                elif eval_result.task_success is False:
                    n_failed += 1
                else:
                    n_indeterminate += 1

                # Quality score
                if eval_result.rubric_quality_score is not None:
                    quality_scores.append(float(eval_result.rubric_quality_score))
            else:
                # Fallback to legacy performance measurement if no evaluation_results record exists
                pm = run.performance_measurement
                if pm is not None and (pm.rubric_quality_score is not None or pm.constraint_success is not None):
                    # Check operational success
                    rules_pass = pm.constraint_success is True
                    qual_pass = pm.rubric_quality_score is not None and pm.rubric_quality_score >= 0.70
                    if rules_pass and qual_pass:
                        n_successful += 1
                    elif pm.constraint_success is False or (pm.rubric_quality_score is not None and pm.rubric_quality_score < 0.70):
                        n_failed += 1
                    else:
                        n_indeterminate += 1

                    if pm.rubric_quality_score is not None:
                        quality_scores.append(float(pm.rubric_quality_score))
                else:
                    # Completed pipeline without evaluation record is indeterminate
                    n_indeterminate += 1

            # Telemetry collection for completed runs
            lat_val = extract_run_latency_agg(run)
            if lat_val is not None:
                latencies.append(lat_val)

            if run.performance_measurement and run.performance_measurement.total_tokens is not None:
                tokens.append(float(run.performance_measurement.total_tokens))
        else:
            # Any unhandled terminal status counts as indeterminate
            n_indeterminate += 1

    # 2. Enforce 5-State Accounting Identity
    accounting = FiveStateAccounting(
        n_scheduled=scheduled_repetitions,
        n_successful=n_successful,
        n_failed=n_failed,
        n_indeterminate=n_indeterminate,
        n_unobserved=n_unobserved,
        n_abandoned=n_abandoned,
    )
    accounting.validate()

    # 3. Calculate statistical summaries
    mean_q, std_q = calculate_sample_mean_std(quality_scores)
    mean_t, std_t = calculate_sample_mean_std(latencies)
    mean_c, std_c = calculate_sample_mean_std(tokens)

    j_eff = calculate_efficiency_index(mean_q, mean_t)
    ocr = round(completed_repetitions / scheduled_repetitions, 4) if scheduled_repetitions > 0 else None

    # 4. Aggregation status & Pareto eligibility
    if completed_repetitions == scheduled_repetitions:
        agg_status = "COMPLETE"
    elif completed_repetitions > 0:
        agg_status = "PARTIAL"
    else:
        agg_status = "UNAVAILABLE"

    # Pareto eligibility: COMPLETE status AND non-null quality, latency, tokens
    pareto_eligible = (
        agg_status == "COMPLETE"
        and mean_q is not None
        and mean_t is not None
        and mean_c is not None
    )

    # 5. Fetch or create the aggregate record
    aggregate = (
        db.query(TaskEvaluationAggregate)
        .filter(
            TaskEvaluationAggregate.task_id == task_uuid,
            TaskEvaluationAggregate.condition_id == condition_id,
        )
        .with_for_update()
        .one_or_none()
    )

    now = datetime.now(timezone.utc)
    if aggregate is None:
        aggregate = TaskEvaluationAggregate(
            task_id=task_uuid,
            condition_id=condition_id,
        )
        db.add(aggregate)

    # Update counts
    aggregate.scheduled_repetitions = scheduled_repetitions
    aggregate.observed_repetitions = observed_repetitions
    aggregate.completed_repetitions = completed_repetitions
    aggregate.failed_count = failed_count
    aggregate.timed_out_count = timed_out_count
    aggregate.in_progress_count = in_progress_count
    aggregate.unobserved_runs_count = n_unobserved
    aggregate.abandoned_runs_count = n_abandoned
    aggregate.successful_evaluations_count = n_successful
    aggregate.failed_evaluations_count = n_failed
    aggregate.indeterminate_evaluations_count = n_indeterminate
    aggregate.evaluable_runs_count = accounting.n_evaluable

    # Update rates and metrics
    aggregate.operational_completion_rate = ocr
    aggregate.task_success_rate = accounting.task_success_rate
    aggregate.evaluation_coverage = accounting.evaluation_coverage
    aggregate.mean_quality = mean_q
    aggregate.std_quality = std_q
    aggregate.mean_latency_ms = mean_t
    aggregate.std_latency_ms = std_t
    aggregate.mean_total_tokens = mean_c
    aggregate.std_total_tokens = std_c
    aggregate.efficiency_index_j_eff = j_eff

    # Update status
    aggregate.aggregation_status = agg_status
    aggregate.pareto_eligible = pareto_eligible
    aggregate.last_calculated_at = now
    aggregate.telemetry_completeness = {
        "quality_sample_count": len(quality_scores),
        "latency_sample_count": len(latencies),
        "token_sample_count": len(tokens),
        "all_objectives_available": pareto_eligible,
    }

    db.flush()
    return aggregate


def evaluate_cell_pareto_dominance(
    agg_x: TaskEvaluationAggregate,
    agg_y: TaskEvaluationAggregate,
) -> Tuple[bool, bool]:
    """Evaluate tri-objective Pareto dominance between two task-condition cells (X ≻ Y).

    Objectives:
      - Quality (Q): Maximize
      - Latency (T): Minimize
      - Tokens (C): Minimize

    Both cells must be pareto_eligible. If either is ineligible, returns (False, False).

    Args:
        agg_x: Candidate cell X aggregate.
        agg_y: Target cell Y aggregate.

    Returns:
        Tuple of (x_dominates_y: bool, is_comparable: bool).
    """
    if not (agg_x.pareto_eligible and agg_y.pareto_eligible):
        return False, False

    return evaluate_pareto_dominance(
        q_x=agg_x.mean_quality,
        t_x=agg_x.mean_latency_ms,
        c_x=agg_x.mean_total_tokens,
        q_y=agg_y.mean_quality,
        t_y=agg_y.mean_latency_ms,
        c_y=agg_y.mean_total_tokens,
    )


def find_pareto_frontier(
    aggregates: List[TaskEvaluationAggregate],
) -> List[TaskEvaluationAggregate]:
    """Identify the non-dominated Pareto frontier among eligible task-condition cells.

    Filters out ineligible cells and computes pairwise dominance.
    Preserves ties and incomparable trade-offs.

    Args:
        aggregates: List of candidate TaskEvaluationAggregate records.

    Returns:
        List of non-dominated TaskEvaluationAggregate records.
    """
    eligible = [a for a in aggregates if a.pareto_eligible]
    if not eligible:
        return []

    frontier = []
    for candidate in eligible:
        is_dominated = False
        for rival in eligible:
            if candidate.id == rival.id:
                continue
            dominates, available = evaluate_cell_pareto_dominance(rival, candidate)
            if available and dominates:
                is_dominated = True
                break
        if not is_dominated:
            frontier.append(candidate)

    return frontier

