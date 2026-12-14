"""AETHER Adaptive Intelligence and Historical Experience Routes.

Provides empirical experience store telemetry, posterior distributions,
cold-start status, Pareto frontier tracking, and explainable decision records.
"""

from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from backend.database import get_db
from backend.models import (
    HistoricalPerformanceRecord,
    TeamSelectionDecision,
    ExperimentalRun,
    AgentExecutionRecord,
    TaskEvaluationAggregate,
    PerformanceMeasurement,
    Task,
)
from backend.schemas import (
    AdaptiveOverviewResponse,
    HistoryOverviewResponse,
    AgentHistorySchema,
    HistorySnapshotSchema,
    HeatCellSchema,
    TrendPointSchema,
    RepetitionBarrierSchema,
    PosteriorSchema,
    ParetoPointSchema,
    AdaptiveDecisionSchema,
)
from backend.routes.metrics import get_dashboard_summary

router = APIRouter(tags=["Adaptive Intelligence & History"])


@router.get("/api/history/records", response_model=List[Dict[str, Any]])
def get_historical_records(db: Session = Depends(get_db)):
    """Retrieve raw empirical experience records from HistoricalPerformanceRecord."""
    records = (
        db.query(HistoricalPerformanceRecord)
        .order_by(HistoricalPerformanceRecord.last_updated_at.desc())
        .all()
    )
    results = []
    for r in records:
        results.append({
            "id": str(r.id),
            "task_category": r.task_category,
            "complexity_level": r.complexity_level,
            "topology_signature": r.topology_signature,
            "protocol_origin": r.protocol_origin,
            "sample_count": r.sample_count,
            "mean_wall_clock_ms": r.mean_wall_clock_ms,
            "std_wall_clock_ms": r.std_wall_clock_ms,
            "mean_quality_score": r.mean_quality_score,
            "std_quality_score": r.std_quality_score,
            "mean_tokens": r.mean_tokens,
            "success_rate": r.success_rate,
            "source_run_ids": [str(x) for x in (r.source_run_ids or [])],
            "last_updated_at": r.last_updated_at.isoformat() if r.last_updated_at else None,
        })
    return results


@router.get("/api/history/overview", response_model=HistoryOverviewResponse)
def get_history_overview(db: Session = Depends(get_db)):
    """Retrieve historical performance overview, agent statistics, domain heatmap, and repetition barrier."""
    roles = ["researcher", "analyst", "writer", "reviewer"]
    domains = [
        "Technical Reasoning",
        "Synthesis & Summarization",
        "Structured Extraction",
        "Analysis & Critique",
    ]

    # Agent statistics
    agent_stats: List[AgentHistorySchema] = []
    for r in roles:
        role_filter = f"%{r}%"
        # Total executions
        execs = (
            db.query(AgentExecutionRecord)
            .join(AgentExecutionRecord.run)
            .filter(AgentExecutionRecord.agent_name.ilike(role_filter))
            .all()
        )
        
        successes = sum(1 for e in execs if e.status and e.status.upper() in ("COMPLETED", "SUCCESS"))
        failures = sum(1 for e in execs if e.status and e.status.upper() in ("FAILED", "ERROR"))
        
        # Partition into calibration vs held-out by task protocol_split
        eligible_samples = 0
        held_out_samples = 0
        latencies = []
        tokens_list = []
        
        for e in execs:
            if e.run and e.run.task:
                split = (e.run.task.protocol_split or "CALIBRATION").upper()
                if "CALIB" in split:
                    eligible_samples += 1
                else:
                    held_out_samples += 1
            else:
                eligible_samples += 1

            if e.latency_ms is not None:
                latencies.append(e.latency_ms)
            total_tok = (e.prompt_tokens or 0) + (e.completion_tokens or 0)
            if total_tok > 0:
                tokens_list.append(total_tok)

        mean_lat = round(sum(latencies) / len(latencies), 1) if latencies else None
        mean_tok = round(sum(tokens_list) / len(tokens_list), 1) if tokens_list else None

        agent_stats.append(
            AgentHistorySchema(
                role=r,
                eligibleSamples=eligible_samples,
                heldOutSamples=held_out_samples,
                successes=successes,
                failures=failures,
                meanQuality=None,
                meanLatencyMs=mean_lat,
                meanTokens=mean_tok,
            )
        )

    # Domain Heatmap
    heatmap: List[HeatCellSchema] = []
    for r in roles:
        role_filter = f"%{r}%"
        for d in domains:
            domain_execs = (
                db.query(AgentExecutionRecord)
                .join(AgentExecutionRecord.run)
                .join(ExperimentalRun.task)
                .filter(
                    AgentExecutionRecord.agent_name.ilike(role_filter),
                    Task.category.ilike(f"%{d}%"),
                )
                .all()
            )
            count = len(domain_execs)
            heatmap.append(
                HeatCellSchema(
                    role=r,
                    domain=d,
                    meanQuality=None,
                    samples=count,
                )
            )

    # Snapshots (currently no manual snapshot persistence in DB)
    snapshots: List[HistorySnapshotSchema] = []

    # Barrier status
    repetition_barrier = RepetitionBarrierSchema(
        status="not_met",
        detail="Repetition barrier not met: protocol requires finalized technical repetition batch runs.",
    )

    dash = get_dashboard_summary(db=db)

    return HistoryOverviewResponse(
        agents=agent_stats,
        snapshots=snapshots,
        heatmap=heatmap,
        trend=dash.trend,
        repetitionBarrier=repetition_barrier,
    )


@router.get("/api/adaptive/overview", response_model=AdaptiveOverviewResponse)
def get_adaptive_overview(db: Session = Depends(get_db)):
    """Retrieve adaptive controller status, Thompson posterior estimates, Pareto points, and decisions."""
    evidence_count = db.query(HistoricalPerformanceRecord).count()
    cold_start = evidence_count < 5

    # Beta posteriors: uninformative Beta(1,1) if cold start, else empirical updates
    roles = ["researcher", "analyst", "writer", "reviewer"]
    posteriors: List[PosteriorSchema] = []
    for r in roles:
        execs = (
            db.query(AgentExecutionRecord)
            .filter(AgentExecutionRecord.agent_name.ilike(f"%{r}%"))
            .all()
        )
        succ = sum(1 for e in execs if e.status and e.status.upper() in ("COMPLETED", "SUCCESS"))
        fail = sum(1 for e in execs if e.status and e.status.upper() in ("FAILED", "ERROR"))
        
        alpha = 1.0 + succ
        beta = 1.0 + fail
        sample = round(alpha / (alpha + beta), 3)

        posteriors.append(
            PosteriorSchema(
                role=r,
                alpha=float(alpha),
                beta=float(beta),
                thompsonSample=sample,
            )
        )

    # Pareto points from TaskEvaluationAggregate
    pareto_aggs = (
        db.query(TaskEvaluationAggregate)
        .filter(TaskEvaluationAggregate.pareto_eligible == True)
        .all()
    )
    pareto_points: List[ParetoPointSchema] = []
    for p in pareto_aggs:
        group = "A" if "A" in str(p.condition_id) else ("B" if "B" in str(p.condition_id) else "C")
        pareto_points.append(
            ParetoPointSchema(
                id=str(p.id),
                group=group,
                quality=p.mean_quality or 0.0,
                latencyMs=int(p.mean_latency_ms or 0),
                tokens=int(p.mean_total_tokens) if p.mean_total_tokens else None,
                onFrontier=True,
            )
        )

    # Recent decisions
    decisions_db = (
        db.query(TeamSelectionDecision)
        .options(
            joinedload(TeamSelectionDecision.explanation),
            joinedload(TeamSelectionDecision.run),
        )
        .order_by(TeamSelectionDecision.created_at.desc())
        .limit(20)
        .all()
    )
    decisions: List[AdaptiveDecisionSchema] = []
    for d in decisions_db:
        group = "A" if "A" in str(d.condition_id) else ("B" if "B" in str(d.condition_id) else "C")
        selected_roles = [str(x).lower() for x in (d.selected_topology or [])]
        summary_text = (
            d.explanation.justification_text
            if d.explanation and d.explanation.justification_text
            else f"Team selected: {', '.join(selected_roles)}"
        )
        decisions.append(
            AdaptiveDecisionSchema(
                decisionId=str(d.id),
                runId=str(d.run_id),
                group=group,
                at=d.created_at.isoformat() if d.created_at else "",
                selected=selected_roles,
                summary=summary_text,
            )
        )

    dash = get_dashboard_summary(db=db)

    return AdaptiveOverviewResponse(
        coldStart=cold_start,
        eligibleEvidence=evidence_count,
        latestSnapshotId=None,
        posteriors=posteriors,
        pareto=pareto_points,
        decisions=decisions,
        groups=dash.groups,
    )

