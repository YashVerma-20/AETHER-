"""AETHER Phase 6.3B.3: Adaptive Pipeline End-to-End Integration and Multi-Task Sequence Validation.

Verifies the end-to-end integration of the Group C history-informed adaptive selector
across the approved 60-task benchmark sequence (Tasks 1-40 calibration, Tasks 41-60 held-out).

20 Required Test Invariants:
 1. test_01_empty_initial_snapshot_for_task_1: Task 1 begins with empty snapshot S0.
 2. test_02_successful_chronological_accumulation: Chronological evidence accumulation across Tasks 1..k.
 3. test_03_rejection_of_current_task_leakage: Prequential isolation prevents current task outcomes from entering its snapshot.
 4. test_04_rejection_of_future_task_leakage: Snapshots with future tasks or future watermarks are rejected.
 5. test_05_same_snapshot_across_three_repetitions: All repetitions of task k share the exact same prior snapshot S(k-1).
 6. test_06_correct_watermark_progression: Monotonic watermark progression S0..S40.
 7. test_07_duplicate_run_rejection: Duplicate source run rejection at worker and pool levels.
 8. test_08_invalid_telemetry_rejection: Historical store rejects invalid telemetry (Gate 5).
 9. test_09_calibration_only_historical_updates: Only calibration tasks update historical store (Gate 2).
10. test_10_exact_s40_freeze: S40 calibration freeze (is_frozen=True, watermark=40, ID=S40_FROZEN_HELD_OUT).
11. test_11_shared_frozen_snapshot_across_all_held_out_tasks: All held-out tasks (41-60) share identical frozen S40 snapshot.
12. test_12_held_out_update_rejection: Held-out task runs are rejected by historical store (Gate 2).
13. test_13_held_out_cross_task_leakage_rejection: Held-out tasks cannot receive outcomes from other held-out tasks.
14. test_14_group_a_isolation: Group A runs execute fixed baseline, never update historical store.
15. test_15_group_b_isolation: Group B runs execute heuristic selector, never query/update historical store.
16. test_16_group_c_fallback_provenance: Group C fallback records provenance, delegates to Group B, preserves condition_id.
17. test_17_candidate_order_reproducibility: Deterministic candidate ordering and tie-breaking reproducibility.
18. test_18_snapshot_fingerprint_integrity: Snapshot immutability guard detects field tampering.
19. test_19_failure_and_recovery_behavior: Controlled execution fails closed on selector error (HTTP 500, rollback).
20. test_20_no_accidental_development_database_writes: Isolation safety blocks direct connections to development engine.
"""

import copy
import hashlib
import time
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Tuple
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.database import engine as dev_engine
from backend.database_safety import DatabaseSafetyError
from backend.evaluation.finalizer import create_experiment_batch
from backend.evaluation.historical_worker import (
    process_run_for_historical_store,
    HistoricalUpdateStatus,
    EligibilityGate,
)
from backend.models import (
    Task,
    ExperimentalCondition,
    ExperimentalRun,
    TeamSelectionDecision,
    DecisionExplanation,
    EvaluationResult,
    PerformanceMeasurement,
    HistoricalPerformanceRecord,
    AgentExecutionRecord,
)
from backend.routing.adaptive_selector import (
    GroupCAdaptiveSelector,
    EvidenceSnapshot,
    ContaminatedSnapshotError,
    validate_snapshot_mandatory_integrity,
    validate_snapshot_chronology,
    retrieve_authoritative_evidence_pool,
    resolve_task_chronology_index,
    select_team_adaptively,
    persist_adaptive_selection_decision,
    FALLBACK_TYPE_COLD_START,
    STATUS_SUCCESS,
)
from backend.routing.heuristic_selector import select_team_heuristically
from backend.routing.registry import (
    AGENT_RESEARCHER,
    AGENT_ANALYST,
    AGENT_WRITER,
    AGENT_REVIEWER,
)
from backend.routing.schemas import (
    HistoricalTopologyAggregate,
    TaskAnalysisResult,
)
from backend.routing.task_analyzer import (
    TaskAnalyzer,
    DOMAIN_TECHNICAL_REASONING,
    DOMAIN_SYNTHESIS_SUMMARIZATION,
)


# ==============================================================================
# Helper Fixtures and Factories
# ==============================================================================

@pytest.fixture
def mock_clean_pipeline():
    """Mock BaselineWorkflow returning a valid multi-agent execution trace."""
    mock_inst = MagicMock()
    mock_inst.run.return_value = {
        "status": "COMPLETED",
        "error_message": None,
        "final_output": "Comprehensive technical synthesis and verification document.",
        "reviewer_output": {
            "passed": True,
            "issues_detected": [],
            "review_summary": "Passed all quality criteria.",
            "rubric_assessment": {
                "correctness_score": 1.00,
                "completeness_score": 0.75,
                "coherence_score": 1.00,
                "relevance_score": 1.00,
            },
        },
        "node_traces": [
            {
                "agent_name": "Researcher",
                "execution_order": 1,
                "status": "COMPLETED",
                "latency_ms": 320,
                "prompt_tokens": 120,
                "completion_tokens": 60,
            },
            {
                "agent_name": "Analyst",
                "execution_order": 2,
                "status": "COMPLETED",
                "latency_ms": 410,
                "prompt_tokens": 180,
                "completion_tokens": 90,
            },
            {
                "agent_name": "Writer",
                "execution_order": 3,
                "status": "COMPLETED",
                "latency_ms": 500,
                "prompt_tokens": 270,
                "completion_tokens": 150,
            },
            {
                "agent_name": "Reviewer",
                "execution_order": 4,
                "status": "COMPLETED",
                "latency_ms": 250,
                "prompt_tokens": 420,
                "completion_tokens": 50,
            },
        ],
    }
    return mock_inst


from backend.routes.tasks import ensure_experimental_condition

def ensure_conditions(db: Session):
    """Ensure experimental conditions GROUP_A, GROUP_B, and GROUP_C exist."""
    for cid in ["GROUP_A", "GROUP_B", "GROUP_C"]:
        ensure_experimental_condition(db, cid)


def make_benchmark_task(
    db: Session,
    task_index: int,
    category: str = DOMAIN_TECHNICAL_REASONING,
    complexity: int = 1,
) -> Task:
    """Create or retrieve a registered benchmark task adhering to catalog indexing."""
    task_key = f"AETHER-TASK-{task_index:03d}"
    task = db.query(Task).filter_by(task_key=task_key).first()
    if task:
        return task

    split = "CALIBRATION" if task_index <= 40 else "HELD_OUT"
    task = Task(
        id=uuid.uuid4(),
        task_key=task_key,
        title=f"Benchmark Task {task_index:03d} ({split})",
        category=category,
        complexity_level=complexity,
        protocol_split=split,
        prompt=f"Execute rigorous reasoning on benchmark specification {task_index:03d}.",
        deterministic_constraints={"required_sections": ["### Analysis", "### Conclusion"]},
    )
    db.add(task)
    db.flush()
    return task


def record_successful_run(
    db: Session,
    task: Task,
    condition_id: str = "GROUP_C",
    run_number: int = 1,
    topology: List[str] = None,
    quality: float = 0.85,
    latency_ms: int = 1200,
    total_tokens: int = 1100,
) -> Tuple[ExperimentalRun, EvaluationResult]:
    """Record a fully evaluated experimental run in the database."""
    if topology is None:
        topology = ["Analyst", "Writer"]

    run = ExperimentalRun(
        id=uuid.uuid4(),
        task_id=task.id,
        condition_id=condition_id,
        run_number=run_number,
        status="COMPLETED",
        model_id="qwen2.5:7b",
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc) + timedelta(milliseconds=latency_ms),
    )
    db.add(run)

    measurement = PerformanceMeasurement(
        id=uuid.uuid4(),
        run_id=run.id,
        wall_clock_ms=latency_ms,
        total_prompt_tokens=total_tokens // 2,
        total_completion_tokens=total_tokens // 2,
        total_tokens=total_tokens,
        constraint_success=True,
        constraint_details={"passed": True},
        rubric_quality_score=quality,
        rubric_correctness=quality,
        rubric_completeness=quality,
        rubric_coherence=quality,
        rubric_relevance=quality,
        evaluated_by="AUTOMATED",
    )
    db.add(measurement)

    decision = TeamSelectionDecision(
        id=uuid.uuid4(),
        run_id=run.id,
        task_id=task.id,
        condition_id=condition_id,
        selected_topology=topology,
        candidate_topologies=[topology],
        confidence_score=1.0,
    )
    db.add(decision)

    evaluation = EvaluationResult(
        id=uuid.uuid4(),
        run_id=run.id,
        evaluator_type="AUTOMATED",
        evaluation_sequence=1,
        status="SUCCESS",
        task_success=True,
        rubric_quality_score=quality,
        rubric_correctness=quality,
        rubric_completeness=quality,
        rubric_coherence=quality,
        rubric_relevance=quality,
        telemetry_snapshot={
            "wall_clock_ms": latency_ms,
            "total_tokens": total_tokens,
            "constraint_score": 1.0,
        },
    )
    db.add(evaluation)

    for idx, agent_name in enumerate(topology, 1):
        p_tok = (total_tokens // (2 * len(topology))) if total_tokens is not None else None
        c_tok = (total_tokens // (2 * len(topology))) if total_tokens is not None else None
        exec_rec = AgentExecutionRecord(
            id=uuid.uuid4(),
            run_id=run.id,
            agent_name=agent_name,
            execution_order=idx,
            status="COMPLETED",
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            latency_ms=(latency_ms // len(topology)) if latency_ms is not None else 100,
        )
        db.add(exec_rec)

    db.flush()
    return run, evaluation


# ==============================================================================
# 20 Test Cases: Adaptive Pipeline End-to-End Validation
# ==============================================================================

class TestAdaptivePipelineEndToEnd:
    """Validates the 20 mandatory end-to-end integration and isolation invariants."""

    def test_01_empty_initial_snapshot_for_task_1(self, test_db_session: Session):
        """1. Task 1 begins with empty snapshot S0 (records=[], watermark=0) and delegates to Group B cold-start."""
        ensure_conditions(test_db_session)
        task_1 = make_benchmark_task(test_db_session, 1)

        selector = GroupCAdaptiveSelector(db_session=test_db_session)
        snapshot = selector.retrieve_calibration_snapshot(current_task_id=task_1.task_key)

        assert snapshot.snapshot_id == "S0_task_001_empty"
        assert snapshot.watermark == 0
        assert len(snapshot.records) == 0
        assert snapshot.protocol_split == "CALIBRATION"
        assert snapshot.is_frozen is False

        # Select team on Task 1
        analyzer = TaskAnalyzer()
        analysis = analyzer.analyze_task(task_prompt=task_1.prompt, task_key=task_1.task_key, db_task=task_1)
        decision = selector.select_team(task_analysis=analysis, snapshot=snapshot, run_number=1)

        assert decision.status in (STATUS_SUCCESS, "FALLBACK_APPLIED")
        assert decision.condition_id == "GROUP_C"
        assert decision.fallback_type == FALLBACK_TYPE_COLD_START
        assert decision.delegated_to_condition == "GROUP_B"
        assert decision.evidence_snapshot_id == "S0_task_001_empty"

    def test_02_successful_chronological_accumulation(self, test_db_session: Session):
        """2. Chronological evidence accumulation across Tasks 1..k grows monotonically without omissions."""
        ensure_conditions(test_db_session)
        task_1 = make_benchmark_task(test_db_session, 1)
        task_2 = make_benchmark_task(test_db_session, 2)
        task_3 = make_benchmark_task(test_db_session, 3)

        # Execute and admit Task 1
        r1, _ = record_successful_run(test_db_session, task_1, condition_id="GROUP_C", run_number=1)
        hw1 = process_run_for_historical_store(db=test_db_session, run_id=r1.id)
        assert hw1.status == HistoricalUpdateStatus.ACCEPTED

        # Snapshot for Task 2 must contain Task 1 (watermark=1)
        selector = GroupCAdaptiveSelector(db_session=test_db_session)
        snap_t2 = selector.retrieve_calibration_snapshot(current_task_id=task_2.task_key)
        assert snap_t2.watermark == 1
        assert len(snap_t2.records) == 1
        assert str(task_1.id) in snap_t2.records[0].distinct_task_ids

        # Execute and admit Task 2
        r2, _ = record_successful_run(test_db_session, task_2, condition_id="GROUP_C", run_number=1)
        hw2 = process_run_for_historical_store(db=test_db_session, run_id=r2.id)
        assert hw2.status == HistoricalUpdateStatus.ACCEPTED

        # Snapshot for Task 3 must contain both Task 1 and Task 2 (watermark=2)
        snap_t3 = selector.retrieve_calibration_snapshot(current_task_id=task_3.task_key)
        assert snap_t3.watermark == 2
        all_included_tasks = set()
        for r in snap_t3.records:
            all_included_tasks.update(r.distinct_task_ids)
        assert str(task_1.id) in all_included_tasks
        assert str(task_2.id) in all_included_tasks

    def test_03_rejection_of_current_task_leakage(self, test_db_session: Session):
        """3. Prequential isolation prevents current task outcomes from entering its snapshot."""
        ensure_conditions(test_db_session)
        task_2 = make_benchmark_task(test_db_session, 2)

        # Construct contaminated aggregate containing Task 2's own ID
        leaked_agg = HistoricalTopologyAggregate(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            sample_count=1,
            distinct_tasks=1,
            distinct_task_ids=[str(task_2.id)],
            source_run_ids=[str(uuid.uuid4())],
            mean_task_success=1.0,
            mean_quality_score=0.90,
            mean_wall_clock_ms=1000.0,
            mean_token_cost=500.0,
            protocol_origin="CALIBRATION",
        )
        snap = EvidenceSnapshot(
            snapshot_id="S1_leaked_test",
            records=[leaked_agg],
            protocol_split="CALIBRATION",
            watermark=1,
            is_frozen=False,
        )

        # Attempting to validate snapshot for Task 2 must fail-closed
        with pytest.raises(ContaminatedSnapshotError, match="Current-task outcome leakage|contains outcomes from current task"):
            validate_snapshot_mandatory_integrity(snapshot=snap, target_task=task_2, db=test_db_session)

    def test_04_rejection_of_future_task_leakage(self, test_db_session: Session):
        """4. Snapshots containing future tasks or exceeding permitted watermark are rejected."""
        ensure_conditions(test_db_session)
        task_2 = make_benchmark_task(test_db_session, 2)
        task_5 = make_benchmark_task(test_db_session, 5)

        # Future task evidence in snapshot
        future_agg = HistoricalTopologyAggregate(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            sample_count=1,
            distinct_tasks=1,
            distinct_task_ids=[str(task_5.id)],
            source_run_ids=[str(uuid.uuid4())],
            mean_task_success=1.0,
            mean_quality_score=0.90,
            mean_wall_clock_ms=1000.0,
            mean_token_cost=500.0,
            protocol_origin="CALIBRATION",
        )
        snap_future = EvidenceSnapshot(
            snapshot_id="S1_future_leakage",
            records=[future_agg],
            protocol_split="CALIBRATION",
            watermark=1,
            is_frozen=False,
        )

        with pytest.raises(ContaminatedSnapshotError, match="Future task outcome leakage|contains outcomes from future calibration task"):
            validate_snapshot_mandatory_integrity(snapshot=snap_future, target_task=task_2, db=test_db_session)

        # Future watermark (watermark=3 for Task 2 where max allowed is 1)
        snap_bad_wm = EvidenceSnapshot(
            snapshot_id="S3_bad_wm",
            records=[],
            protocol_split="CALIBRATION",
            watermark=3,
            is_frozen=False,
        )
        with pytest.raises(ContaminatedSnapshotError, match="watermark 3 exceeds maximum permitted watermark 1"):
            validate_snapshot_mandatory_integrity(snapshot=snap_bad_wm, target_task=task_2, db=test_db_session)

    def test_05_same_snapshot_across_three_repetitions(self, test_db_session: Session):
        """5. All three repetitions r1, r2, r3 of task k share the exact same pre-task snapshot S(k-1)."""
        ensure_conditions(test_db_session)
        task_1 = make_benchmark_task(test_db_session, 1)
        task_2 = make_benchmark_task(test_db_session, 2)

        # Admit Task 1
        r1, _ = record_successful_run(test_db_session, task_1, condition_id="GROUP_C", run_number=1)
        process_run_for_historical_store(db=test_db_session, run_id=r1.id)

        selector = GroupCAdaptiveSelector(db_session=test_db_session)

        # Snapshot for r1
        snap_r1 = selector.retrieve_calibration_snapshot(current_task_id=task_2.task_key)
        # Snapshot for r2
        snap_r2 = selector.retrieve_calibration_snapshot(current_task_id=task_2.task_key)
        # Snapshot for r3
        snap_r3 = selector.retrieve_calibration_snapshot(current_task_id=task_2.task_key)

        assert snap_r1.watermark == snap_r2.watermark == snap_r3.watermark == 1
        assert snap_r1.fingerprint == snap_r2.fingerprint == snap_r3.fingerprint
        assert snap_r1.snapshot_id == snap_r2.snapshot_id == snap_r3.snapshot_id == "S1_preq_task_002"

    def test_06_correct_watermark_progression(self, test_db_session: Session):
        """6. Monotonic watermark progression S0..S40; stale or future watermarks fail closed."""
        ensure_conditions(test_db_session)
        for k in [1, 5, 20, 40]:
            task = make_benchmark_task(test_db_session, k)
            req_wm = k - 1

            # Exact required watermark succeeds
            valid_snap = EvidenceSnapshot(
                snapshot_id=f"S{req_wm}_valid",
                records=[],
                protocol_split="CALIBRATION",
                watermark=req_wm,
                is_frozen=False,
            )
            assert validate_snapshot_mandatory_integrity(snapshot=valid_snap, target_task=task, db=test_db_session) is True

            # Stale watermark fails
            if req_wm > 0:
                stale_snap = EvidenceSnapshot(
                    snapshot_id=f"S{req_wm-1}_stale",
                    records=[],
                    protocol_split="CALIBRATION",
                    watermark=req_wm - 1,
                    is_frozen=False,
                )
                with pytest.raises(ContaminatedSnapshotError, match="stale or incomplete"):
                    validate_snapshot_mandatory_integrity(snapshot=stale_snap, target_task=task, db=test_db_session)

    def test_07_duplicate_run_rejection(self, test_db_session: Session):
        """7. Duplicate source run rejection at worker and pool resolution levels (Gate 7)."""
        ensure_conditions(test_db_session)
        task = make_benchmark_task(test_db_session, 1)
        run, _ = record_successful_run(test_db_session, task, condition_id="GROUP_C", run_number=1)

        # First admission succeeds
        res1 = process_run_for_historical_store(db=test_db_session, run_id=run.id)
        assert res1.status == HistoricalUpdateStatus.ACCEPTED

        # Second admission is idempotent and detected as ALREADY_PROCESSED
        res2 = process_run_for_historical_store(db=test_db_session, run_id=run.id)
        assert res2.status == HistoricalUpdateStatus.ALREADY_PROCESSED
        assert res2.failed_gate == EligibilityGate.GATE_7_DUPLICATE_PREVENTION

    def test_08_invalid_telemetry_rejection(self, test_db_session: Session):
        """8. Historical store rejects records with invalid telemetry (Gate 5)."""
        ensure_conditions(test_db_session)
        task = make_benchmark_task(test_db_session, 1)

        # Subcase A: Non-positive wall-clock time
        r_bad_time, ev_bad = record_successful_run(test_db_session, task, latency_ms=0)
        ev_bad.telemetry_snapshot = {"wall_clock_ms": 0, "total_tokens": 500}
        test_db_session.flush()
        hw_bad_time = process_run_for_historical_store(db=test_db_session, run_id=r_bad_time.id)
        assert hw_bad_time.status == HistoricalUpdateStatus.REJECTED
        assert hw_bad_time.failed_gate == EligibilityGate.GATE_5_COMPLETE_TELEMETRY

        # Subcase B: Missing quality score
        r_no_q, ev_no_q = record_successful_run(test_db_session, task, run_number=2, quality=None)
        ev_no_q.rubric_quality_score = None
        test_db_session.flush()
        hw_no_q = process_run_for_historical_store(db=test_db_session, run_id=r_no_q.id)
        assert hw_no_q.status == HistoricalUpdateStatus.REJECTED
        assert hw_no_q.failed_gate == EligibilityGate.GATE_5_COMPLETE_TELEMETRY

    def test_09_calibration_only_historical_updates(self, test_db_session: Session):
        """9. Only calibration tasks update historical store; custom tasks fail Gate 2."""
        ensure_conditions(test_db_session)
        custom_task = Task(
            id=uuid.uuid4(),
            task_key=f"CUSTOM-{uuid.uuid4().hex[:6]}",
            title="Custom Task",
            prompt="Prompt.",
            category="GENERAL",
            complexity_level=1,
            protocol_split="CUSTOM",
        )
        test_db_session.add(custom_task)
        test_db_session.flush()

        run, _ = record_successful_run(test_db_session, custom_task, condition_id="GROUP_C")
        res = process_run_for_historical_store(db=test_db_session, run_id=run.id)
        assert res.status == HistoricalUpdateStatus.REJECTED
        assert res.failed_gate == EligibilityGate.GATE_2_SPLIT

    def test_10_exact_s40_freeze(self, test_db_session: Session):
        """10. S40 calibration freeze requires is_frozen=True, watermark=40, ID=S40_FROZEN_HELD_OUT."""
        ensure_conditions(test_db_session)
        task_41 = make_benchmark_task(test_db_session, 41)

        # Valid frozen S40 snapshot
        frozen_snap = EvidenceSnapshot(
            snapshot_id="S40_FROZEN_HELD_OUT",
            records=[],
            protocol_split="HELD_OUT",
            watermark=40,
            is_frozen=True,
        )
        assert validate_snapshot_mandatory_integrity(snapshot=frozen_snap, target_task=task_41, db=test_db_session) is True

        # Unfrozen S40 snapshot fails
        unfrozen_snap = EvidenceSnapshot(
            snapshot_id="S40_FROZEN_HELD_OUT",
            records=[],
            protocol_split="HELD_OUT",
            watermark=40,
            is_frozen=False,
        )
        with pytest.raises(ContaminatedSnapshotError, match="requires a frozen S40 snapshot"):
            validate_snapshot_mandatory_integrity(snapshot=unfrozen_snap, target_task=task_41, db=test_db_session)

        # Incorrect snapshot ID fails
        bad_id_snap = EvidenceSnapshot(
            snapshot_id="CUSTOM_S40_ID",
            records=[],
            protocol_split="HELD_OUT",
            watermark=40,
            is_frozen=True,
        )
        with pytest.raises(ContaminatedSnapshotError, match="requires canonical frozen snapshot identity 'S40_FROZEN_HELD_OUT'"):
            validate_snapshot_mandatory_integrity(snapshot=bad_id_snap, target_task=task_41, db=test_db_session)

    def test_11_shared_frozen_snapshot_across_all_held_out_tasks(self, test_db_session: Session):
        """11. All held-out tasks (41-60) share identical frozen S40 snapshot and identical fingerprint."""
        ensure_conditions(test_db_session)
        task_1 = make_benchmark_task(test_db_session, 1)
        r1, _ = record_successful_run(test_db_session, task_1, condition_id="GROUP_C")
        process_run_for_historical_store(db=test_db_session, run_id=r1.id)

        selector = GroupCAdaptiveSelector(db_session=test_db_session)

        task_41 = make_benchmark_task(test_db_session, 41)
        task_50 = make_benchmark_task(test_db_session, 50)
        task_60 = make_benchmark_task(test_db_session, 60)

        snap_41 = selector.retrieve_calibration_snapshot(current_task_id=task_41.task_key)
        snap_50 = selector.retrieve_calibration_snapshot(current_task_id=task_50.task_key)
        snap_60 = selector.retrieve_calibration_snapshot(current_task_id=task_60.task_key)

        assert snap_41.snapshot_id == snap_50.snapshot_id == snap_60.snapshot_id == "S40_FROZEN_HELD_OUT"
        assert snap_41.watermark == snap_50.watermark == snap_60.watermark == 40
        assert snap_41.is_frozen == snap_50.is_frozen == snap_60.is_frozen is True
        assert snap_41.fingerprint == snap_50.fingerprint == snap_60.fingerprint

    def test_12_held_out_update_rejection(self, test_db_session: Session):
        """12. Held-out task runs are rejected by historical store (Gate 2)."""
        ensure_conditions(test_db_session)
        task_41 = make_benchmark_task(test_db_session, 41)
        run, _ = record_successful_run(test_db_session, task_41, condition_id="GROUP_C", run_number=1)

        res = process_run_for_historical_store(db=test_db_session, run_id=run.id)
        assert res.status == HistoricalUpdateStatus.REJECTED
        assert res.failed_gate == EligibilityGate.GATE_2_SPLIT

    def test_13_held_out_cross_task_leakage_rejection(self, test_db_session: Session):
        """13. Held-out tasks cannot receive outcomes from other held-out tasks."""
        ensure_conditions(test_db_session)
        task_41 = make_benchmark_task(test_db_session, 41)
        task_42 = make_benchmark_task(test_db_session, 42)

        # Snapshot containing Task 41 evidence presented to Task 42
        held_out_leaked = HistoricalTopologyAggregate(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            sample_count=1,
            distinct_tasks=1,
            distinct_task_ids=[str(task_41.id)],
            source_run_ids=[str(uuid.uuid4())],
            mean_task_success=1.0,
            mean_quality_score=0.90,
            mean_wall_clock_ms=1000.0,
            mean_token_cost=500.0,
            protocol_origin="HELD_OUT",
        )
        snap = EvidenceSnapshot(
            snapshot_id="S40_FROZEN_HELD_OUT",
            records=[held_out_leaked],
            protocol_split="HELD_OUT",
            watermark=40,
            is_frozen=True,
        )

        with pytest.raises(ContaminatedSnapshotError, match="contaminated with held-out task outcome|Held-out task .* found in snapshot"):
            validate_snapshot_mandatory_integrity(snapshot=snap, target_task=task_42, db=test_db_session)

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_14_group_a_isolation(self, mock_wf_cls, mock_clean_pipeline, test_client: TestClient, test_db_session: Session):
        """14. Group A runs execute fixed baseline, never update historical store, and fail Gate 1 if attempted."""
        mock_wf_cls.return_value = mock_clean_pipeline
        ensure_conditions(test_db_session)

        task = make_benchmark_task(test_db_session, 1)
        batch = create_experiment_batch(test_db_session, name="Batch-GA", audit_metadata={"condition_id": "GROUP_A"})
        test_db_session.commit()

        initial_hist_count = test_db_session.query(HistoricalPerformanceRecord).count()

        resp = test_client.post(
            "/api/tasks/execute",
            json={
                "task_key": task.task_key,
                "batch_id": str(batch.id),
                "condition_id": "GROUP_A",
                "persist_to_db": True,
            },
        )
        assert resp.status_code == 200
        assert resp.json()["historical_update"] is None

        # Verify Decision recorded fixed baseline
        run_record = test_db_session.query(ExperimentalRun).filter_by(batch_id=batch.id).first()
        assert run_record is not None
        decision = test_db_session.query(TeamSelectionDecision).filter_by(run_id=run_record.id).first()
        assert decision.condition_id == "GROUP_A"
        assert decision.selected_topology == ["Researcher", "Analyst", "Writer", "Reviewer"]

        # Historical store untouched
        final_hist_count = test_db_session.query(HistoricalPerformanceRecord).count()
        assert final_hist_count == initial_hist_count

        # Manual attempt to admit Group A run fails Gate 1
        res = process_run_for_historical_store(db=test_db_session, run_id=run_record.id)
        assert res.status == HistoricalUpdateStatus.REJECTED
        assert res.failed_gate == EligibilityGate.GATE_1_CONDITION

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_15_group_b_isolation(self, mock_wf_cls, mock_clean_pipeline, test_client: TestClient, test_db_session: Session):
        """15. Group B runs execute heuristic selector, never query/update historical store, and fail Gate 1 if attempted."""
        mock_wf_cls.return_value = mock_clean_pipeline
        ensure_conditions(test_db_session)

        task = make_benchmark_task(test_db_session, 1)
        batch = create_experiment_batch(test_db_session, name="Batch-GB", audit_metadata={"condition_id": "GROUP_B"})
        test_db_session.commit()

        initial_hist_count = test_db_session.query(HistoricalPerformanceRecord).count()

        resp = test_client.post(
            "/api/tasks/execute",
            json={
                "task_key": task.task_key,
                "batch_id": str(batch.id),
                "condition_id": "GROUP_B",
                "persist_to_db": True,
            },
        )
        assert resp.status_code == 200
        assert resp.json()["historical_update"] is None

        # Verify Decision recorded heuristic selection
        run_record = test_db_session.query(ExperimentalRun).filter_by(batch_id=batch.id).first()
        decision = test_db_session.query(TeamSelectionDecision).filter_by(run_id=run_record.id).first()
        assert decision.condition_id == "GROUP_B"
        assert decision.historical_case_ids == []

        # Historical store untouched
        assert test_db_session.query(HistoricalPerformanceRecord).count() == initial_hist_count

        # Manual attempt to admit Group B run fails Gate 1
        res = process_run_for_historical_store(db=test_db_session, run_id=run_record.id)
        assert res.status == HistoricalUpdateStatus.REJECTED
        assert res.failed_gate == EligibilityGate.GATE_1_CONDITION

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_16_group_c_fallback_provenance(self, mock_wf_cls, mock_clean_pipeline, test_client: TestClient, test_db_session: Session):
        """16. Group C fallback records provenance, delegates to Group B, and preserves condition_id='GROUP_C'."""
        mock_wf_cls.return_value = mock_clean_pipeline
        ensure_conditions(test_db_session)

        # Task 1 on empty store triggers COLD_START fallback
        task = make_benchmark_task(test_db_session, 1)
        batch = create_experiment_batch(test_db_session, name="Batch-GC", audit_metadata={"condition_id": "GROUP_C"})
        test_db_session.commit()

        resp = test_client.post(
            "/api/tasks/execute",
            json={
                "task_key": task.task_key,
                "batch_id": str(batch.id),
                "condition_id": "GROUP_C",
                "persist_to_db": True,
            },
        )
        assert resp.status_code == 200

        run_record = test_db_session.query(ExperimentalRun).filter_by(batch_id=batch.id).first()
        decision = test_db_session.query(TeamSelectionDecision).filter_by(run_id=run_record.id).first()
        explanation = test_db_session.query(DecisionExplanation).filter_by(decision_id=decision.id).first()

        assert decision.condition_id == "GROUP_C"
        assert (
            "FALLBACK-COLD_START" in decision.triggered_rule_ids
            or "FALLBACK-COLD_START_DELEGATION" in decision.triggered_rule_ids
        )
        assert "Delegated to Group B" in explanation.rule_rationale
        assert "Snapshot: S0_task_001_empty" in explanation.historical_evidence_summary

    def test_17_candidate_order_reproducibility(self, test_db_session: Session):
        """17. Deterministic candidate ordering and tie-breaking produce 100% reproducible selections."""
        ensure_conditions(test_db_session)
        task = make_benchmark_task(test_db_session, 5)

        analyzer = TaskAnalyzer()
        analysis = analyzer.analyze_task(task_prompt=task.prompt, task_key=task.task_key, db_task=task)

        snap = EvidenceSnapshot(
            snapshot_id="S4_repro_test",
            records=[],
            protocol_split="CALIBRATION",
            watermark=4,
            is_frozen=False,
        )

        selector = GroupCAdaptiveSelector(db_session=test_db_session)

        res_a = selector.select_team(task_analysis=analysis, snapshot=snap, seed=12345, run_number=1)
        res_b = selector.select_team(task_analysis=analysis, snapshot=snap, seed=12345, run_number=1)

        assert res_a.selected_topology == res_b.selected_topology
        assert res_a.candidate_topologies == res_b.candidate_topologies
        assert res_a.confidence_score == res_b.confidence_score
        assert res_a.justification_text == res_b.justification_text

    def test_18_snapshot_fingerprint_integrity(self, test_db_session: Session):
        """18. Snapshot immutability guard detects any field tampering and raises ContaminatedSnapshotError."""
        rec = HistoricalTopologyAggregate(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            sample_count=2,
            distinct_tasks=2,
            distinct_task_ids=[str(uuid.uuid4()), str(uuid.uuid4())],
            source_run_ids=[str(uuid.uuid4()), str(uuid.uuid4())],
            mean_task_success=1.0,
            mean_quality_score=0.85,
            mean_wall_clock_ms=1200.0,
            mean_token_cost=800.0,
            protocol_origin="CALIBRATION",
        )
        snap = EvidenceSnapshot(
            snapshot_id="S1_tamper_test",
            records=[rec],
            protocol_split="CALIBRATION",
            watermark=1,
            is_frozen=False,
        )
        assert snap.verify_immutability() is True

        # Tamper with stored quality score
        rec.mean_quality_score = 0.99
        with pytest.raises(ContaminatedSnapshotError, match="does not match|Snapshot mutation detected"):
            snap.verify_immutability()

    @patch("backend.routes.tasks.BaselineWorkflow")
    @patch("backend.routes.tasks.select_team_adaptively")
    def test_19_failure_and_recovery_behavior(
        self,
        mock_select,
        mock_wf_cls,
        mock_clean_pipeline,
        test_client: TestClient,
        test_db_session: Session,
    ):
        """19. Controlled execution fails closed on selector error (HTTP 500, rollback, 0 persisted rows)."""
        mock_wf_cls.return_value = mock_clean_pipeline
        mock_select.side_effect = ContaminatedSnapshotError("Simulated prequential contamination!")
        ensure_conditions(test_db_session)

        task = make_benchmark_task(test_db_session, 1)
        batch = create_experiment_batch(test_db_session, name="Batch-Fail-Closed", audit_metadata={"condition_id": "GROUP_C"})
        test_db_session.commit()

        initial_runs = test_db_session.query(ExperimentalRun).count()
        initial_decisions = test_db_session.query(TeamSelectionDecision).count()

        resp = test_client.post(
            "/api/tasks/execute",
            json={
                "task_key": task.task_key,
                "batch_id": str(batch.id),
                "condition_id": "GROUP_C",
                "persist_to_db": True,
            },
        )
        assert resp.status_code == 500
        assert "Controlled execution failed during selection or persistence" in resp.json()["detail"]

        # Verify rollback: zero residual rows added
        assert test_db_session.query(ExperimentalRun).count() == initial_runs
        assert test_db_session.query(TeamSelectionDecision).count() == initial_decisions

    def test_20_no_accidental_development_database_writes(self, test_db_session: Session):
        """20. Database safety isolation blocks direct connections to development engine under pytest."""
        # Active session must target isolated test database
        assert test_db_session.bind.engine.url.database == "aether_test_db"
        assert test_db_session.bind.engine.url.port == 5433

        # Direct connection to development engine must raise DatabaseSafetyError
        with pytest.raises(DatabaseSafetyError, match="CRITICAL SAFETY VIOLATION"):
            with dev_engine.connect() as conn:
                conn.execute("SELECT 1")
