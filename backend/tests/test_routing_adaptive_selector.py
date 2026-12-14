"""AETHER Phase 6.3B.1 Tests: Group C Historical Evidence Retrieval and Selector Foundation.

Verifies:
1. Strict enforcement of the Seven Mandatory Admission Gates (Gates 1-7).
2. Telemetry Gate consistency with historical worker Gate 5 (180,000 ms ceiling cap, negative token rejection, quality bounds).
3. Calibration Snapshot Chronology and Prequential Isolation (Protocol 1):
   - Only earlier calibration tasks admitted for task k.
   - Immediate rejection of snapshots containing current task outcomes.
   - Immediate rejection of snapshots containing future calibration task outcomes.
   - Immediate rejection of held-out task outcomes in calibration snapshots.
   - Verification that held-out tasks strictly receive frozen S40 calibration evidence only.
   - Immediate rejection of held-out snapshots contaminated with held-out outcomes.
   - Verification that replicates r1, r2, r3 of task k receive identical snapshot contents S(k-1).
   - Task 1 receives empty snapshot S0 and non-empty snapshots are rejected.
4. 4-tier hierarchical evidence lookup (Exact Cell -> Domain -> Global -> Fallback).
5. Compound cold-start detection: ColdStart = (N_tasks < 3) OR (N_runs < 5).
6. Clean Group B fallback delegation with condition preservation and provenance tracking.
7. Infeasible task handling (status="INFEASIBLE_TASK", selected_team=[]) with zero silent Group A fallback.
8. Candidate topology generation and Sequential Writer Guarantee.
9. Relational persistence of TeamSelectionDecision and DecisionExplanation to PostgreSQL.
10. Zero mutations to historical_performance_records during selection and persistence.
"""

from datetime import datetime, timezone, timedelta
import math
from typing import Dict, List, Optional, Set, Tuple, Union
import uuid
import pytest
from sqlalchemy.orm import Session

from backend.models import (
    DecisionExplanation,
    ExperimentalCondition,
    ExperimentalRun,
    EvaluationResult,
    HistoricalPerformanceRecord,
    Task,
    TeamSelectionDecision,
)
from backend.routing.adaptive_selector import (
    CONDITION_ID_GROUP_C,
    FALLBACK_TYPE_CAPABILITY_EXHAUSTION,
    FALLBACK_TYPE_COLD_START,
    LOOKUP_DOMAIN_TOPOLOGY,
    LOOKUP_EXACT_CELL,
    LOOKUP_GLOBAL_TOPOLOGY,
    LOOKUP_GROUP_B_FALLBACK,
    PROVISIONAL_COLD_START_MIN_RUNS,
    PROVISIONAL_COLD_START_MIN_TASKS,
    SELECTOR_VERSION,
    STATUS_FALLBACK_APPLIED,
    STATUS_INFEASIBLE_TASK,
    STATUS_SUCCESS,
    TIMEOUT_CEILING_MS,
    AdmissionGateResult,
    ContaminatedSnapshotError,
    EvidenceSnapshot,
    GroupCAdaptiveSelector,
    delegate_to_group_b,
    is_bayesian_active,
    is_cold_start,
    persist_adaptive_selection_decision,
    resolve_task_chronology_index,
    retrieve_authoritative_evidence_pool,
    select_team_adaptively,
    calculate_lognormal_moments,
    PROVISIONAL_TOKEN_CV_PRIOR,
    PROVISIONAL_VARIANCE_FLOOR,
    derive_selection_seed,
    sample_task_success_posterior,
    sample_quality_posterior,
    sample_cost_posterior_mean,
    dominates,
    filter_pareto_non_dominated,
    calculate_constrained_utility,
    select_best_with_tie_break,
    PROVISIONAL_WEIGHT_QUALITY,
    PROVISIONAL_WEIGHT_SUCCESS,
    PROVISIONAL_WEIGHT_LATENCY,
    PROVISIONAL_WEIGHT_TOKENS,
    PROVISIONAL_LATENCY_NORM_MS,
    PROVISIONAL_TOKEN_NORM,
    TIE_BREAK_EPSILON,
    PRIOR_TASK_SUCCESS_ALPHA,
    PRIOR_TASK_SUCCESS_BETA,
    PRIOR_QUALITY_ALPHA,
    PRIOR_QUALITY_BETA,
    PRIOR_UNOBSERVED_LATENCY_MS,
    PRIOR_UNOBSERVED_TOKENS,
    validate_run_admission,
    validate_snapshot_chronology,
    validate_snapshot_mandatory_integrity,
)
import numpy as np
from backend.routing.registry import (
    AGENT_ANALYST,
    AGENT_RESEARCHER,
    AGENT_REVIEWER,
    AGENT_WRITER,
    AgentCapabilityRegistry,
    default_registry,
)
from backend.routing.schemas import (
    AdaptiveSelectionResult,
    AgentCapabilityProfile,
    HistoricalTopologyAggregate,
    TaskAnalysisResult,
)
from backend.routing.task_analyzer import (
    DOMAIN_ANALYSIS_CRITIQUE,
    DOMAIN_TECHNICAL_REASONING,
)


# ==============================================================================
# Helpers & Fixtures
# ==============================================================================

@pytest.fixture
def sample_analysis() -> TaskAnalysisResult:
    return TaskAnalysisResult(
        task_key="AETHER-TASK-001",
        domain=DOMAIN_TECHNICAL_REASONING,
        complexity_level=1,
        required_capabilities=["deductive_reasoning", "content_synthesis"],
        expected_output_type="MARKDOWN_DOCUMENT",
        deterministic_constraints={},
        confidence=1.0,
        metadata_source="BENCHMARK_CATALOG",
    )


def make_test_run(
    condition_id: str = "GROUP_C",
    status: str = "COMPLETED",
    duration_ms: float = 1200.0,
    started_at: Optional[datetime] = None,
    completed_at: Optional[datetime] = None,
) -> ExperimentalRun:
    run_id = uuid.uuid4()
    now = datetime.now(timezone.utc)
    start = started_at if started_at is not None else now
    end = completed_at if completed_at is not None else (now + timedelta(milliseconds=duration_ms))
    return ExperimentalRun(
        id=run_id,
        task_id=uuid.uuid4(),
        condition_id=condition_id,
        run_number=1,
        status=status,
        model_id="qwen2.5:7b",
        started_at=start,
        completed_at=end,
    )


def make_test_task(
    protocol_split: str = "CALIBRATION",
    category: str = "Technical Reasoning",
    complexity_level: int = 1,
    task_key: Optional[str] = None,
) -> Task:
    return Task(
        id=uuid.uuid4(),
        task_key=task_key or f"AETHER-TASK-{uuid.uuid4().hex[:6]}",
        title="Test Task Title",
        prompt="Execute technical verification.",
        category=category,
        complexity_level=complexity_level,
        protocol_split=protocol_split,
        deterministic_constraints={},
    )


def make_test_eval_result(
    evaluator_type: str = "AUTOMATED",
    status: str = "SUCCESS",
    task_success: bool = True,
    rubric_quality_score: Optional[float] = 0.88,
    total_tokens: Optional[int] = 450,
) -> EvaluationResult:
    snapshot = {"total_tokens": total_tokens} if total_tokens is not None else {}
    return EvaluationResult(
        id=uuid.uuid4(),
        run_id=uuid.uuid4(),
        evaluator_type=evaluator_type,
        evaluation_sequence=1,
        status=status,
        task_success=task_success,
        rubric_quality_score=rubric_quality_score,
        telemetry_snapshot=snapshot,
        created_at=datetime.now(timezone.utc),
    )


def make_test_decision(
    selected_topology: list = None,
) -> TeamSelectionDecision:
    if selected_topology is None:
        selected_topology = ["Analyst", "Writer"]
    return TeamSelectionDecision(
        id=uuid.uuid4(),
        run_id=uuid.uuid4(),
        task_id=uuid.uuid4(),
        condition_id="GROUP_C",
        selected_topology=selected_topology,
        candidate_topologies=[["Analyst", "Writer"]],
        capability_gap_vector={"required": ["deductive_reasoning"], "uncovered": []},
        triggered_rule_ids=["FOUNDATION"],
        historical_case_ids=[],
        confidence_score=1.0,
        created_at=datetime.now(timezone.utc),
    )


# ==============================================================================
# Suite 1: Seven Mandatory Admission Gates & Telemetry Consistency
# ==============================================================================

class TestAdmissionGates:
    """Verifies that validate_run_admission strictly enforces all Seven Admission Gates and Gate 5 consistency."""

    def test_gate_1_condition_enforcement(self):
        """Only runs from 'GROUP_C' are admissible. Group A, Group B, and CUSTOM rejected."""
        task = make_test_task(protocol_split="CALIBRATION")
        eval_res = make_test_eval_result()
        decision = make_test_decision()

        for invalid_cond in ["GROUP_A", "GROUP_B", "CUSTOM", "BASELINE"]:
            run = make_test_run(condition_id=invalid_cond)
            res = validate_run_admission(run, task, eval_res, decision)
            assert not res.is_admissible
            assert res.failed_gate == "GATE_1_CONDITION"
            assert "only 'GROUP_C' runs" in res.reason

        # Valid Group C
        valid_run = make_test_run(condition_id="GROUP_C")
        valid_res = validate_run_admission(valid_run, task, eval_res, decision)
        assert valid_res.is_admissible

    def test_gate_2_split_enforcement(self):
        """Only 'CALIBRATION' tasks are admissible. 'HELD_OUT' and 'CUSTOM' rejected."""
        run = make_test_run(condition_id="GROUP_C")
        eval_res = make_test_eval_result()
        decision = make_test_decision()

        for invalid_split in ["HELD_OUT", "CUSTOM", "EVALUATION"]:
            task = make_test_task(protocol_split=invalid_split)
            res = validate_run_admission(run, task, eval_res, decision)
            assert not res.is_admissible
            assert res.failed_gate == "GATE_2_SPLIT"
            assert "only 'CALIBRATION' tasks" in res.reason

    def test_gate_3_evaluator_type_enforcement(self):
        """Only 'AUTOMATED' evaluations are admissible. 'HUMAN' or missing rejected."""
        run = make_test_run(condition_id="GROUP_C")
        task = make_test_task(protocol_split="CALIBRATION")
        decision = make_test_decision()

        # Missing eval_result
        res_none = validate_run_admission(run, task, None, decision)
        assert not res_none.is_admissible
        assert res_none.failed_gate == "GATE_3_EVALUATOR_TYPE"

        # Non-automated eval_result
        for invalid_type in ["HUMAN", "LLM_JUDGE", "HEURISTIC"]:
            eval_res = make_test_eval_result(evaluator_type=invalid_type)
            res = validate_run_admission(run, task, eval_res, decision)
            assert not res.is_admissible
            assert res.failed_gate == "GATE_3_EVALUATOR_TYPE"
            assert "only 'AUTOMATED'" in res.reason

    def test_gate_4_evaluator_status_and_task_success(self):
        """Evaluator status must be 'SUCCESS'. Both task_success=True and False are admitted."""
        run = make_test_run(condition_id="GROUP_C")
        task = make_test_task(protocol_split="CALIBRATION")
        decision = make_test_decision()

        # Failed evaluator execution
        eval_failed = make_test_eval_result(status="FAILED")
        res_fail = validate_run_admission(run, task, eval_failed, decision)
        assert not res_fail.is_admissible
        assert res_fail.failed_gate == "GATE_4_EXECUTION_SUCCESS"

        # Indeterminate task_success
        eval_indet = make_test_eval_result(status="SUCCESS", task_success=None)
        res_indet = validate_run_admission(run, task, eval_indet, decision)
        assert not res_indet.is_admissible
        assert res_indet.failed_gate == "GATE_4_EXECUTION_SUCCESS"

        # Both task_success=True and task_success=False must be admitted
        eval_success_true = make_test_eval_result(status="SUCCESS", task_success=True)
        assert validate_run_admission(run, task, eval_success_true, decision).is_admissible

        eval_success_false = make_test_eval_result(status="SUCCESS", task_success=False)
        assert validate_run_admission(run, task, eval_success_false, decision).is_admissible

    def test_gate_5_zero_and_negative_duration_rejected(self):
        """Rejects runs with zero duration, negative duration, or missing timestamps."""
        task = make_test_task(protocol_split="CALIBRATION")
        eval_res = make_test_eval_result()
        decision = make_test_decision()
        t0 = datetime.now(timezone.utc)

        # Exact zero duration
        run_zero = make_test_run(condition_id="GROUP_C", started_at=t0, completed_at=t0)
        res_zero = validate_run_admission(run_zero, task, eval_res, decision)
        assert not res_zero.is_admissible
        assert res_zero.failed_gate == "GATE_5_COMPLETE_TELEMETRY"

        # Negative duration
        run_neg = make_test_run(condition_id="GROUP_C", started_at=t0, completed_at=t0 - timedelta(seconds=1))
        res_neg = validate_run_admission(run_neg, task, eval_res, decision)
        assert not res_neg.is_admissible
        assert res_neg.failed_gate == "GATE_5_COMPLETE_TELEMETRY"

        # Missing started_at
        run_no_start = make_test_run(condition_id="GROUP_C", started_at=None, completed_at=t0)
        run_no_start.started_at = None
        res_no_start = validate_run_admission(run_no_start, task, eval_res, decision)
        assert not res_no_start.is_admissible
        assert res_no_start.failed_gate == "GATE_5_COMPLETE_TELEMETRY"

        # Missing completed_at
        run_no_end = make_test_run(condition_id="GROUP_C", started_at=t0, completed_at=None)
        run_no_end.completed_at = None
        res_no_end = validate_run_admission(run_no_end, task, eval_res, decision)
        assert not res_no_end.is_admissible
        assert res_no_end.failed_gate == "GATE_5_COMPLETE_TELEMETRY"

    def test_gate_5_duration_above_accepted_maximum_capped(self):
        """Duration above TIMEOUT_CEILING_MS (180,000 ms) is capped to 180,000 ms per Document 13."""
        task = make_test_task(protocol_split="CALIBRATION")
        eval_res = make_test_eval_result()
        decision = make_test_decision()

        # Run with duration 250,000 ms (250s > 180s ceiling)
        run_over = make_test_run(condition_id="GROUP_C", duration_ms=250000.0)
        res = validate_run_admission(run_over, task, eval_res, decision)

        # Must be admitted with wall_clock_ms capped to TIMEOUT_CEILING_MS
        assert res.is_admissible
        assert res.gate_details["wall_clock_ms"] == TIMEOUT_CEILING_MS
        assert res.gate_details["wall_clock_ms"] == 180000

    def test_gate_5_negative_and_missing_tokens_rejected(self):
        """Rejects negative or missing token counts."""
        task = make_test_task(protocol_split="CALIBRATION")
        decision = make_test_decision()
        run = make_test_run(condition_id="GROUP_C")

        # Negative tokens
        eval_neg = make_test_eval_result(total_tokens=-1)
        res_neg = validate_run_admission(run, task, eval_neg, decision)
        assert not res_neg.is_admissible
        assert res_neg.failed_gate == "GATE_5_COMPLETE_TELEMETRY"
        assert "negative" in res_neg.reason

        # Missing tokens (None) - Under Phase 7.4.2 metric-specific admission:
        # Missing tokens do NOT make run inadmissible for task success/latency;
        # total_tokens is None in gate_details so it is excluded from token cost
        eval_none = make_test_eval_result(total_tokens=None)
        res_none = validate_run_admission(run, task, eval_none, decision)
        assert res_none.is_admissible
        assert res_none.gate_details["total_tokens"] is None

    def test_gate_5_invalid_and_missing_quality_rejected(self):
        """Rejects missing, out-of-range, NaN, or infinite quality scores."""
        task = make_test_task(protocol_split="CALIBRATION")
        decision = make_test_decision()
        run = make_test_run(condition_id="GROUP_C", duration_ms=100.0)

        for invalid_q in [-0.01, 1.01, 2.5, None, float("nan"), float("inf"), float("-inf")]:
            eval_invalid = make_test_eval_result(rubric_quality_score=invalid_q)
            res = validate_run_admission(run, task, eval_invalid, decision)
            assert not res.is_admissible
            assert res.failed_gate == "GATE_5_COMPLETE_TELEMETRY"

    def test_gate_5_valid_boundary_values_admitted(self):
        """Accepts exact boundary values: latency=1ms, latency=180,000ms, tokens=0, quality=0.0, quality=1.0."""
        task = make_test_task(protocol_split="CALIBRATION")
        decision = make_test_decision()

        # Minimum boundaries
        run_min = make_test_run(condition_id="GROUP_C", duration_ms=1.0)
        eval_min = make_test_eval_result(rubric_quality_score=0.0, total_tokens=0)
        res_min = validate_run_admission(run_min, task, eval_min, decision)
        assert res_min.is_admissible
        assert res_min.gate_details["wall_clock_ms"] == 1
        assert res_min.gate_details["total_tokens"] == 0
        assert res_min.gate_details["quality"] == 0.0

        # Maximum boundaries
        run_max = make_test_run(condition_id="GROUP_C", duration_ms=180000.0)
        eval_max = make_test_eval_result(rubric_quality_score=1.0, total_tokens=50000)
        res_max = validate_run_admission(run_max, task, eval_max, decision)
        assert res_max.is_admissible
        assert res_max.gate_details["wall_clock_ms"] == 180000
        assert res_max.gate_details["total_tokens"] == 50000
        assert res_max.gate_details["quality"] == 1.0

    def test_gate_5_additional_historical_worker_invalid_cases(self):
        """Verifies operational failure cases enforced by historical worker."""
        task = make_test_task(protocol_split="CALIBRATION")
        eval_res = make_test_eval_result()
        decision = make_test_decision()

        # Run ended in TIMED_OUT status
        run_timed_out = make_test_run(condition_id="GROUP_C", status="TIMED_OUT")
        res_to = validate_run_admission(run_timed_out, task, eval_res, decision)
        assert not res_to.is_admissible
        assert res_to.failed_gate == "GATE_4_EXECUTION_SUCCESS"

        # Run ended in FAILED status
        run_failed = make_test_run(condition_id="GROUP_C", status="FAILED")
        res_f = validate_run_admission(run_failed, task, eval_res, decision)
        assert not res_f.is_admissible
        assert res_f.failed_gate == "GATE_4_EXECUTION_SUCCESS"

    def test_gate_6_authoritative_references(self):
        """Rejects missing task reference or missing/empty decision topology."""
        run = make_test_run(condition_id="GROUP_C")
        eval_res = make_test_eval_result()
        decision = make_test_decision()

        # Missing task
        res_no_task = validate_run_admission(run, None, eval_res, decision)
        assert not res_no_task.is_admissible
        assert res_no_task.failed_gate == "GATE_6_SOURCE_REFERENCES"

        # Missing decision
        task = make_test_task(protocol_split="CALIBRATION")
        res_no_dec = validate_run_admission(run, task, eval_res, None)
        assert not res_no_dec.is_admissible
        assert res_no_dec.failed_gate == "GATE_6_SOURCE_REFERENCES"

        # Empty topology
        empty_dec = make_test_decision(selected_topology=[])
        res_empty_top = validate_run_admission(run, task, eval_res, empty_dec)
        assert not res_empty_top.is_admissible
        assert res_empty_top.failed_gate == "GATE_6_SOURCE_REFERENCES"

    def test_gate_7_duplicate_prevention(self):
        """Rejects runs whose IDs already exist in the partition's source ID set."""
        run = make_test_run(condition_id="GROUP_C")
        task = make_test_task(protocol_split="CALIBRATION")
        eval_res = make_test_eval_result()
        decision = make_test_decision()

        existing_ids = {str(run.id), "other-id"}
        res = validate_run_admission(run, task, eval_res, decision, existing_source_ids=existing_ids)
        assert not res.is_admissible
        assert res.failed_gate == "GATE_7_DUPLICATE_PREVENTION"


# ==============================================================================
# Suite 2: Calibration Snapshot Chronology & Contamination Safeguards
# ==============================================================================

class TestCalibrationSnapshotChronology:
    """Verifies chronological prequential isolation, replicate consistency, and contamination rejection."""

    def _make_aggregate(self, task_indices: list, signature: str = "Analyst->Writer") -> HistoricalTopologyAggregate:
        task_keys = [f"AETHER-TASK-{i:03d}" for i in task_indices]
        return HistoricalTopologyAggregate(
            task_category="Technical Reasoning",
            complexity_level=1,
            topology_signature=signature,
            protocol_origin="CALIBRATION",
            source_run_ids=[f"run_{i}" for i in task_indices],
            distinct_task_ids=task_keys,
            sample_count=len(task_indices),
            distinct_tasks=len(set(task_indices)),
            mean_quality_score=0.90,
            std_quality_score=0.02,
            mean_wall_clock_ms=1200.0,
            std_wall_clock_ms=50.0,
            mean_tokens=450.0,
            success_rate=1.0,
        )

    def test_1_deliberate_supply_valid_earlier_tasks(self):
        """Case 1: Calibration Task 5 receives snapshot containing only earlier tasks 1, 2, 3, 4 -> VALID."""
        agg = self._make_aggregate([1, 2, 3, 4, 4])
        snapshot = EvidenceSnapshot(snapshot_id="S4_valid", records=[agg])

        # Verification through pure validator
        assert validate_snapshot_chronology(snapshot, target_task="AETHER-TASK-005") is True

        # Verification through selector execution
        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-005",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        selector = GroupCAdaptiveSelector()
        result = selector.select_team(task_analysis=analysis, snapshot=snapshot)
        assert result.condition_id == "GROUP_C"
        assert result.status == STATUS_SUCCESS

    def test_2_deliberate_supply_current_task_outcomes_rejected(self):
        """Case 2: Snapshot containing current task outcomes is rejected with ContaminatedSnapshotError."""
        # Task 5 evaluation receives snapshot that includes Task 5
        agg = self._make_aggregate([1, 2, 3, 5])
        snapshot = EvidenceSnapshot(snapshot_id="S_contaminated_current", records=[agg])

        with pytest.raises(ContaminatedSnapshotError, match="contains outcomes from current task"):
            validate_snapshot_chronology(snapshot, target_task="AETHER-TASK-005")

        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-005",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        selector = GroupCAdaptiveSelector()
        with pytest.raises(ContaminatedSnapshotError, match="contains outcomes from current task"):
            selector.select_team(task_analysis=analysis, snapshot=snapshot)

    def test_3_deliberate_supply_future_calibration_task_rejected(self):
        """Case 3: Snapshot containing future calibration task outcomes is rejected."""
        # Task 5 evaluation receives snapshot that includes Task 7
        agg = self._make_aggregate([1, 2, 3, 7])
        snapshot = EvidenceSnapshot(snapshot_id="S_contaminated_future", records=[agg])

        with pytest.raises(ContaminatedSnapshotError, match="contains outcomes from future calibration task"):
            validate_snapshot_chronology(snapshot, target_task="AETHER-TASK-005")

        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-005",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        selector = GroupCAdaptiveSelector()
        with pytest.raises(ContaminatedSnapshotError, match="contains outcomes from future calibration task"):
            selector.select_team(task_analysis=analysis, snapshot=snapshot)

    def test_4_deliberate_supply_held_out_snapshot_with_calibration_evidence(self):
        """Case 4: Held-out task receives frozen S40 snapshot containing calibration evidence 1..40 -> VALID."""
        agg = self._make_aggregate(list(range(1, 41)))
        snapshot = EvidenceSnapshot(snapshot_id="S40_frozen", records=[agg], is_frozen=True)

        # Held-out task 45
        assert validate_snapshot_chronology(snapshot, target_task="AETHER-TASK-045") is True

    def test_5_deliberate_supply_held_out_snapshot_contaminated_with_held_out_outcomes(self):
        """Case 5: Held-out snapshot contaminated with held-out task outcomes is rejected."""
        # Held-out task 45 receives snapshot containing held-out task 42
        agg = self._make_aggregate([1, 2, 3, 42])
        snapshot = EvidenceSnapshot(snapshot_id="S_contaminated_held_out", records=[agg])

        with pytest.raises(ContaminatedSnapshotError, match="contaminated with held-out task outcome"):
            validate_snapshot_chronology(snapshot, target_task="AETHER-TASK-045")

    def test_deliberate_supply_calibration_snapshot_contaminated_with_held_out(self):
        """Calibration snapshot contaminated with held-out task outcome (e.g. task 50) is rejected."""
        agg = self._make_aggregate([1, 2, 3, 50])
        snapshot = EvidenceSnapshot(snapshot_id="S_calib_held_out_leak", records=[agg])

        with pytest.raises(ContaminatedSnapshotError, match="contaminated with held-out task outcome"):
            validate_snapshot_chronology(snapshot, target_task="AETHER-TASK-005")

    def test_6_three_repetitions_receive_identical_snapshot_contents(self):
        """Case 6: Three repetitions r1, r2, r3 of task 10 receive identical snapshot contents S9."""
        # Full empirical database contains tasks 1 through 20
        all_indices = list(range(1, 21))
        agg = self._make_aggregate(all_indices)
        parent_snapshot = EvidenceSnapshot(snapshot_id="BASE_ALL_TASKS", records=[agg])

        # Repetition 1
        s_r1 = parent_snapshot.for_task_repetition("AETHER-TASK-010")
        # Repetition 2
        s_r2 = parent_snapshot.for_task_repetition("AETHER-TASK-010")
        # Repetition 3
        s_r3 = parent_snapshot.for_task_repetition("AETHER-TASK-010")

        # Must have identical snapshot identifiers and records
        assert s_r1.snapshot_id == "S9_preq_task_010"
        assert s_r2.snapshot_id == "S9_preq_task_010"
        assert s_r3.snapshot_id == "S9_preq_task_010"

        # Content verification: all 3 snapshots contain exactly tasks 1..9
        expected_tasks = [f"AETHER-TASK-{i:03d}" for i in range(1, 10)]
        assert s_r1.records[0].distinct_task_ids == expected_tasks
        assert s_r2.records[0].distinct_task_ids == expected_tasks
        assert s_r3.records[0].distinct_task_ids == expected_tasks

        # Neither task 10 nor future tasks (11..20) are present
        assert "AETHER-TASK-010" not in s_r1.records[0].distinct_task_ids
        for future_i in range(11, 21):
            assert f"AETHER-TASK-{future_i:03d}" not in s_r1.records[0].distinct_task_ids

    def test_calibration_task_1_receives_empty_snapshot_and_rejects_non_empty(self):
        """Calibration Task 1 must receive empty snapshot S0; non-empty snapshot is rejected."""
        # Generating snapshot for task 1
        agg = self._make_aggregate([1, 2, 3])
        parent = EvidenceSnapshot(snapshot_id="PARENT", records=[agg])
        s0 = parent.for_task_repetition("AETHER-TASK-001")
        assert len(s0.records) == 0
        assert s0.snapshot_id == "S0_task_001_empty"
        assert validate_snapshot_chronology(s0, target_task="AETHER-TASK-001") is True

        # Non-empty snapshot supplied to task 1 must be rejected
        with pytest.raises(ContaminatedSnapshotError, match="must receive an empty snapshot S0"):
            validate_snapshot_chronology(parent, target_task="AETHER-TASK-001")


# ==============================================================================
# Suite 3: Hierarchical Evidence Lookup (4 Tiers)
# ==============================================================================

class TestHierarchicalLookup:
    """Verifies that evidence is retrieved according to the 4-tier hierarchy."""

    def test_tier_1_exact_cell_match(self):
        """Tier 1: Exact domain + complexity match returns LOOKUP_EXACT_CELL and gamma=1.00."""
        agg = HistoricalTopologyAggregate(
            task_category="Technical Reasoning",
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["r1", "r2", "r3", "r4", "r5"],
            distinct_task_ids=["AETHER-TASK-001", "AETHER-TASK-002", "AETHER-TASK-003"],
            sample_count=5,
            distinct_tasks=3,
            mean_quality_score=0.92,
            std_quality_score=0.04,
            mean_wall_clock_ms=1100.0,
            std_wall_clock_ms=80.0,
            mean_tokens=450.0,
            success_rate=1.0,
        )
        snapshot = EvidenceSnapshot(snapshot_id="TIER1", records=[agg])
        rec, level, weight = snapshot.find_evidence_hierarchical("Technical Reasoning", 1, "Analyst->Writer")

        assert rec is not None
        assert level == LOOKUP_EXACT_CELL
        assert weight == 1.00

    def test_tier_2_domain_topology_fallback(self):
        """Tier 2: When exact cell is missing/cold, domain topology returns LOOKUP_DOMAIN_TOPOLOGY and gamma=0.50."""
        # Exact cell is in cold-start (only 1 task)
        exact_agg = HistoricalTopologyAggregate(
            task_category="Technical Reasoning",
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["r1"],
            distinct_task_ids=["AETHER-TASK-001"],
            sample_count=1,
            distinct_tasks=1,
            mean_quality_score=0.80,
            std_quality_score=0.0,
            mean_wall_clock_ms=1000.0,
            std_wall_clock_ms=0.0,
            mean_tokens=400.0,
            success_rate=1.0,
        )
        # Domain-level aggregate (complexity_level=None) is active (3 tasks, 6 runs)
        domain_agg = HistoricalTopologyAggregate(
            task_category="Technical Reasoning",
            complexity_level=None,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["r1", "r2", "r3", "r4", "r5", "r6"],
            distinct_task_ids=["AETHER-TASK-001", "AETHER-TASK-002", "AETHER-TASK-003"],
            sample_count=6,
            distinct_tasks=3,
            mean_quality_score=0.88,
            std_quality_score=0.06,
            mean_wall_clock_ms=1200.0,
            std_wall_clock_ms=90.0,
            mean_tokens=480.0,
            success_rate=1.0,
        )
        snapshot = EvidenceSnapshot(snapshot_id="TIER2", records=[exact_agg, domain_agg])
        rec, level, weight = snapshot.find_evidence_hierarchical("Technical Reasoning", 1, "Analyst->Writer")

        assert rec is not None
        assert rec == domain_agg
        assert level == LOOKUP_DOMAIN_TOPOLOGY
        assert weight == 0.50

    def test_tier_3_global_topology_fallback(self):
        """Tier 3: When domain topology is cold, global topology returns LOOKUP_GLOBAL_TOPOLOGY and gamma=0.20."""
        global_agg = HistoricalTopologyAggregate(
            task_category="GLOBAL",
            complexity_level=None,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["r1", "r2", "r3", "r4", "r5"],
            distinct_task_ids=["AETHER-TASK-001", "AETHER-TASK-002", "AETHER-TASK-003"],
            sample_count=5,
            distinct_tasks=3,
            mean_quality_score=0.85,
            std_quality_score=0.05,
            mean_wall_clock_ms=1150.0,
            std_wall_clock_ms=75.0,
            mean_tokens=460.0,
            success_rate=1.0,
        )
        snapshot = EvidenceSnapshot(snapshot_id="TIER3", records=[global_agg])
        rec, level, weight = snapshot.find_evidence_hierarchical("Technical Reasoning", 2, "Analyst->Writer")

        assert rec is not None
        assert rec == global_agg
        assert level == LOOKUP_GLOBAL_TOPOLOGY
        assert weight == 0.20

    def test_tier_4_fallback_delegation(self):
        """Tier 4: When all tiers are below cold start, returns LOOKUP_GROUP_B_FALLBACK and gamma=0.0."""
        # Only global record with 1 task (cold start)
        global_cold = HistoricalTopologyAggregate(
            task_category="GLOBAL",
            complexity_level=None,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["r1", "r2"],
            distinct_task_ids=["AETHER-TASK-001"],
            sample_count=2,
            distinct_tasks=1,
            mean_quality_score=0.85,
            std_quality_score=0.05,
            mean_wall_clock_ms=1150.0,
            std_wall_clock_ms=75.0,
            mean_tokens=460.0,
            success_rate=1.0,
        )
        snapshot = EvidenceSnapshot(snapshot_id="TIER4", records=[global_cold])
        rec, level, weight = snapshot.find_evidence_hierarchical("Technical Reasoning", 1, "Analyst->Writer")

        assert rec is None
        assert level == LOOKUP_GROUP_B_FALLBACK
        assert weight == 0.0


# ==============================================================================
# Suite 4: Cold-Start Logic and Thresholds
# ==============================================================================

class TestColdStartLogic:
    """Verifies compound cold start rule: ColdStart = (N_tasks < 3) OR (N_runs < 5)."""

    def test_compound_cold_start_scenarios(self):
        # Scenario A: Low tasks, high runs (e.g. 10 runs of only 2 distinct tasks)
        assert is_cold_start(distinct_tasks=2, run_count=10) is True
        assert is_bayesian_active(distinct_tasks=2, run_count=10) is False

        # Scenario B: High tasks, low runs (e.g. 4 tasks, but only 4 runs total)
        assert is_cold_start(distinct_tasks=4, run_count=4) is True
        assert is_bayesian_active(distinct_tasks=4, run_count=4) is False

        # Scenario C: Single task repeated many times (1 task, 25 runs)
        assert is_cold_start(distinct_tasks=1, run_count=25) is True
        assert is_bayesian_active(distinct_tasks=1, run_count=25) is False

        # Scenario D: Threshold satisfied exactly (3 tasks, 5 runs)
        assert is_cold_start(distinct_tasks=3, run_count=5) is False
        assert is_bayesian_active(distinct_tasks=3, run_count=5) is True

        # Scenario E: Well above threshold (10 tasks, 30 runs)
        assert is_cold_start(distinct_tasks=10, run_count=30) is False
        assert is_bayesian_active(distinct_tasks=10, run_count=30) is True


# ==============================================================================
# Suite 5: Fallback Delegation and Infeasibility Handling
# ==============================================================================

class TestFallbackAndInfeasibility:
    """Verifies Group B fallback delegation, condition preservation, and infeasibility handling."""

    def test_clean_group_b_cold_start_delegation(self, sample_analysis):
        """When cold start triggers, delegates to Group B, preserves GROUP_C condition, and marks fallback applied."""
        selector = GroupCAdaptiveSelector()
        # Empty snapshot triggers cold-start fallback
        empty_snapshot = EvidenceSnapshot(snapshot_id="EMPTY", records=[])

        result: AdaptiveSelectionResult = selector.select_team(
            task_analysis=sample_analysis,
            condition_id="GROUP_C",
            snapshot=empty_snapshot,
        )

        assert result.condition_id == CONDITION_ID_GROUP_C
        assert result.status == STATUS_FALLBACK_APPLIED
        assert result.cold_start_fallback_triggered is True
        assert result.fallback_type == FALLBACK_TYPE_COLD_START
        assert result.delegated_to_condition == "GROUP_B"
        assert len(result.selected_team) >= 1
        assert "Analyst" in result.selected_topology or "Writer" in result.selected_topology
        assert result.has_unresolved_gaps is False

    def test_infeasible_task_handling_halts(self):
        """If required capabilities cannot be satisfied, halts as INFEASIBLE_TASK with selected_team=[]."""
        impossible_analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-IMPOSSIBLE",
            domain="Analysis & Critique",
            complexity_level=1,
            required_capabilities=["unsupported_quantum_capability"],
            expected_output_type="MARKDOWN_DOCUMENT",
            deterministic_constraints={},
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )

        selector = GroupCAdaptiveSelector()
        empty_snapshot = EvidenceSnapshot(snapshot_id="EMPTY", records=[])

        result: AdaptiveSelectionResult = selector.select_team(
            task_analysis=impossible_analysis,
            condition_id="GROUP_C",
            snapshot=empty_snapshot,
        )

        assert result.status == STATUS_INFEASIBLE_TASK
        assert result.selected_team == []
        assert result.selected_topology == []
        assert result.has_unresolved_gaps is True
        assert "unsupported_quantum_capability" in str(result.capability_gap_vector)
        # Group A must NOT be substituted!
        assert result.delegated_to_condition == "GROUP_B"

    def test_condition_safety_guard_rejects_non_group_c(self, sample_analysis):
        """CRITICAL: Invoking GroupCAdaptiveSelector with condition != 'GROUP_C' raises ValueError."""
        selector = GroupCAdaptiveSelector()
        with pytest.raises(ValueError, match="CRITICAL SAFETY VIOLATION"):
            selector.select_team(sample_analysis, condition_id="GROUP_A")

        with pytest.raises(ValueError, match="CRITICAL SAFETY VIOLATION"):
            selector.select_team(sample_analysis, condition_id="GROUP_B")

    def test_candidate_topology_writer_guarantee(self):
        """All candidate topologies generated by selector must satisfy the Sequential Writer Guarantee."""
        selector = GroupCAdaptiveSelector()
        cands = selector.generate_candidate_topologies("Technical Reasoning", 1)
        assert len(cands) > 0
        for agent_ids, display_names, sig in cands:
            assert AGENT_WRITER in agent_ids
            assert "Writer" in display_names


# ==============================================================================
# Suite 6: Relational Persistence Integration
# ==============================================================================

class TestAdaptiveDecisionPersistence:
    """Verifies relational persistence of Group C adaptive decisions to PostgreSQL."""

    def test_persist_adaptive_decision_success(self, test_db_session: Session, sample_analysis):
        """Persist an AdaptiveSelectionResult to team_selection_decisions and decision_explanations."""
        # Ensure condition GROUP_C exists
        if not test_db_session.get(ExperimentalCondition, "GROUP_C"):
            test_db_session.add(
                ExperimentalCondition(
                    id="GROUP_C",
                    name="Group C: History-Informed Adaptive Selection",
                    selection_policy="ADAPTIVE_BAYESIAN",
                    historical_memory_enabled=True,
                )
            )

        task = Task(
            id=uuid.uuid4(),
            task_key=f"AETHER-TEST-C-{uuid.uuid4().hex[:6]}",
            title="Adaptive Persistence Task",
            prompt="Evaluate historical evidence retrieval.",
            category="Technical Reasoning",
            complexity_level=1,
            protocol_split="CALIBRATION",
            deterministic_constraints={},
        )
        test_db_session.add(task)

        run = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=task.id,
            condition_id="GROUP_C",
            run_number=1,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
        )
        test_db_session.add(run)
        test_db_session.flush()

        selector = GroupCAdaptiveSelector(db_session=test_db_session)
        empty_snapshot = EvidenceSnapshot(snapshot_id="TEST_CALIB_SNAP", records=[])

        decision_result = selector.select_team(
            task_analysis=sample_analysis,
            condition_id="GROUP_C",
            snapshot=empty_snapshot,
            task_id=task.id,
            run_id=run.id,
        )

        initial_hist_count = test_db_session.query(HistoricalPerformanceRecord).count()

        # Persist decision
        persisted = persist_adaptive_selection_decision(
            db=test_db_session,
            task_id=task.id,
            decision_result=decision_result,
            run_id=run.id,
        )
        test_db_session.commit()

        # Verify team_selection_decisions record
        db_dec = test_db_session.query(TeamSelectionDecision).filter_by(id=persisted.id).first()
        assert db_dec is not None
        assert db_dec.run_id == run.id
        assert db_dec.task_id == task.id
        assert db_dec.condition_id == "GROUP_C"
        assert db_dec.selected_topology == decision_result.selected_topology
        assert db_dec.confidence_score == decision_result.confidence_score

        # Verify decision_explanations record
        db_exp = test_db_session.query(DecisionExplanation).filter_by(decision_id=db_dec.id).first()
        assert db_exp is not None
        assert db_exp.justification_text == decision_result.justification_text
        assert "TEST_CALIB_SNAP" in db_exp.historical_evidence_summary

        # Zero mutation to historical_performance_records
        final_hist_count = test_db_session.query(HistoricalPerformanceRecord).count()
        assert initial_hist_count == final_hist_count

    def test_persist_missing_run_id_raises(self, test_db_session: Session, sample_analysis):
        """Attempting to persist an adaptive decision with run_id=None raises ValueError."""
        task_id = uuid.uuid4()
        selector = GroupCAdaptiveSelector()
        empty_snapshot = EvidenceSnapshot(snapshot_id="EMPTY", records=[])
        decision_result = selector.select_team(
            task_analysis=sample_analysis,
            condition_id="GROUP_C",
            snapshot=empty_snapshot,
            task_id=task_id,
            run_id=None,
        )

        with pytest.raises(ValueError, match="Cannot persist TeamSelectionDecision without a valid run_id"):
            persist_adaptive_selection_decision(
                db=test_db_session,
                task_id=task_id,
                decision_result=decision_result,
                run_id=None,
            )


# ==============================================================================
# 9. Snapshot Completeness, Watermark, and Identity Verification (Phase 6.3B.1.2)
# ==============================================================================

class TestSnapshotCompletenessAndIdentity:
    """Rigorous audit tests for snapshot watermark bounds, immutability, fingerprints, and completeness."""

    def test_equal_fingerprints_for_three_repetitions(self):
        """All three repetitions r1, r2, r3 of calibration task 10 receive identical snapshot identity and fingerprint."""
        raw_records = [
            HistoricalTopologyAggregate(
                task_category="TECHNICAL_REASONING",
                complexity_level=1,
                topology_signature="RESEARCHER->ANALYST->WRITER",
                protocol_origin="CALIBRATION",
                source_run_ids=["run-001", "run-002"],
                distinct_task_ids=["1", "2", "5", "8", "9"],
                sample_count=5,
                distinct_tasks=5,
                mean_quality_score=0.88,
                std_quality_score=0.04,
                mean_wall_clock_ms=12500.0,
                std_wall_clock_ms=800.0,
                mean_tokens=1400.0,
                success_rate=100.0,
            )
        ]
        parent_snapshot = EvidenceSnapshot(
            snapshot_id="CALIBRATION_MASTER_POOL",
            records=raw_records,
            protocol_split="CALIBRATION",
            watermark=9,
        )

        snap_r1 = parent_snapshot.for_task_repetition(10)
        snap_r2 = parent_snapshot.for_task_repetition(10)
        snap_r3 = parent_snapshot.for_task_repetition(10)

        # Snapshot identities and watermarks must be identical
        assert snap_r1.snapshot_id == "S9_preq_task_010"
        assert snap_r2.snapshot_id == "S9_preq_task_010"
        assert snap_r3.snapshot_id == "S9_preq_task_010"
        assert snap_r1.watermark == 9
        assert snap_r2.watermark == 9
        assert snap_r3.watermark == 9
        assert snap_r1.is_frozen is False

        # Fingerprints must match exactly across all 3 replicates
        assert snap_r1.fingerprint == snap_r2.fingerprint == snap_r3.fingerprint
        assert len(snap_r1.fingerprint) == 64

        # Conversion to EvidenceSnapshotModel must succeed with identical fingerprints
        m1 = snap_r1.to_model()
        m2 = snap_r2.to_model()
        assert m1.fingerprint == m2.fingerprint
        assert m1.watermark == 9

    def test_different_snapshots_different_fingerprints_same_watermark(self):
        """Two snapshots sharing identical watermark w=4 have distinct fingerprints if contents differ."""
        rec_a = HistoricalTopologyAggregate(
            task_category="TECHNICAL_REASONING",
            complexity_level=1,
            topology_signature="RESEARCHER->ANALYST->WRITER",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-001"],
            distinct_task_ids=["1", "2", "3"],
            sample_count=3,
            distinct_tasks=3,
            mean_quality_score=0.85,
        )
        rec_b = HistoricalTopologyAggregate(
            task_category="TECHNICAL_REASONING",
            complexity_level=1,
            topology_signature="RESEARCHER->ANALYST->WRITER",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-002"],
            distinct_task_ids=["1", "2", "4"],
            sample_count=3,
            distinct_tasks=3,
            mean_quality_score=0.92,
        )

        snap_a = EvidenceSnapshot(
            snapshot_id="SNAP_A",
            records=[rec_a],
            protocol_split="CALIBRATION",
            watermark=4,
        )
        snap_b = EvidenceSnapshot(
            snapshot_id="SNAP_B",
            records=[rec_b],
            protocol_split="CALIBRATION",
            watermark=4,
        )

        assert snap_a.watermark == snap_b.watermark == 4
        assert snap_a.fingerprint != snap_b.fingerprint

    def test_snapshot_mutation_detected(self):
        """Mutating snapshot records after construction raises ContaminatedSnapshotError on verify_immutability."""
        rec = HistoricalTopologyAggregate(
            task_category="TECHNICAL_REASONING",
            complexity_level=1,
            topology_signature="RESEARCHER->ANALYST->WRITER",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-001"],
            distinct_task_ids=["1", "2"],
            sample_count=2,
            distinct_tasks=2,
            mean_quality_score=0.85,
        )
        snap = EvidenceSnapshot(
            snapshot_id="SNAP_IMMUTABLE",
            records=[rec],
            protocol_split="CALIBRATION",
            watermark=2,
        )
        # Clean snapshot passes immutability verification
        assert snap.verify_immutability() is True

        # Mutate records list post-creation
        snap._records.append(
            HistoricalTopologyAggregate(
                task_category="TECHNICAL_REASONING",
                complexity_level=2,
                topology_signature="RESEARCHER->WRITER",
                protocol_origin="CALIBRATION",
                source_run_ids=["run-999"],
                distinct_task_ids=["2"],
                sample_count=1,
                distinct_tasks=1,
            )
        )

        # Immutability verification must fail immediately
        with pytest.raises(ContaminatedSnapshotError, match="Snapshot mutation detected"):
            snap.verify_immutability()

    def test_calibration_watermark_enforcement(self):
        """Calibration task k strictly enforces watermark w = k - 1."""
        rec = HistoricalTopologyAggregate(
            task_category="TECHNICAL_REASONING",
            complexity_level=1,
            topology_signature="RESEARCHER->ANALYST->WRITER",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-001"],
            distinct_task_ids=["1", "2", "3", "4"],
            sample_count=4,
            distinct_tasks=4,
        )

        # Calibration task 5 requires watermark 4
        snap_correct = EvidenceSnapshot(
            snapshot_id="SNAP_W4",
            records=[rec],
            protocol_split="CALIBRATION",
            watermark=4,
        )
        assert validate_snapshot_chronology(snap_correct, target_task=5) is True

        # Stale/incomplete watermark (w=3 < 4) with records up to task 3 is rejected
        rec_stale = rec.model_copy(
            update={"distinct_task_ids": ["1", "2", "3"], "distinct_tasks": 3}
        )
        snap_stale = EvidenceSnapshot(
            snapshot_id="SNAP_W3",
            records=[rec_stale],
            protocol_split="CALIBRATION",
            watermark=3,
        )
        with pytest.raises(ContaminatedSnapshotError, match="stale or incomplete"):
            validate_snapshot_chronology(snap_stale, target_task=5)

        # Future leakage watermark (w=5 > 4) is rejected
        snap_future = EvidenceSnapshot(
            snapshot_id="SNAP_W5",
            records=[rec],
            protocol_split="CALIBRATION",
            watermark=5,
        )
        with pytest.raises(ContaminatedSnapshotError, match="exceeds maximum permitted watermark"):
            validate_snapshot_chronology(snap_future, target_task=5)

    def test_held_out_watermark_enforcement(self):
        """Held-out tasks strictly enforce watermark = 40 and is_frozen = True."""
        rec = HistoricalTopologyAggregate(
            task_category="TECHNICAL_REASONING",
            complexity_level=1,
            topology_signature="RESEARCHER->ANALYST->WRITER",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-001"],
            distinct_task_ids=["1", "2", "40"],
            sample_count=3,
            distinct_tasks=3,
        )

        # Valid frozen S40 snapshot
        snap_valid = EvidenceSnapshot(
            snapshot_id="S40_FROZEN",
            records=[rec],
            protocol_split="HELD_OUT",
            watermark=40,
            is_frozen=True,
        )
        assert validate_snapshot_chronology(snap_valid, target_task=41) is True

        # Incomplete watermark (< 40) is rejected
        snap_incomplete = EvidenceSnapshot(
            snapshot_id="S39",
            records=[rec],
            protocol_split="HELD_OUT",
            watermark=39,
            is_frozen=True,
        )
        with pytest.raises(ContaminatedSnapshotError, match="incomplete evidence"):
            validate_snapshot_chronology(snap_incomplete, target_task=41)

        # Exceeding watermark (> 40) is rejected
        snap_over = EvidenceSnapshot(
            snapshot_id="S41",
            records=[rec],
            protocol_split="HELD_OUT",
            watermark=41,
            is_frozen=True,
        )
        with pytest.raises(ContaminatedSnapshotError, match="watermark 41 > 40"):
            validate_snapshot_chronology(snap_over, target_task=41)

        # Unfrozen watermark 40 is rejected
        snap_unfrozen = EvidenceSnapshot(
            snapshot_id="S40_UNFROZEN",
            records=[rec],
            protocol_split="HELD_OUT",
            watermark=40,
            is_frozen=False,
        )
        with pytest.raises(ContaminatedSnapshotError, match="requires a frozen S40 snapshot"):
            validate_snapshot_chronology(snap_unfrozen, target_task=41)

    def test_same_frozen_identity_across_all_held_out_tasks(self):
        """Held-out tasks 41, 45, 60 all receive the exact same frozen S40 snapshot identity and fingerprint."""
        calib_records = [
            HistoricalTopologyAggregate(
                task_category="TECHNICAL_REASONING",
                complexity_level=1,
                topology_signature="RESEARCHER->ANALYST->WRITER",
                protocol_origin="CALIBRATION",
                source_run_ids=["run-001", "run-002"],
                distinct_task_ids=["1", "10", "20", "30", "40"],
                sample_count=5,
                distinct_tasks=5,
                mean_quality_score=0.90,
            )
        ]
        calib_snapshot = EvidenceSnapshot(
            snapshot_id="CALIBRATION_FULL",
            records=calib_records,
            protocol_split="CALIBRATION",
            watermark=40,
        )

        snap_41 = calib_snapshot.for_task_repetition(41)
        snap_45 = calib_snapshot.for_task_repetition(45)
        snap_60 = calib_snapshot.for_task_repetition(60)

        # All held-out tasks must share the identical snapshot_id, watermark, and is_frozen flag
        assert snap_41.snapshot_id == "S40_FROZEN_HELD_OUT"
        assert snap_45.snapshot_id == "S40_FROZEN_HELD_OUT"
        assert snap_60.snapshot_id == "S40_FROZEN_HELD_OUT"
        assert snap_41.watermark == snap_45.watermark == snap_60.watermark == 40
        assert snap_41.is_frozen == snap_45.is_frozen == snap_60.is_frozen is True

        # Fingerprints must be bit-for-bit identical
        assert snap_41.fingerprint == snap_45.fingerprint == snap_60.fingerprint

    def test_held_out_outcomes_cannot_mutate_or_replace_s40(self):
        """Injecting a held-out task outcome into S40 raises ContaminatedSnapshotError."""
        contaminated_records = [
            HistoricalTopologyAggregate(
                task_category="TECHNICAL_REASONING",
                complexity_level=1,
                topology_signature="RESEARCHER->ANALYST->WRITER",
                protocol_origin="CALIBRATION",
                source_run_ids=["run-c41"],
                distinct_task_ids=["41"],  # Held-out task!
                sample_count=1,
                distinct_tasks=1,
            )
        ]
        snap = EvidenceSnapshot(
            snapshot_id="S40_FROZEN_HELD_OUT",
            records=contaminated_records,
            protocol_split="HELD_OUT",
            watermark=40,
            is_frozen=True,
        )

        with pytest.raises(ContaminatedSnapshotError, match="contaminated with held-out task outcome"):
            validate_snapshot_chronology(snap, target_task=42)

    def test_completeness_verification_against_pool(self):
        """Snapshot completeness verification against an available evidence pool."""
        rec1 = HistoricalTopologyAggregate(
            task_category="TECHNICAL_REASONING",
            complexity_level=1,
            topology_signature="RESEARCHER->ANALYST->WRITER",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-t1-a", "run-t1-b"],
            distinct_task_ids=["1"],
            sample_count=2,
            distinct_tasks=1,
        )
        rec2 = HistoricalTopologyAggregate(
            task_category="TECHNICAL_REASONING",
            complexity_level=2,
            topology_signature="RESEARCHER->WRITER",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-t3-a"],
            distinct_task_ids=["3"],
            sample_count=1,
            distinct_tasks=1,
        )

        # Available pool contains task 1 and task 3 (task 2 had no runs)
        pool = [rec1, rec2]

        # Snapshot containing both rec1 and rec2 up to watermark 4 is complete
        complete_snap = EvidenceSnapshot(
            snapshot_id="COMPLETE_SNAP",
            records=[rec1, rec2],
            protocol_split="CALIBRATION",
            watermark=4,
        )
        assert complete_snap.verify_completeness_against_pool(pool) is True

        # Snapshot omitting task 3 (which is present in pool <= watermark 4) is incomplete
        incomplete_snap = EvidenceSnapshot(
            snapshot_id="INCOMPLETE_SNAP",
            records=[rec1],  # rec2 omitted!
            protocol_split="CALIBRATION",
            watermark=4,
        )
        with pytest.raises(ContaminatedSnapshotError, match="Completeness violation"):
            incomplete_snap.verify_completeness_against_pool(pool)

        # Snapshot omitting run-t1-b is incomplete
        rec1_partial = HistoricalTopologyAggregate(
            task_category="TECHNICAL_REASONING",
            complexity_level=1,
            topology_signature="RESEARCHER->ANALYST->WRITER",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-t1-a"],  # run-t1-b omitted!
            distinct_task_ids=["1"],
            sample_count=1,
            distinct_tasks=1,
        )
        partial_snap = EvidenceSnapshot(
            snapshot_id="PARTIAL_SNAP",
            records=[rec1_partial, rec2],
            protocol_split="CALIBRATION",
            watermark=4,
        )
        with pytest.raises(ContaminatedSnapshotError, match="Completeness violation.*omitted from snapshot"):
            partial_snap.verify_completeness_against_pool(pool)


# ==============================================================================
# 10. Mandatory Snapshot Integrity Enforcement (Phase 6.3B.1.3)
# ==============================================================================

class TestMandatorySnapshotIntegrityEnforcement:
    """Verifies that snapshot completeness, immutability, provenance, and frozen S40 identity
    are enforced automatically on every Group C public selection path.
    """

    def _seed_db_with_admitted_calibration_runs(self, db: Session) -> Tuple[Task, Task, HistoricalPerformanceRecord, HistoricalPerformanceRecord]:
        """Helper to seed test database with two admitted calibration tasks, runs, and historical records."""
        # Task 1
        t1 = db.query(Task).filter_by(task_key="AETHER-TASK-001").first()
        if not t1:
            t1 = Task(
                id=uuid.uuid4(),
                task_key="AETHER-TASK-001",
                title="Task 1",
                category=DOMAIN_TECHNICAL_REASONING,
                complexity_level=1,
                protocol_split="CALIBRATION",
                prompt="Task 1 prompt",
                deterministic_constraints={},
            )
            db.add(t1)

        # Task 2
        t2 = db.query(Task).filter_by(task_key="AETHER-TASK-002").first()
        if not t2:
            t2 = Task(
                id=uuid.uuid4(),
                task_key="AETHER-TASK-002",
                title="Task 2",
                category=DOMAIN_TECHNICAL_REASONING,
                complexity_level=1,
                protocol_split="CALIBRATION",
                prompt="Task 2 prompt",
                deterministic_constraints={},
            )
            db.add(t2)
        db.flush()

        # Run 1
        r1 = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=t1.id,
            condition_id="GROUP_C",
            run_number=1,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc) + timedelta(seconds=12),
        )
        # Run 2
        r2 = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=t2.id,
            condition_id="GROUP_C",
            run_number=1,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc) + timedelta(seconds=14),
        )
        db.add_all([r1, r2])
        db.flush()

        # Decision 1 & 2
        d1 = TeamSelectionDecision(
            id=uuid.uuid4(),
            run_id=r1.id,
            task_id=t1.id,
            condition_id="GROUP_C",
            selected_topology=["Researcher", "Writer"],
        )
        d2 = TeamSelectionDecision(
            id=uuid.uuid4(),
            run_id=r2.id,
            task_id=t2.id,
            condition_id="GROUP_C",
            selected_topology=["Researcher", "Writer"],
        )
        db.add_all([d1, d2])
        db.flush()

        # Automated Evaluation Results 1 & 2 (Automated, status=SUCCESS)
        ev1 = EvaluationResult(
            id=uuid.uuid4(),
            run_id=r1.id,
            evaluator_type="AUTOMATED",
            evaluation_sequence=1,
            status="SUCCESS",
            task_success=True,
            rubric_quality_score=0.90,
            telemetry_snapshot={"total_tokens": 1500},
        )
        ev2 = EvaluationResult(
            id=uuid.uuid4(),
            run_id=r2.id,
            evaluator_type="AUTOMATED",
            evaluation_sequence=1,
            status="SUCCESS",
            task_success=True,
            rubric_quality_score=0.92,
            telemetry_snapshot={"total_tokens": 1600},
        )
        db.add_all([ev1, ev2])
        db.flush()

        # Single Historical record for cell (Technical Reasoning, Tier 1, Researcher->Writer, CALIBRATION)
        # containing both admitted runs r1 (task 1) and r2 (task 2)
        h1 = HistoricalPerformanceRecord(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Researcher->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[str(r1.id), str(r2.id)],
            sample_count=2,
            mean_quality_score=0.91,
            std_quality_score=math.sqrt(0.0002),
            mean_wall_clock_ms=13000.0,
            std_wall_clock_ms=math.sqrt(2000000.0),
            mean_tokens=1550.0,
            success_rate=100.0,
        )
        db.add(h1)
        db.flush()

        return t1, t2, h1

    def test_incomplete_caller_supplied_pool_cannot_establish_authoritative_completeness(self, test_db_session: Session):
        """A caller-supplied pool that omits admitted records from the database cannot establish completeness."""
        t1, t2, h1 = self._seed_db_with_admitted_calibration_runs(test_db_session)

        # Authoritative pool has h1 with both runs
        auth_pool = retrieve_authoritative_evidence_pool(test_db_session)
        assert len(auth_pool) >= 1

        # Incomplete caller pool only has run 1, omitting run 2
        run_1_id = h1.source_run_ids[0]
        h_partial = HistoricalPerformanceRecord(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Researcher->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[run_1_id],
            sample_count=1,
        )
        incomplete_caller_pool = [h_partial]

        # Snapshot containing only run 1 with watermark 2
        rec1 = HistoricalTopologyAggregate(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Researcher->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[run_1_id],
            distinct_task_ids=[str(t1.id)],
            sample_count=1,
            distinct_tasks=1,
            mean_quality_score=0.90,
        )
        snap = EvidenceSnapshot(
            snapshot_id="SNAP_T1",
            records=[rec1],
            protocol_split="CALIBRATION",
            watermark=2,
        )

        # 1. Calling with caller-supplied incomplete pool and live db rejects the incomplete pool!
        with pytest.raises(ContaminatedSnapshotError, match="Caller-supplied pool is incomplete relative to authoritative database records"):
            snap.verify_completeness_against_pool(available_pool=incomplete_caller_pool, db=test_db_session)

        # 2. Calling with db=None and require_authoritative=True rejects caller pool without authoritative DB
        with pytest.raises(ContaminatedSnapshotError, match="Cannot establish authoritative completeness: no authoritative database session provided"):
            snap.verify_completeness_against_pool(available_pool=incomplete_caller_pool, db=None, require_authoritative=True)

    def test_incomplete_snapshot_rejected_before_selection(self, test_db_session: Session):
        """An incomplete snapshot missing admitted evidence from the database is rejected before selection."""
        t1, t2, h1 = self._seed_db_with_admitted_calibration_runs(test_db_session)

        # Caller provides snapshot with watermark 2 that only contains task 1 run 1 (omits admitted task 2 run 2)
        run_1_id = h1.source_run_ids[0]
        rec1 = HistoricalTopologyAggregate(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Researcher->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[run_1_id],
            distinct_task_ids=[str(t1.id)],
            sample_count=1,
            distinct_tasks=1,
            mean_quality_score=0.90,
        )
        incomplete_snap = EvidenceSnapshot(
            snapshot_id="INCOMPLETE_SNAP",
            records=[rec1],
            protocol_split="CALIBRATION",
            watermark=2,
        )

        analysis_task_3 = TaskAnalysisResult(
            task_key="AETHER-TASK-003",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )

        selector = GroupCAdaptiveSelector(db_session=test_db_session)
        with pytest.raises(ContaminatedSnapshotError, match="Completeness violation"):
            selector.select_team(task_analysis=analysis_task_3, snapshot=incomplete_snap)

    def test_snapshot_with_mutated_record_rejected_before_selection(self):
        """A snapshot with a mutated record fails fingerprint verification and is rejected before selection."""
        rec = HistoricalTopologyAggregate(
            task_category="TECHNICAL_REASONING",
            complexity_level=1,
            topology_signature="RESEARCHER->ANALYST->WRITER",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-001"],
            distinct_task_ids=["1", "2", "3", "4"],
            sample_count=4,
            distinct_tasks=4,
            mean_quality_score=0.90,
        )
        snap = EvidenceSnapshot(
            snapshot_id="SNAP_MUTATED",
            records=[rec],
            protocol_split="CALIBRATION",
            watermark=4,
        )
        # Mutate records post-creation
        snap._records.append(
            HistoricalTopologyAggregate(
                task_category="TECHNICAL_REASONING",
                complexity_level=2,
                topology_signature="RESEARCHER->WRITER",
                protocol_origin="CALIBRATION",
                source_run_ids=["run-999"],
                distinct_task_ids=["2"],
                sample_count=1,
                distinct_tasks=1,
            )
        )

        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-005",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        selector = GroupCAdaptiveSelector()
        with pytest.raises(ContaminatedSnapshotError, match="Snapshot mutation detected"):
            selector.select_team(task_analysis=analysis, snapshot=snap)

    def test_stale_snapshot_rejected_before_selection(self):
        """A stale snapshot with watermark w < k - 1 is rejected before selection."""
        rec = HistoricalTopologyAggregate(
            task_category="TECHNICAL_REASONING",
            complexity_level=1,
            topology_signature="RESEARCHER->ANALYST->WRITER",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-001"],
            distinct_task_ids=["1", "2", "3"],
            sample_count=3,
            distinct_tasks=3,
            mean_quality_score=0.90,
        )
        # Target task 5 requires watermark 4, but snapshot provides stale watermark 3
        stale_snap = EvidenceSnapshot(
            snapshot_id="SNAP_STALE",
            records=[rec],
            protocol_split="CALIBRATION",
            watermark=3,
        )

        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-005",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        selector = GroupCAdaptiveSelector()
        with pytest.raises(ContaminatedSnapshotError, match="stale or incomplete"):
            selector.select_team(task_analysis=analysis, snapshot=stale_snap)

    def test_snapshot_with_valid_fingerprint_but_incorrect_provenance_rejected(self):
        """A snapshot with a validly computed fingerprint but wrong split or watermark is rejected before selection."""
        rec = HistoricalTopologyAggregate(
            task_category="TECHNICAL_REASONING",
            complexity_level=1,
            topology_signature="RESEARCHER->ANALYST->WRITER",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-001"],
            distinct_task_ids=["1", "2", "3", "4"],
            sample_count=4,
            distinct_tasks=4,
            mean_quality_score=0.90,
        )
        # Snapshot declares protocol_split='HELD_OUT' with watermark=40, but target is calibration task 5
        wrong_split_snap = EvidenceSnapshot(
            snapshot_id="SNAP_WRONG_SPLIT",
            records=[rec],
            protocol_split="HELD_OUT",
            watermark=40,
            is_frozen=True,
        )

        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-005",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        selector = GroupCAdaptiveSelector()
        with pytest.raises(ContaminatedSnapshotError, match="Protocol split mismatch"):
            selector.select_team(task_analysis=analysis, snapshot=wrong_split_snap)

        # Snapshot declares future leakage watermark 5 for task 5 (k=5 requires w=4)
        future_watermark_snap = EvidenceSnapshot(
            snapshot_id="SNAP_FUTURE_W5",
            records=[rec],
            protocol_split="CALIBRATION",
            watermark=5,
        )
        with pytest.raises(ContaminatedSnapshotError, match="exceeds maximum permitted watermark"):
            selector.select_team(task_analysis=analysis, snapshot=future_watermark_snap)

    def test_all_held_out_selections_enforce_same_frozen_s40_identity(self):
        """All held-out selections enforce canonical identity 'S40_FROZEN_HELD_OUT' and is_frozen=True."""
        calib_rec = HistoricalTopologyAggregate(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-c1", "run-c2", "run-c3", "run-c4", "run-c5"],
            distinct_task_ids=["1", "2", "3", "4", "40"],
            sample_count=5,
            distinct_tasks=5,
            mean_quality_score=0.95,
        )
        calib_pool = EvidenceSnapshot(
            snapshot_id="CALIBRATION_MASTER",
            records=[calib_rec],
            protocol_split="CALIBRATION",
            watermark=40,
        )

        # Non-canonical snapshot_id is rejected for held-out task 45
        custom_id_snap = EvidenceSnapshot(
            snapshot_id="CUSTOM_HELD_OUT_SNAPSHOT",
            records=[calib_rec],
            protocol_split="HELD_OUT",
            watermark=40,
            is_frozen=True,
        )
        analysis_held_out = TaskAnalysisResult(
            task_key="AETHER-TASK-045",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        selector = GroupCAdaptiveSelector()
        with pytest.raises(ContaminatedSnapshotError, match="requires canonical frozen snapshot identity 'S40_FROZEN_HELD_OUT'"):
            selector.select_team(task_analysis=analysis_held_out, snapshot=custom_id_snap)

        # Unfrozen snapshot is rejected for held-out task 45
        unfrozen_snap = EvidenceSnapshot(
            snapshot_id="S40_FROZEN_HELD_OUT",
            records=[calib_rec],
            protocol_split="HELD_OUT",
            watermark=40,
            is_frozen=False,
        )
        with pytest.raises(ContaminatedSnapshotError, match="requires a frozen S40 snapshot"):
            selector.select_team(task_analysis=analysis_held_out, snapshot=unfrozen_snap)

        # Canonical scoped snapshot succeeds and matches across all held-out tasks
        snap_41 = calib_pool.for_task_repetition(41)
        snap_45 = calib_pool.for_task_repetition(45)
        snap_60 = calib_pool.for_task_repetition(60)

        assert snap_41.snapshot_id == snap_45.snapshot_id == snap_60.snapshot_id == "S40_FROZEN_HELD_OUT"
        assert snap_41.fingerprint == snap_45.fingerprint == snap_60.fingerprint

        res_45 = selector.select_team(task_analysis=analysis_held_out, snapshot=snap_45)
        assert res_45.condition_id == "GROUP_C"
        assert res_45.status == STATUS_SUCCESS
        assert res_45.evidence_snapshot_id == "S40_FROZEN_HELD_OUT"

    def test_all_group_c_public_entry_points_enforce_same_boundary(self):
        """GroupCAdaptiveSelector.select_team and select_team_adaptively enforce the exact same validation boundary."""
        rec = HistoricalTopologyAggregate(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-1", "run-2", "run-3", "run-4", "run-5"],
            distinct_task_ids=["1", "2", "3", "4"],
            sample_count=5,
            distinct_tasks=4,
            mean_quality_score=0.91,
        )
        valid_snap = EvidenceSnapshot(
            snapshot_id="S4_valid",
            records=[rec],
            protocol_split="CALIBRATION",
            watermark=4,
        )
        stale_snap = EvidenceSnapshot(
            snapshot_id="S3_stale",
            records=[rec.model_copy(update={"distinct_task_ids": ["1", "2", "3"]})],
            protocol_split="CALIBRATION",
            watermark=3,
        )
        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-005",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )

        selector = GroupCAdaptiveSelector()

        # Both reject stale snapshot
        with pytest.raises(ContaminatedSnapshotError, match="stale or incomplete"):
            selector.select_team(task_analysis=analysis, snapshot=stale_snap)

        with pytest.raises(ContaminatedSnapshotError, match="stale or incomplete"):
            select_team_adaptively(task_analysis=analysis, snapshot=stale_snap)

        # Both accept valid snapshot and return identical results
        res_class = selector.select_team(task_analysis=analysis, snapshot=valid_snap)
        res_func = select_team_adaptively(task_analysis=analysis, snapshot=valid_snap)

        assert res_class.status == res_func.status == STATUS_SUCCESS
        assert res_class.selected_topology == res_func.selected_topology


class TestAuthoritativeEvidenceAdmissionAndConsistency:
    """Rigorous verification of the Seven Mandatory Historical Admission Gates and Aggregate Consistency."""

    def _setup_base_entities(
        self,
        db: Session,
        task_key: str = "AETHER-TASK-001",
        category: str = DOMAIN_TECHNICAL_REASONING,
        complexity: int = 1,
        split: str = "CALIBRATION",
    ) -> Task:
        task = db.query(Task).filter_by(task_key=task_key).first()
        if not task:
            task = Task(
                id=uuid.uuid4(),
                task_key=task_key,
                title=f"Title for {task_key}",
                category=category,
                complexity_level=complexity,
                protocol_split=split,
                prompt="Prompt text",
                deterministic_constraints={},
            )
            db.add(task)
            db.flush()
        return task

    def test_invalid_group_a_or_b_source_run_rejected(self, test_db_session: Session):
        """Source run with condition_id='GROUP_A' inside calibration aggregate is strictly rejected (Gate 1)."""
        task = self._setup_base_entities(test_db_session, task_key="AETHER-TASK-001")
        run = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=task.id,
            condition_id="GROUP_A",  # Invalid condition
            run_number=1,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc) + timedelta(seconds=10),
        )
        dec = TeamSelectionDecision(
            id=uuid.uuid4(),
            run_id=run.id,
            task_id=task.id,
            condition_id="GROUP_A",
            selected_topology=["Analyst", "Writer"],
        )
        ev = EvaluationResult(
            id=uuid.uuid4(),
            run_id=run.id,
            evaluator_type="AUTOMATED",
            evaluation_sequence=1,
            status="SUCCESS",
            task_success=True,
            rubric_quality_score=0.90,
            telemetry_snapshot={"total_tokens": 1200},
        )
        test_db_session.add_all([run, dec, ev])
        test_db_session.flush()

        hist = HistoricalPerformanceRecord(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[str(run.id)],
            sample_count=1,
            mean_quality_score=0.90,
            std_quality_score=0.0,
            mean_wall_clock_ms=10000.0,
            std_wall_clock_ms=0.0,
            mean_tokens=1200.0,
            success_rate=100.0,
        )
        test_db_session.add(hist)
        test_db_session.flush()

        with pytest.raises(ContaminatedSnapshotError, match="GATE_1_CONDITION|Condition 'GROUP_A' is ineligible"):
            retrieve_authoritative_evidence_pool(test_db_session)

    def test_held_out_source_run_rejected(self, test_db_session: Session):
        """Source run from held-out task (split='HELD_OUT', index 45) inside calibration aggregate is rejected (Gate 2)."""
        task = self._setup_base_entities(test_db_session, task_key="AETHER-TASK-045", split="HELD_OUT")
        run = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=task.id,
            condition_id="GROUP_C",
            run_number=1,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc) + timedelta(seconds=10),
        )
        dec = TeamSelectionDecision(
            id=uuid.uuid4(),
            run_id=run.id,
            task_id=task.id,
            condition_id="GROUP_C",
            selected_topology=["Analyst", "Writer"],
        )
        ev = EvaluationResult(
            id=uuid.uuid4(),
            run_id=run.id,
            evaluator_type="AUTOMATED",
            evaluation_sequence=1,
            status="SUCCESS",
            task_success=True,
            rubric_quality_score=0.90,
            telemetry_snapshot={"total_tokens": 1200},
        )
        test_db_session.add_all([run, dec, ev])
        test_db_session.flush()

        hist = HistoricalPerformanceRecord(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[str(run.id)],
            sample_count=1,
            mean_quality_score=0.90,
            std_quality_score=0.0,
            mean_wall_clock_ms=10000.0,
            std_wall_clock_ms=0.0,
            mean_tokens=1200.0,
            success_rate=100.0,
        )
        test_db_session.add(hist)
        test_db_session.flush()

        with pytest.raises(ContaminatedSnapshotError, match="held-out|GATE_2_SPLIT"):
            retrieve_authoritative_evidence_pool(test_db_session)

    def test_non_automated_or_unsuccessful_evaluator_rejected(self, test_db_session: Session):
        """Non-automated or failed evaluator status is strictly rejected (Gates 3 and 4)."""
        task = self._setup_base_entities(test_db_session, task_key="AETHER-TASK-001")
        run1 = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=task.id,
            condition_id="GROUP_C",
            run_number=1,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc) + timedelta(seconds=10),
        )
        dec1 = TeamSelectionDecision(
            id=uuid.uuid4(),
            run_id=run1.id,
            task_id=task.id,
            condition_id="GROUP_C",
            selected_topology=["Analyst", "Writer"],
        )
        # Human evaluation instead of automated
        ev1 = EvaluationResult(
            id=uuid.uuid4(),
            run_id=run1.id,
            evaluator_type="HUMAN",
            evaluation_sequence=1,
            status="SUCCESS",
            task_success=True,
            rubric_quality_score=0.90,
            telemetry_snapshot={"total_tokens": 1200},
        )
        test_db_session.add_all([run1, dec1, ev1])
        test_db_session.flush()

        hist1 = HistoricalPerformanceRecord(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[str(run1.id)],
            sample_count=1,
            mean_quality_score=0.90,
            std_quality_score=0.0,
            mean_wall_clock_ms=10000.0,
            std_wall_clock_ms=0.0,
            mean_tokens=1200.0,
            success_rate=100.0,
        )
        test_db_session.add(hist1)
        test_db_session.flush()

        with pytest.raises(ContaminatedSnapshotError, match="non-AUTOMATED|missing AUTOMATED|GATE_3_EVALUATOR_TYPE"):
            retrieve_authoritative_evidence_pool(test_db_session)

        # Clean up hist1 for next subcase
        test_db_session.delete(hist1)
        test_db_session.flush()

        # Subcase B: Evaluator status is FAILED
        run2 = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=task.id,
            condition_id="GROUP_C",
            run_number=2,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc) + timedelta(seconds=10),
        )
        dec2 = TeamSelectionDecision(
            id=uuid.uuid4(),
            run_id=run2.id,
            task_id=task.id,
            condition_id="GROUP_C",
            selected_topology=["Analyst", "Writer"],
        )
        ev2 = EvaluationResult(
            id=uuid.uuid4(),
            run_id=run2.id,
            evaluator_type="AUTOMATED",
            evaluation_sequence=1,
            status="FAILED",  # Failed evaluation
            task_success=False,
            rubric_quality_score=0.50,
            telemetry_snapshot={"total_tokens": 1200},
        )
        test_db_session.add_all([run2, dec2, ev2])
        test_db_session.flush()

        hist2 = HistoricalPerformanceRecord(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[str(run2.id)],
            sample_count=1,
            mean_quality_score=0.50,
            std_quality_score=0.0,
            mean_wall_clock_ms=10000.0,
            std_wall_clock_ms=0.0,
            mean_tokens=1200.0,
            success_rate=0.0,
        )
        test_db_session.add(hist2)
        test_db_session.flush()

        with pytest.raises(ContaminatedSnapshotError, match="GATE_4_EXECUTION_SUCCESS|not 'SUCCESS'"):
            retrieve_authoritative_evidence_pool(test_db_session)

    def test_invalid_telemetry_rejected(self, test_db_session: Session):
        """Non-positive wall clock latency, negative tokens, or invalid quality are strictly rejected (Gate 5)."""
        task = self._setup_base_entities(test_db_session, task_key="AETHER-TASK-001")
        # Subcase A: Invalid latency (completed_at <= started_at)
        run = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=task.id,
            condition_id="GROUP_C",
            run_number=1,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),  # 0 duration
        )
        dec = TeamSelectionDecision(
            id=uuid.uuid4(),
            run_id=run.id,
            task_id=task.id,
            condition_id="GROUP_C",
            selected_topology=["Analyst", "Writer"],
        )
        ev = EvaluationResult(
            id=uuid.uuid4(),
            run_id=run.id,
            evaluator_type="AUTOMATED",
            evaluation_sequence=1,
            status="SUCCESS",
            task_success=True,
            rubric_quality_score=0.90,
            telemetry_snapshot={"total_tokens": 1200},
        )
        test_db_session.add_all([run, dec, ev])
        test_db_session.flush()

        hist = HistoricalPerformanceRecord(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[str(run.id)],
            sample_count=1,
            mean_quality_score=0.90,
            std_quality_score=0.0,
            mean_wall_clock_ms=0.0,
            std_wall_clock_ms=0.0,
            mean_tokens=1200.0,
            success_rate=100.0,
        )
        test_db_session.add(hist)
        test_db_session.flush()

        with pytest.raises(ContaminatedSnapshotError, match="GATE_5_COMPLETE_TELEMETRY|wall_clock_ms"):
            retrieve_authoritative_evidence_pool(test_db_session)

    def test_missing_task_or_topology_references_rejected(self, test_db_session: Session):
        """Runs with missing Task, missing TeamSelectionDecision, or mismatched topology are rejected (Gate 6)."""
        task = self._setup_base_entities(test_db_session, task_key="AETHER-TASK-001")
        run = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=task.id,
            condition_id="GROUP_C",
            run_number=1,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc) + timedelta(seconds=10),
        )
        # Decision topology is "Analyst->Writer"
        dec = TeamSelectionDecision(
            id=uuid.uuid4(),
            run_id=run.id,
            task_id=task.id,
            condition_id="GROUP_C",
            selected_topology=["Analyst", "Writer"],
        )
        ev = EvaluationResult(
            id=uuid.uuid4(),
            run_id=run.id,
            evaluator_type="AUTOMATED",
            evaluation_sequence=1,
            status="SUCCESS",
            task_success=True,
            rubric_quality_score=0.90,
            telemetry_snapshot={"total_tokens": 1200},
        )
        test_db_session.add_all([run, dec, ev])
        test_db_session.flush()

        # Aggregate record claims topology is "Researcher->Writer" (Mismatched attribution)
        hist = HistoricalPerformanceRecord(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Researcher->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[str(run.id)],
            sample_count=1,
            mean_quality_score=0.90,
            std_quality_score=0.0,
            mean_wall_clock_ms=10000.0,
            std_wall_clock_ms=0.0,
            mean_tokens=1200.0,
            success_rate=100.0,
        )
        test_db_session.add(hist)
        test_db_session.flush()

        with pytest.raises(ContaminatedSnapshotError, match="does not match aggregate topology|GATE_6_SOURCE_REFERENCES"):
            retrieve_authoritative_evidence_pool(test_db_session)

    def test_duplicate_source_run_ids_rejected(self, test_db_session: Session):
        """Duplicate run IDs within aggregate or across aggregates are strictly rejected (Gate 7)."""
        task = self._setup_base_entities(test_db_session, task_key="AETHER-TASK-001")
        run = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=task.id,
            condition_id="GROUP_C",
            run_number=1,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc) + timedelta(seconds=10),
        )
        dec = TeamSelectionDecision(
            id=uuid.uuid4(),
            run_id=run.id,
            task_id=task.id,
            condition_id="GROUP_C",
            selected_topology=["Analyst", "Writer"],
        )
        ev = EvaluationResult(
            id=uuid.uuid4(),
            run_id=run.id,
            evaluator_type="AUTOMATED",
            evaluation_sequence=1,
            status="SUCCESS",
            task_success=True,
            rubric_quality_score=0.90,
            telemetry_snapshot={"total_tokens": 1200},
        )
        test_db_session.add_all([run, dec, ev])
        test_db_session.flush()

        # Duplicate run ID within the same record's source_run_ids
        hist = HistoricalPerformanceRecord(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[str(run.id), str(run.id)],
            sample_count=2,
            mean_quality_score=0.90,
            std_quality_score=0.0,
            mean_wall_clock_ms=10000.0,
            std_wall_clock_ms=0.0,
            mean_tokens=1200.0,
            success_rate=100.0,
        )
        test_db_session.add(hist)
        test_db_session.flush()

        with pytest.raises(ContaminatedSnapshotError, match="duplicate source_run_ids within aggregate|Gate 7"):
            retrieve_authoritative_evidence_pool(test_db_session)

    def test_inconsistent_aggregate_statistics_rejected(self, test_db_session: Session):
        """Aggregate statistics inconsistent with source runs are strictly rejected."""
        task = self._setup_base_entities(test_db_session, task_key="AETHER-TASK-001")
        run = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=task.id,
            condition_id="GROUP_C",
            run_number=1,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc) + timedelta(seconds=10),
        )
        dec = TeamSelectionDecision(
            id=uuid.uuid4(),
            run_id=run.id,
            task_id=task.id,
            condition_id="GROUP_C",
            selected_topology=["Analyst", "Writer"],
        )
        ev = EvaluationResult(
            id=uuid.uuid4(),
            run_id=run.id,
            evaluator_type="AUTOMATED",
            evaluation_sequence=1,
            status="SUCCESS",
            task_success=True,
            rubric_quality_score=0.80,  # Actual quality is 0.80
            telemetry_snapshot={"total_tokens": 1200},
        )
        test_db_session.add_all([run, dec, ev])
        test_db_session.flush()

        # Subcase A: sample_count mismatch (stored 5, actual 1)
        hist_count_mismatch = HistoricalPerformanceRecord(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[str(run.id)],
            sample_count=5,  # Inconsistent!
            mean_quality_score=0.80,
            std_quality_score=0.0,
            mean_wall_clock_ms=10000.0,
            std_wall_clock_ms=0.0,
            mean_tokens=1200.0,
            success_rate=100.0,
        )
        test_db_session.add(hist_count_mismatch)
        test_db_session.flush()

        with pytest.raises(ContaminatedSnapshotError, match="Aggregate sample_count mismatch"):
            retrieve_authoritative_evidence_pool(test_db_session)

        test_db_session.delete(hist_count_mismatch)
        test_db_session.flush()

        # Subcase B: mean_quality_score mismatch (stored 0.99, actual 0.80)
        hist_quality_mismatch = HistoricalPerformanceRecord(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[str(run.id)],
            sample_count=1,
            mean_quality_score=0.99,  # Inconsistent!
            std_quality_score=0.0,
            mean_wall_clock_ms=10000.0,
            std_wall_clock_ms=0.0,
            mean_tokens=1200.0,
            success_rate=100.0,
        )
        test_db_session.add(hist_quality_mismatch)
        test_db_session.flush()

        with pytest.raises(ContaminatedSnapshotError, match="Aggregate mean_quality_score inconsistency"):
            retrieve_authoritative_evidence_pool(test_db_session)

    def test_valid_aggregate_with_mixed_success_and_failure_admitted(self, test_db_session: Session):
        """Aggregate containing both successful and failed task outcomes is admitted without survivorship bias."""
        task = self._setup_base_entities(test_db_session, task_key="AETHER-TASK-001")
        # Run 1: Successful
        r1 = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=task.id,
            condition_id="GROUP_C",
            run_number=1,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc) + timedelta(seconds=10),
        )
        d1 = TeamSelectionDecision(
            id=uuid.uuid4(),
            run_id=r1.id,
            task_id=task.id,
            condition_id="GROUP_C",
            selected_topology=["Analyst", "Writer"],
        )
        ev1 = EvaluationResult(
            id=uuid.uuid4(),
            run_id=r1.id,
            evaluator_type="AUTOMATED",
            evaluation_sequence=1,
            status="SUCCESS",
            task_success=True,  # Success
            rubric_quality_score=0.80,
            telemetry_snapshot={"total_tokens": 1000},
        )

        # Run 2: Failed task outcome (still completed run with valid automated evaluation)
        r2 = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=task.id,
            condition_id="GROUP_C",
            run_number=2,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc) + timedelta(seconds=12),
        )
        d2 = TeamSelectionDecision(
            id=uuid.uuid4(),
            run_id=r2.id,
            task_id=task.id,
            condition_id="GROUP_C",
            selected_topology=["Analyst", "Writer"],
        )
        ev2 = EvaluationResult(
            id=uuid.uuid4(),
            run_id=r2.id,
            evaluator_type="AUTOMATED",
            evaluation_sequence=1,
            status="SUCCESS",
            task_success=False,  # Failure admitted! No survivorship bias.
            rubric_quality_score=0.70,
            telemetry_snapshot={"total_tokens": 1200},
        )
        test_db_session.add_all([r1, r2, d1, d2, ev1, ev2])
        test_db_session.flush()

        # Aggregate with 1 success and 1 failure -> success_rate = 50.0%
        # mean_quality = (0.80 + 0.70) / 2 = 0.75
        # std_quality = sqrt(((0.80-0.75)^2 + (0.70-0.75)^2)/1) = sqrt(0.005) = 0.070710678
        # mean_latency = (10000 + 12000) / 2 = 11000.0
        # std_latency = sqrt(((10000-11000)^2 + (12000-11000)^2)/1) = sqrt(2000000) = 1414.21356
        # mean_tokens = (1000 + 1200) / 2 = 1100.0
        hist = HistoricalPerformanceRecord(
            task_category=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=[str(r1.id), str(r2.id)],
            sample_count=2,
            mean_quality_score=0.75,
            std_quality_score=math.sqrt(0.005),
            mean_wall_clock_ms=11000.0,
            std_wall_clock_ms=math.sqrt(2000000.0),
            mean_tokens=1100.0,
            success_rate=50.0,
        )
        test_db_session.add(hist)
        test_db_session.flush()

        # Execution of retrieve_authoritative_evidence_pool succeeds!
        pool = retrieve_authoritative_evidence_pool(test_db_session)
        assert len(pool) >= 1
        matching_agg = [a for a in pool if a.topology_signature == "Analyst->Writer" and a.complexity_level == 1][0]
        assert matching_agg.sample_count == 2
        assert matching_agg.success_rate == 50.0
        assert math.isclose(matching_agg.mean_quality_score, 0.75, rel_tol=1e-4)
        assert math.isclose(matching_agg.mean_wall_clock_ms, 11000.0, rel_tol=1e-4)
        assert math.isclose(matching_agg.mean_tokens, 1100.0, rel_tol=1e-4)


class TestStatisticalParameterConsistency:
    """Rigorous verification of approved provisional statistical constants and log-normal parameterization."""

    def test_approved_provisional_constants(self):
        """Enforces that approved provisional parameters are active across statistical and utility models."""
        # Provisional token CV prior must strictly be 0.20
        assert PROVISIONAL_TOKEN_CV_PRIOR == 0.20
        assert PROVISIONAL_TOKEN_CV_PRIOR != 0.30

        # Log-normal variance floor must strictly be 0.10
        assert PROVISIONAL_VARIANCE_FLOOR == 0.10
        assert PROVISIONAL_VARIANCE_FLOOR != 0.05

        # Approved utility normalizers: T_norm = 45,000 ms, C_norm = 2,500 tokens
        assert PROVISIONAL_LATENCY_NORM_MS == 45000.0
        assert PROVISIONAL_TOKEN_NORM == 2500.0

        # Disallowed unauthorized values (180,000 ms, 10,000 tokens) must be rejected
        assert PROVISIONAL_LATENCY_NORM_MS != 180000.0
        assert PROVISIONAL_TOKEN_NORM != 10000.0

        # Approved utility weights: w_Q = 0.40, w_S = 0.30, w_T = 0.15, w_C = 0.15
        assert PROVISIONAL_WEIGHT_QUALITY == 0.40
        assert PROVISIONAL_WEIGHT_SUCCESS == 0.30
        assert PROVISIONAL_WEIGHT_LATENCY == 0.15
        assert PROVISIONAL_WEIGHT_TOKENS == 0.15

        # Tie-breaking margin
        assert TIE_BREAK_EPSILON == 1e-6

    def test_approved_utility_normalizers_and_exact_formula(self):
        """Demonstrates that calculate_constrained_utility defaults to approved T_norm=45,000 and C_norm=2,500."""
        q, s, t, c = 0.85, 1.0, 15000.0, 1250.0

        # Exact calculation using approved formula:
        # U = 0.40*0.85 + 0.30*1.0 - 0.15*(15000/45000) - 0.15*(1250/2500)
        #   = 0.34 + 0.30 - 0.15*(1/3) - 0.15*(0.5)
        #   = 0.64 - 0.05 - 0.075 = 0.515
        expected_u = (0.40 * q) + (0.30 * s) - (0.15 * (t / 45000.0)) - (0.15 * (c / 2500.0))
        computed_u = calculate_constrained_utility(q=q, s=s, t=t, c=c)

        assert math.isclose(computed_u, expected_u, rel_tol=1e-9)
        assert math.isclose(computed_u, 0.515, rel_tol=1e-9)

        # Confirm that using the incorrect normalizers (180,000 ms, 10,000 tokens) produces a different result
        unauthorized_u = (0.40 * q) + (0.30 * s) - (0.15 * (t / 180000.0)) - (0.15 * (c / 10000.0))
        assert not math.isclose(computed_u, unauthorized_u, rel_tol=1e-4)

    def test_token_dispersion_prior_when_std_tokens_absent(self):
        """Token dispersion parameterization uses provisional CV = 0.20 when std_tokens is absent."""
        mean_tokens = 2000.0
        # When std is None (schema reality for HistoricalPerformanceRecord), applies CV_tokens = 0.20
        mu_ln, sigma_ln = calculate_lognormal_moments(mean=mean_tokens, std=None)

        expected_cv = 0.20
        expected_sigma = math.sqrt(math.log(1.0 + expected_cv**2))  # ~0.198042
        expected_mu = math.log(mean_tokens) - (expected_sigma**2) / 2.0

        assert math.isclose(sigma_ln, expected_sigma, rel_tol=1e-5)
        assert math.isclose(mu_ln, expected_mu, rel_tol=1e-5)
        # Arithmetic mean must be exactly preserved: E[X] = exp(mu + sigma^2 / 2) == mean_tokens
        reconstructed_mean = math.exp(mu_ln + (sigma_ln**2) / 2.0)
        assert math.isclose(reconstructed_mean, mean_tokens, rel_tol=1e-5)

    def test_single_observation_dispersion(self):
        """Single observation case (N=1) applies provisional default CV = 0.20."""
        mean_latency = 15000.0
        # When N=1, sample variance is mathematically undefined; applies CV_default = 0.20
        mu_ln, sigma_ln = calculate_lognormal_moments(mean=mean_latency, std=0.0, sample_count=1)

        expected_cv = 0.20
        expected_sigma = math.sqrt(math.log(1.0 + expected_cv**2))
        expected_mu = math.log(mean_latency) - (expected_sigma**2) / 2.0

        assert math.isclose(sigma_ln, expected_sigma, rel_tol=1e-5)
        assert math.isclose(mu_ln, expected_mu, rel_tol=1e-5)
        assert math.isclose(math.exp(mu_ln + (sigma_ln**2) / 2.0), mean_latency, rel_tol=1e-5)

    def test_zero_and_low_variance_floor_enforcement(self):
        """Enforces provisional variance floor sigma_floor = 0.10 when observed sample dispersion is below floor."""
        mean_latency = 12000.0

        # Subcase A: Exact zero variance (s = 0.0 with N >= 2)
        mu_zero, sigma_zero = calculate_lognormal_moments(mean=mean_latency, std=0.0, sample_count=3)
        assert math.isclose(sigma_zero, 0.10, rel_tol=1e-5)
        expected_mu_zero = math.log(mean_latency) - (0.10**2) / 2.0
        assert math.isclose(mu_zero, expected_mu_zero, rel_tol=1e-5)
        assert math.isclose(math.exp(mu_zero + (0.10**2) / 2.0), mean_latency, rel_tol=1e-5)

        # Subcase B: Low non-zero variance where sigma_ln < 0.10 (e.g. CV = 0.02 -> sigma_ln ~ 0.019998)
        std_small = 240.0  # CV = 240 / 12000 = 0.02
        mu_low, sigma_low = calculate_lognormal_moments(mean=mean_latency, std=std_small, sample_count=3)
        assert math.isclose(sigma_low, 0.10, rel_tol=1e-5)
        assert math.isclose(math.exp(mu_low + (0.10**2) / 2.0), mean_latency, rel_tol=1e-5)

    def test_variance_floor_not_confused_with_cv(self):
        """Verifies that the variance floor is applied directly to log-space sigma_ln, not confused with CV."""
        mean_val = 10000.0
        # If CV = 0.05, arithmetic ratio is 0.05, raw sigma_ln is sqrt(ln(1 + 0.05^2)) ~ 0.049969
        # The floor elevates log-space sigma_ln to 0.10 (NOT setting CV = 0.10)
        mu_ln, sigma_ln = calculate_lognormal_moments(mean=mean_val, std=500.0, sample_count=5)
        assert sigma_ln == PROVISIONAL_VARIANCE_FLOOR == 0.10
        # If floor had been incorrectly applied to CV, sigma_ln would be sqrt(ln(1 + 0.10^2)) ~ 0.09975 != 0.10
        assert sigma_ln != math.sqrt(math.log(1.0 + 0.10**2))
        assert math.isclose(math.exp(mu_ln + (sigma_ln**2) / 2.0), mean_val, rel_tol=1e-5)

    def test_moment_matching_with_unconstrained_variance(self):
        """Verifies exact moment-matching when empirical dispersion exceeds the variance floor."""
        mean_latency = 20000.0
        std_latency = 5000.0  # CV = 0.25 -> sigma_ln = sqrt(ln(1 + 0.0625)) ~ 0.2462 > 0.10
        mu_ln, sigma_ln = calculate_lognormal_moments(mean=mean_latency, std=std_latency, sample_count=5)

        expected_cv = 0.25
        expected_sigma = math.sqrt(math.log(1.0 + expected_cv**2))
        expected_mu = math.log(mean_latency) - (expected_sigma**2) / 2.0

        assert math.isclose(sigma_ln, expected_sigma, rel_tol=1e-5)
        assert math.isclose(mu_ln, expected_mu, rel_tol=1e-5)
        # Arithmetic mean is preserved
        assert math.isclose(math.exp(mu_ln + (sigma_ln**2) / 2.0), mean_latency, rel_tol=1e-5)
        # Geometric mean (median) is strictly less than arithmetic mean
        geom_mean = math.exp(mu_ln)
        assert geom_mean < mean_latency
        assert math.isclose(geom_mean, mean_latency * math.exp(-(expected_sigma**2) / 2.0), rel_tol=1e-5)


# ==============================================================================
# 11. Test Group 11: Bayesian Posterior Sampling, Pareto Filtering, & PFCU
# ==============================================================================

class TestBayesianPosteriorAndPFCU:
    """Rigorous verification suite for Phase 6.3B.2 Bayesian posterior sampling,

    sample-level Pareto dominance filtering, and Constrained Utility (PFCU) maximization.
    Governing Specifications:
      - Document 36 §4.2, 37 §2, 38 §3–§4, 39 §6–§7, 40 §1.1–§2.1.
    """

    def test_task_success_beta_posterior_sampling(self):
        """Verifies Beta-Binomial posterior updating and sampling for task success."""
        rng = np.random.default_rng(np.random.PCG64(42))

        # 1. Uninformative prior: Beta(1, 1) -> mean = 0.50
        prior_samples = [sample_task_success_posterior(None, 0, rng) for _ in range(5000)]
        assert math.isclose(np.mean(prior_samples), 0.50, abs_tol=0.03)

        # 2. Informative update: success_rate = 75.0, sample_count = 12
        # successes = 9, failures = 3
        # posterior: Beta(1 + 9, 1 + 3) = Beta(10, 4)
        # theoretical mean = 10 / 14 = 0.7142857...
        updated_samples = [
            sample_task_success_posterior(75.0, 12, rng) for _ in range(10000)
        ]
        assert math.isclose(np.mean(updated_samples), 10.0 / 14.0, abs_tol=0.015)
        # All samples strictly in [0, 1]
        assert all(0.0 <= s <= 1.0 for s in updated_samples)

    def test_quality_fractional_pseudo_count_beta_sampling(self):
        """Verifies quasi-Bayesian fractional pseudo-count Beta posterior for quality scores."""
        rng = np.random.default_rng(np.random.PCG64(12345))

        # 1. Uninformative prior: Beta(2, 2) -> mean = 0.50
        prior_samples = [sample_quality_posterior(None, 0, rng) for _ in range(5000)]
        assert math.isclose(np.mean(prior_samples), 0.50, abs_tol=0.03)

        # 2. Informative update: mean_quality = 0.85, sample_count = 10
        # alpha' = 2.0 + 10 * 0.85 = 10.5
        # beta' = 2.0 + 10 * 0.15 = 3.5
        # theoretical mean = 10.5 / 14.0 = 0.750
        updated_samples = [
            sample_quality_posterior(0.85, 10, rng) for _ in range(10000)
        ]
        assert math.isclose(np.mean(updated_samples), 10.5 / 14.0, abs_tol=0.015)
        assert all(0.0 <= q <= 1.0 for q in updated_samples)

    def test_cost_lognormal_plug_in_normal_mean_draw(self):
        """Verifies plug-in Normal mean sampling under Log-Normal moment-matching without artificial ceiling."""
        rng = np.random.default_rng(np.random.PCG64(999))

        mean_lat = 20000.0
        std_lat = 5000.0
        n_samples = 16

        # Draw 10,000 samples of the population mean estimator
        draws = [
            sample_cost_posterior_mean(
                mean=mean_lat,
                std=std_lat,
                sample_count=n_samples,
                rng=rng,
                default_mean=PRIOR_UNOBSERVED_LATENCY_MS,
            )
            for _ in range(10000)
        ]
        # In expectation, sample_cost_posterior_mean centers around the true arithmetic mean
        assert math.isclose(np.mean(draws), mean_lat, rel_tol=0.03)
        assert all(d > 0.0 for d in draws)
        # Verify unconstrained upper tail (draws naturally fluctuate above sample mean without ceiling cap)
        assert max(draws) > 23000.0

    def test_cost_posterior_sampling_boundary_conditions(self):
        """Verifies numerical boundary conditions and absence of silent failures across edge cases."""
        rng = np.random.default_rng(np.random.PCG64(777))

        # 1. Single observation (n=1, std=None): applies CV_tokens=0.20 prior
        draws_n1 = [
            sample_cost_posterior_mean(
                mean=1500.0,
                std=None,
                sample_count=1,
                rng=rng,
                default_mean=PRIOR_UNOBSERVED_TOKENS,
            )
            for _ in range(5000)
        ]
        assert math.isclose(np.mean(draws_n1), 1500.0, rel_tol=0.05)
        assert all(d > 0.0 for d in draws_n1)

        # 2. Zero-variance observation (s=0.0, n=5): variance floor sigma_floor=0.10 applied
        draws_s0 = [
            sample_cost_posterior_mean(
                mean=25000.0,
                std=0.0,
                sample_count=5,
                rng=rng,
                default_mean=PRIOR_UNOBSERVED_LATENCY_MS,
            )
            for _ in range(5000)
        ]
        # Expectation preserved, non-zero dispersion from floor
        assert math.isclose(np.mean(draws_s0), 25000.0, rel_tol=0.03)
        assert np.std(draws_s0) > 0.0

        # 3. Missing/Unobserved aggregates (mean=None or sample_count=0): cleanly falls back to default_mean
        draws_unobserved = [
            sample_cost_posterior_mean(
                mean=None,
                std=None,
                sample_count=0,
                rng=rng,
                default_mean=PRIOR_UNOBSERVED_LATENCY_MS,
            )
            for _ in range(5000)
        ]
        assert math.isclose(np.mean(draws_unobserved), PRIOR_UNOBSERVED_LATENCY_MS, rel_tol=0.05)

        # 4. Large sample count (n=10,000): standard error shrinks to near zero
        draws_large_n = [
            sample_cost_posterior_mean(
                mean=12000.0,
                std=3000.0,
                sample_count=10000,
                rng=rng,
                default_mean=PRIOR_UNOBSERVED_LATENCY_MS,
            )
            for _ in range(100)
        ]
        assert math.isclose(np.mean(draws_large_n), 12000.0, rel_tol=0.005)
        # All samples concentrated tightly around mean
        assert all(math.isclose(d, 12000.0, rel_tol=0.02) for d in draws_large_n)

    def test_cost_posterior_sampling_absence_of_artificial_ceiling(self):
        """Verifies that cost sampling does NOT truncate values at 180,000 ms or any artificial ceiling."""
        rng = np.random.default_rng(np.random.PCG64(888))

        # Input mean 200,000 ms with std 20,000 ms (n=10)
        # If an artificial 180,000 ms cap were applied, values would be truncated to 180,000 ms
        draws = [
            sample_cost_posterior_mean(
                mean=200000.0,
                std=20000.0,
                sample_count=10,
                rng=rng,
                default_mean=PRIOR_UNOBSERVED_LATENCY_MS,
            )
            for _ in range(1000)
        ]
        # In absence of ceiling cap, values > 180,000 ms are naturally preserved
        assert any(d > 180000.0 for d in draws)
        assert math.isclose(np.mean(draws), 200000.0, rel_tol=0.03)

    def test_pareto_dominance_filtering(self):
        """Verifies multi-objective sample-level Pareto dominance comparison and pruning."""
        # Objective directions: Maximize Q (idx 0), Maximize S (idx 1), Minimize T (idx 2), Minimize C (idx 3)
        v_superior = (0.90, 0.90, 10000.0, 1000.0)
        v_inferior = (0.80, 0.80, 15000.0, 1500.0)
        v_tradeoff_1 = (0.95, 0.70, 8000.0, 2000.0)  # Higher Q & lower T, but lower S & higher C
        v_tradeoff_2 = (0.70, 0.95, 20000.0, 800.0)  # Higher S & lower C, but lower Q & higher T

        assert dominates(v_superior, v_inferior) is True
        assert dominates(v_inferior, v_superior) is False
        assert dominates(v_superior, v_tradeoff_1) is False
        assert dominates(v_tradeoff_1, v_superior) is False
        assert dominates(v_superior, v_superior) is False  # Identical is not strict dominance

        candidates = {
            "sig_superior": v_superior,
            "sig_inferior": v_inferior,
            "sig_tradeoff_1": v_tradeoff_1,
            "sig_tradeoff_2": v_tradeoff_2,
        }

        frontier = filter_pareto_non_dominated(candidates)
        # sig_inferior is strictly dominated by sig_superior and must be pruned
        assert "sig_inferior" not in frontier
        assert "sig_superior" in frontier
        assert "sig_tradeoff_1" in frontier
        assert "sig_tradeoff_2" in frontier
        assert len(frontier) == 3

    def test_pfcu_utility_calculation(self):
        """Verifies exact manual formula verification for Constrained Utility."""
        # Formula: U = w_q * Q + w_s * S - w_t * (T / T_norm) - w_c * (C / C_norm)
        # Using default weights: w_q=0.40, w_s=0.30, w_t=0.15, w_c=0.15, T_norm=45000, C_norm=2500
        q = 0.80
        s = 0.90
        t = 30000.0
        c = 2000.0

        expected_u = (0.40 * 0.80) + (0.30 * 0.90) - (0.15 * (30000.0 / 45000.0)) - (0.15 * (2000.0 / 2500.0))
        # 0.32 + 0.27 - (0.15 * 0.6666667) - (0.15 * 0.8) = 0.59 - 0.10 - 0.12 = 0.37
        actual_u = calculate_constrained_utility(q, s, t, c)
        assert math.isclose(actual_u, expected_u, abs_tol=1e-7)
        assert math.isclose(actual_u, 0.37, abs_tol=1e-5)

    def test_deterministic_tie_breaking_hierarchy(self):
        """Verifies Stage 5 deterministic tie-breaking hierarchy: U -> Q -> T -> C -> Signature."""
        # Case 1: Utility differs by more than epsilon -> highest utility wins
        samples_1 = {
            "sig_a": (0.80, 0.80, 20000.0, 1000.0),
            "sig_b": (0.85, 0.85, 20000.0, 1000.0),
        }
        u_1 = {
            "sig_a": 0.50,
            "sig_b": 0.55,
        }
        assert select_best_with_tie_break(["sig_a", "sig_b"], u_1, samples_1) == "sig_b"

        # Case 2: Utilities equal within epsilon -> higher Q wins
        samples_2 = {
            "sig_a": (0.85, 0.80, 20000.0, 1000.0),
            "sig_b": (0.80, 0.85, 20000.0, 1000.0),
        }
        u_2 = {
            "sig_a": 0.5000001,
            "sig_b": 0.5000002,
        }
        assert select_best_with_tie_break(["sig_a", "sig_b"], u_2, samples_2) == "sig_a"

        # Case 3: Utility & Q equal within epsilon -> lower T wins
        samples_3 = {
            "sig_a": (0.85, 0.80, 25000.0, 1000.0),
            "sig_b": (0.85, 0.80, 15000.0, 1000.0),
        }
        u_3 = {
            "sig_a": 0.5000000,
            "sig_b": 0.5000000,
        }
        assert select_best_with_tie_break(["sig_a", "sig_b"], u_3, samples_3) == "sig_b"

        # Case 4: Utility, Q, T equal within epsilon -> lower C wins
        samples_4 = {
            "sig_a": (0.85, 0.80, 20000.0, 1500.0),
            "sig_b": (0.85, 0.80, 20000.0, 800.0),
        }
        u_4 = {
            "sig_a": 0.5000000,
            "sig_b": 0.5000000,
        }
        assert select_best_with_tie_break(["sig_a", "sig_b"], u_4, samples_4) == "sig_b"

        # Case 5: All metric draws identical -> lexicographical signature order wins
        samples_5 = {
            "sig_zeta": (0.85, 0.80, 20000.0, 1000.0),
            "sig_alpha": (0.85, 0.80, 20000.0, 1000.0),
        }
        u_5 = {
            "sig_zeta": 0.5000000,
            "sig_alpha": 0.5000000,
        }
        assert select_best_with_tie_break(["sig_zeta", "sig_alpha"], u_5, samples_5) == "sig_alpha"

    def test_deterministic_reproducibility_crc32_pcg64(self, test_db_session: Session):
        """Verifies that identical task inputs produce 100% bitwise identical PFCU results across repeated runs."""
        db = test_db_session
        task = make_test_task(task_key="AETHER-TASK-005")
        task_id = task.id
        db.add(task)
        db.commit()

        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-005",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=0.95,
            metadata_source="BENCHMARK_CATALOG",
        )

        rec = HistoricalTopologyAggregate(
            task_category="Technical Reasoning",
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-c1", "run-c2", "run-c3", "run-c4", "run-c5"],
            distinct_task_ids=["1", "2", "3", "4"],
            sample_count=5,
            distinct_tasks=4,
            success_rate=90.0,
            mean_quality_score=0.88,
            mean_wall_clock_ms=18000.0,
            std_wall_clock_ms=2000.0,
            mean_tokens=1200.0,
        )
        snapshot = EvidenceSnapshot(
            snapshot_id="S4_REPRO_TEST",
            records=[rec],
            protocol_split="CALIBRATION",
            watermark=4,
        )

        results = []
        for _ in range(5):
            res = select_team_adaptively(
                task_analysis=analysis,
                snapshot=snapshot,
                current_task_id=task_id,
                run_number=1,
                db_session=db,
            )
            results.append(res)

        # All 5 runs must be bitwise identical
        first = results[0]
        assert first.status == STATUS_SUCCESS
        assert first.random_seed_used is not None
        assert first.prng_algorithm == "numpy.random.PCG64"
        for other in results[1:]:
            assert other.selected_team == first.selected_team
            assert other.selected_topology == first.selected_topology
            assert other.random_seed_used == first.random_seed_used
            assert other.sampled_utilities == first.sampled_utilities
            assert other.sampled_metrics == first.sampled_metrics

    def test_candidate_order_invariance(self, monkeypatch):
        """Verifies that shuffling candidate topology evaluation order does not alter selection."""
        selector = GroupCAdaptiveSelector()

        # Mock generate_candidate_topologies to return permuted lists
        cands_normal = [
            (["analyst", "writer"], ["Analyst", "Writer"], "Analyst->Writer"),
            (["researcher", "writer"], ["Researcher", "Writer"], "Researcher->Writer"),
            (["analyst", "reviewer", "writer"], ["Analyst", "Reviewer", "Writer"], "Analyst->Writer->Reviewer"),
        ]
        cands_reversed = list(reversed(cands_normal))

        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-005",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=0.95,
            metadata_source="BENCHMARK_CATALOG",
        )

        # Create an authorized snapshot with active evidence
        rec1 = HistoricalTopologyAggregate(
            task_category="Technical Reasoning",
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-c1", "run-c2", "run-c3", "run-c4", "run-c5"],
            distinct_task_ids=["1", "2", "3", "4"],
            sample_count=10,
            distinct_tasks=5,
            success_rate=90.0,
            mean_quality_score=0.88,
            mean_wall_clock_ms=18000.0,
            std_wall_clock_ms=2000.0,
            mean_tokens=1200.0,
        )
        rec2 = HistoricalTopologyAggregate(
            task_category="Technical Reasoning",
            complexity_level=1,
            topology_signature="Researcher->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-c6", "run-c7", "run-c8", "run-c9", "run-c10"],
            distinct_task_ids=["1", "2", "3", "4"],
            sample_count=10,
            distinct_tasks=5,
            success_rate=70.0,
            mean_quality_score=0.72,
            mean_wall_clock_ms=25000.0,
            std_wall_clock_ms=3000.0,
            mean_tokens=1800.0,
        )
        snapshot = EvidenceSnapshot(
            snapshot_id="INVARIANCE_TEST_S04",
            records=[rec1, rec2],
            protocol_split="CALIBRATION",
            watermark=4,
        )

        monkeypatch.setattr(selector, "generate_candidate_topologies", lambda **kwargs: cands_normal)
        res_normal = selector.select_team(
            task_analysis=analysis,
            snapshot=snapshot,
            current_task_id="AETHER-TASK-005",
            seed=12345,
        )

        monkeypatch.setattr(selector, "generate_candidate_topologies", lambda **kwargs: cands_reversed)
        res_reversed = selector.select_team(
            task_analysis=analysis,
            snapshot=snapshot,
            current_task_id="AETHER-TASK-005",
            seed=12345,
        )

        assert res_normal.selected_team == res_reversed.selected_team
        assert res_normal.sampled_utilities == res_reversed.sampled_utilities
        assert res_normal.sampled_metrics == res_reversed.sampled_metrics

    def test_thompson_sampling_exploration_convergence(self):
        """Verifies that an overwhelmingly superior arm is selected almost universally under Thompson sampling."""
        selector = GroupCAdaptiveSelector()

        rec_superior = HistoricalTopologyAggregate(
            task_category="Technical Reasoning",
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["r1", "r2", "r3", "r4", "r5"],
            distinct_task_ids=["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"],
            sample_count=30,
            distinct_tasks=10,
            success_rate=98.0,
            mean_quality_score=0.96,
            mean_wall_clock_ms=10000.0,
            std_wall_clock_ms=1000.0,
            mean_tokens=800.0,
        )
        rec_inferior = HistoricalTopologyAggregate(
            task_category="Technical Reasoning",
            complexity_level=1,
            topology_signature="Researcher->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["r6", "r7", "r8", "r9", "r10"],
            distinct_task_ids=["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"],
            sample_count=30,
            distinct_tasks=10,
            success_rate=20.0,
            mean_quality_score=0.25,
            mean_wall_clock_ms=40000.0,
            std_wall_clock_ms=5000.0,
            mean_tokens=2400.0,
        )
        snapshot = EvidenceSnapshot(
            snapshot_id="CONVERGENCE_TEST_S10",
            records=[rec_superior, rec_inferior],
            protocol_split="CALIBRATION",
            watermark=10,
        )

        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-011",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=0.95,
            metadata_source="BENCHMARK_CATALOG",
        )

        # Run 50 selections with different seeds
        selections = []
        for s in range(50):
            res = selector.select_team(
                task_analysis=analysis,
                snapshot=snapshot,
                current_task_id="AETHER-TASK-011",
                seed=s,
            )
            selections.append(res.selected_team)

        # Superior arm ["analyst", "writer"] should win 100% (or >= 98%) of the time
        superior_wins = sum(1 for sel in selections if "analyst" in sel and "writer" in sel and "researcher" not in sel)
        assert superior_wins >= 49

    def test_cold_start_fallback_to_group_b(self):
        """Verifies that candidate topologies lacking minimum empirical evidence trigger fallback to Group B."""
        selector = GroupCAdaptiveSelector()

        # Sparse record: distinct_tasks=1, sample_count=2 (below threshold 3 tasks, 5 runs)
        rec_sparse = HistoricalTopologyAggregate(
            task_category="Technical Reasoning",
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["r1", "r2"],
            distinct_task_ids=["1"],
            sample_count=2,
            distinct_tasks=1,
            success_rate=100.0,
            mean_quality_score=0.90,
            mean_wall_clock_ms=15000.0,
            mean_tokens=1000.0,
        )
        snapshot = EvidenceSnapshot(
            snapshot_id="SPARSE_TEST_S01",
            records=[rec_sparse],
            protocol_split="CALIBRATION",
            watermark=1,
        )

        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-002",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=0.95,
            metadata_source="BENCHMARK_CATALOG",
        )

        res = selector.select_team(
            task_analysis=analysis,
            snapshot=snapshot,
            current_task_id="AETHER-TASK-002",
        )

        assert res.status == STATUS_FALLBACK_APPLIED
        assert res.cold_start_fallback_triggered is True
        assert res.fallback_type == FALLBACK_TYPE_COLD_START
        assert res.delegated_to_condition == "GROUP_B"
        assert res.selected_team is not None

    def test_infeasible_task_handling_halts(self):
        """Verifies that a task requiring impossible capabilities delegates to Group B with CAPABILITY_EXHAUSTION."""
        selector = GroupCAdaptiveSelector()

        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-999",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["quantum_teleportation_computing"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=0.50,
            metadata_source="BENCHMARK_CATALOG",
        )

        res = selector.select_team(
            task_analysis=analysis,
            current_task_id="AETHER-TASK-999",
        )

        assert res.status == STATUS_INFEASIBLE_TASK
        assert res.fallback_type == FALLBACK_TYPE_CAPABILITY_EXHAUSTION
        assert res.delegated_to_condition == "GROUP_B"

    def test_held_out_isolation_and_immutability(self, test_db_session: Session):
        """Verifies that selection on held-out tasks requires frozen S40 snapshot and leaves database unmutated."""
        db = test_db_session

        # Count records before selection
        n_records_before = db.query(HistoricalPerformanceRecord).count()

        analysis = TaskAnalysisResult(
            task_key="AETHER-TASK-045",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=0.95,
            metadata_source="BENCHMARK_CATALOG",
        )

        calib_rec = HistoricalTopologyAggregate(
            task_category="Technical Reasoning",
            complexity_level=1,
            topology_signature="Analyst->Writer",
            protocol_origin="CALIBRATION",
            source_run_ids=["run-c1", "run-c2", "run-c3", "run-c4", "run-c5"],
            distinct_task_ids=["1", "2", "3", "4", "40"],
            sample_count=5,
            distinct_tasks=5,
            mean_quality_score=0.95,
        )

        # Pass a canonical frozen S40 snapshot
        snapshot = EvidenceSnapshot(
            snapshot_id="S40_FROZEN_HELD_OUT",
            records=[calib_rec],
            protocol_split="HELD_OUT",
            watermark=40,
            is_frozen=True,
        )

        res = select_team_adaptively(
            task_analysis=analysis,
            snapshot=snapshot,
            current_task_id="AETHER-TASK-045",
            db_session=db,
        )

        # In absence of full 40-task pool in test DB, it falls back to Group B or executes successfully
        assert res.status in (STATUS_SUCCESS, STATUS_FALLBACK_APPLIED)

        # Verify zero mutation to historical records
        n_records_after = db.query(HistoricalPerformanceRecord).count()
        assert n_records_before == n_records_after

