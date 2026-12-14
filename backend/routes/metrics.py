"""AETHER Dashboard and Condition Comparison Metrics Routes.

Computes live research KPIs, group comparisons (Groups A, B, C),
agent utilization metrics, and condition cell statistics.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from backend.database import get_db
from backend.models import (
    ExperimentalRun,
    AgentExecutionRecord,
    PerformanceMeasurement,
    TaskEvaluationAggregate,
    Task,
    ExperimentBatch,
)
from backend.schemas import (
    DashboardSummaryResponse,
    GroupSummarySchema,
    AgentUtilizationSchema,
    TrendPointSchema,
    ConditionComparisonItem,
)
from backend.routes.common import (
    format_execution_run_response,
    condition_to_group,
)

router = APIRouter(tags=["Metrics & Dashboard"])


@router.get("/api/dashboard/summary", response_model=DashboardSummaryResponse)
@router.get("/api/metrics/dashboard", response_model=DashboardSummaryResponse)
def get_dashboard_summary(db: Session = Depends(get_db)):
    """Retrieve top-level KPI metrics, agent utilization, group summaries, and recent runs."""
    total_runs = db.query(ExperimentalRun).count()
    succeeded = (
        db.query(ExperimentalRun)
        .filter(ExperimentalRun.status.in_(["COMPLETED", "SUCCESS"]))
        .count()
    )
    failed = (
        db.query(ExperimentalRun)
        .filter(ExperimentalRun.status.in_(["FAILED", "ERROR"]))
        .count()
    )

    # Telemetry aggregates
    perf_stats = (
        db.query(
            func.avg(PerformanceMeasurement.wall_clock_ms),
            func.sum(PerformanceMeasurement.total_tokens),
            func.count(PerformanceMeasurement.id),
        )
        .first()
    )
    mean_latency = float(perf_stats[0]) if perf_stats and perf_stats[0] is not None else None
    total_tokens = int(perf_stats[1]) if perf_stats and perf_stats[1] is not None else None

    # Token completeness
    runs_with_tokens = (
        db.query(PerformanceMeasurement)
        .filter(PerformanceMeasurement.total_tokens.isnot(None))
        .count()
    )
    if total_runs == 0 or runs_with_tokens == 0:
        token_completeness = "missing"
    elif runs_with_tokens == total_runs:
        token_completeness = "complete"
    else:
        token_completeness = "partial"

    # Agent utilization
    roles = ["researcher", "analyst", "writer", "reviewer"]
    agent_utilization: List[AgentUtilizationSchema] = []
    for r in roles:
        count = (
            db.query(AgentExecutionRecord)
            .filter(AgentExecutionRecord.agent_name.ilike(f"%{r}%"))
            .count()
        )
        agent_utilization.append(AgentUtilizationSchema(role=r, invocations=count))

    # Groups summaries: A, B, C
    groups: List[GroupSummarySchema] = []
    for g_id in ["A", "B", "C"]:
        cond_pattern = f"%GROUP_{g_id}%"
        g_runs = (
            db.query(ExperimentalRun)
            .filter(ExperimentalRun.condition_id.ilike(cond_pattern))
            .all()
        )
        run_count = len(g_runs)
        if run_count > 0:
            succ_count = sum(1 for r in g_runs if r.status in ("COMPLETED", "SUCCESS"))
            success_rate = round(succ_count / run_count, 3)
            
            # Latency and token means
            latencies = [
                r.performance_measurement.wall_clock_ms
                for r in g_runs
                if r.performance_measurement and r.performance_measurement.wall_clock_ms is not None
            ]
            tokens_list = [
                r.performance_measurement.total_tokens
                for r in g_runs
                if r.performance_measurement and r.performance_measurement.total_tokens is not None
            ]
            qualities = [
                r.performance_measurement.rubric_quality_score
                for r in g_runs
                if r.performance_measurement and r.performance_measurement.rubric_quality_score is not None
            ]

            mean_lat = round(sum(latencies) / len(latencies), 1) if latencies else None
            mean_tok = round(sum(tokens_list) / len(tokens_list), 1) if tokens_list else None
            mean_qual = round(sum(qualities) / len(qualities), 3) if qualities else None
        else:
            success_rate = None
            mean_lat = None
            mean_tok = None
            mean_qual = None

        groups.append(
            GroupSummarySchema(
                group=g_id,
                runs=run_count,
                successRate=success_rate,
                meanQuality=mean_qual,
                meanLatencyMs=mean_lat,
                meanTokens=mean_tok,
            )
        )

    # Batch trend (if batches exist)
    batches = db.query(ExperimentBatch).order_by(ExperimentBatch.created_at.asc()).all()
    trend: List[TrendPointSchema] = []
    for b in batches:
        # compute quality per group in this batch
        q_by_group = {"A": None, "B": None, "C": None}
        for g_id in ["A", "B", "C"]:
            cond_pattern = f"%GROUP_{g_id}%"
            b_runs = (
                db.query(ExperimentalRun)
                .filter(
                    ExperimentalRun.batch_id == b.id,
                    ExperimentalRun.condition_id.ilike(cond_pattern),
                )
                .all()
            )
            q_vals = [
                r.performance_measurement.rubric_quality_score
                for r in b_runs
                if r.performance_measurement and r.performance_measurement.rubric_quality_score is not None
            ]
            if q_vals:
                q_by_group[g_id] = round(sum(q_vals) / len(q_vals), 3)
        trend.append(TrendPointSchema(label=b.name, A=q_by_group["A"], B=q_by_group["B"], C=q_by_group["C"]))

    # Recent runs (up to 10)
    recent = (
        db.query(ExperimentalRun)
        .options(
            joinedload(ExperimentalRun.task),
            joinedload(ExperimentalRun.condition),
            joinedload(ExperimentalRun.agent_executions),
            joinedload(ExperimentalRun.performance_measurement),
            joinedload(ExperimentalRun.decision),
            joinedload(ExperimentalRun.evaluations),
        )
        .order_by(ExperimentalRun.created_at.desc())
        .limit(10)
        .all()
    )
    recent_runs = [format_execution_run_response(r) for r in recent]

    return DashboardSummaryResponse(
        totalRuns=total_runs,
        succeeded=succeeded,
        failed=failed,
        meanLatencyMs=mean_latency,
        totalTokens=total_tokens,
        tokenCompleteness=token_completeness,
        agentUtilization=agent_utilization,
        groups=groups,
        trend=trend,
        recentRuns=recent_runs,
    )


@router.get("/api/metrics/conditions", response_model=List[ConditionComparisonItem])
def get_condition_metrics(db: Session = Depends(get_db)):
    """Retrieve comparative statistical cell aggregates from TaskEvaluationAggregate."""
    aggregates = (
        db.query(TaskEvaluationAggregate)
        .options(joinedload(TaskEvaluationAggregate.task))
        .all()
    )
    results: List[ConditionComparisonItem] = []
    for agg in aggregates:
        task_key = agg.task.task_key if agg.task else str(agg.task_id)
        results.append(
            ConditionComparisonItem(
                task_id=str(agg.task_id),
                task_key=task_key,
                condition_id=agg.condition_id,
                task_success_rate=agg.task_success_rate,
                mean_quality=agg.mean_quality,
                mean_latency_ms=agg.mean_latency_ms,
                mean_total_tokens=agg.mean_total_tokens,
                efficiency_index_j_eff=agg.efficiency_index_j_eff,
                aggregation_status=agg.aggregation_status,
                pareto_eligible=agg.pareto_eligible,
            )
        )
    return results

