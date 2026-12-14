"""AETHER Phase 6.1 Tests: Agent Capability Registry and Task Analyzer.

Verifies:
1. Agent Capability Registry completeness, stable IDs, contracts, and capability validation.
2. Deterministic Task Analyzer benchmark precedence, custom task analysis, ambiguity tracking,
   and zero historical memory access.
3. Concurrency safety of the 3-repetition limit under concurrent requests.
"""

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from backend.main import app
from backend.models import (
    ExperimentBatch,
    ExperimentalCondition,
    ExperimentalRun,
    Task,
    TaskEvaluationAggregate,
)
from backend.routing.registry import (
    AGENT_RESEARCHER,
    AGENT_ANALYST,
    AGENT_WRITER,
    AGENT_REVIEWER,
    BENCHMARK_DOMAINS,
    CANONICAL_AGENT_IDS,
    AgentCapabilityRegistry,
    default_registry,
)
from backend.routing.schemas import AgentCapabilityProfile, TaskAnalysisResult
from backend.routing.task_analyzer import (
    DOMAIN_TECHNICAL_REASONING,
    DOMAIN_SYNTHESIS_SUMMARIZATION,
    DOMAIN_STRUCTURED_EXTRACTION,
    DOMAIN_ANALYSIS_CRITIQUE,
    DOMAIN_GENERAL,
    TaskAnalyzer,
)


# ==============================================================================
# Suite 1: Agent Capability Registry Tests
# ==============================================================================

class TestAgentCapabilityRegistry:
    """Verifies registry completeness, stable IDs, capability contracts, and invariants."""

    def test_registry_completeness(self):
        """All four approved core agents must be registered."""
        agents = default_registry.get_all_agents()
        assert len(agents) == 4
        registered_ids = {a.agent_id for a in agents}
        assert registered_ids == CANONICAL_AGENT_IDS

    def test_stable_agent_identifiers(self):
        """Agent IDs must be stable, case-insensitive, and map to correct display names."""
        researcher = default_registry.get_agent("researcher")
        assert researcher is not None
        assert researcher.agent_id == AGENT_RESEARCHER
        assert researcher.display_name == "Researcher"

        # Case-insensitivity check
        assert default_registry.get_agent("ANALYST") is not None
        assert default_registry.get_agent("Writer") is not None
        assert default_registry.get_agent("reviewer") is not None

        # Unknown agent returns None
        assert default_registry.get_agent("unknown_agent") is None

    def test_valid_domain_and_complexity_declarations(self):
        """Agents must declare support for all 4 benchmark domains and complexity tiers 1-3."""
        for agent in default_registry.get_all_agents():
            for domain in BENCHMARK_DOMAINS:
                assert domain in agent.supported_domains, f"{agent.agent_id} missing domain {domain}"
            assert agent.supported_complexities == [1, 2, 3]

    def test_input_and_output_contracts_defined(self):
        """Input requirements and output contracts must be explicitly specified."""
        for agent in default_registry.get_all_agents():
            assert len(agent.input_requirements) > 0, f"{agent.agent_id} has empty inputs"
            assert isinstance(agent.output_contract, dict)
            assert "required" in agent.output_contract
            assert len(agent.capabilities) > 0

    def test_token_weights_sum_to_one(self):
        """Token consumption weights must be grounded in evidence and sum to 1.0."""
        agents = default_registry.get_all_agents()
        total_weight = sum(a.token_weight for a in agents if a.token_weight is not None)
        assert abs(total_weight - 1.0) < 1e-4

    def test_capability_validation_and_unsupported_rejection(self):
        """Capability validator must return True for valid capabilities and False otherwise."""
        assert default_registry.validate_capabilities("researcher", ["fact_extraction"]) is True
        assert default_registry.validate_capabilities("analyst", ["deductive_reasoning"]) is True
        assert default_registry.validate_capabilities("writer", ["technical_writing"]) is True
        assert default_registry.validate_capabilities("reviewer", ["rubric_evaluation"]) is True

        # Unsupported capability returns False
        assert default_registry.validate_capabilities("researcher", ["quantum_teleportation"]) is False

        # Unregistered agent raises KeyError
        with pytest.raises(KeyError):
            default_registry.validate_capabilities("non_existent_agent", ["fact_extraction"])

    def test_agent_compatibility_check(self):
        """Sequential compatibility check verifies directed interaction validity."""
        # Canonical baseline sequential order
        ok, reasons = default_registry.check_compatibility(["researcher", "analyst", "writer", "reviewer"])
        assert ok is True
        assert len(reasons) == 0

        # Incompatible order: Reviewer directly to Researcher
        ok, reasons = default_registry.check_compatibility(["reviewer", "researcher"])
        assert ok is False
        assert len(reasons) > 0

        # Team with unregistered agent
        ok, reasons = default_registry.check_compatibility(["researcher", "ghost_agent"])
        assert ok is False

    def test_registry_contains_no_historical_or_outcome_data(self):
        """Registry profiles must not contain historical success rates or benchmark outcomes."""
        for agent in default_registry.get_all_agents():
            dump = agent.model_dump()
            assert "success_rate" not in dump
            assert "historical_score" not in dump
            assert "empirical_latency" not in dump
            assert "win_rate" not in dump


# ==============================================================================
# Suite 2: Deterministic Task Analyzer Tests
# ==============================================================================

class TestDeterministicTaskAnalyzer:
    """Verifies deterministic classification, benchmark precedence, and ambiguity handling."""

    @pytest.fixture
    def analyzer(self):
        return TaskAnalyzer()

    def test_benchmark_metadata_precedence(self, analyzer):
        """Registered benchmark tasks must yield authoritative metadata with confidence 1.0."""
        # Task 001 from benchmark catalog
        result = analyzer.analyze_task(
            task_prompt="Ignored prompt text because registered task metadata takes precedence",
            task_key="AETHER-TASK-001",
        )
        assert result.confidence == 1.0
        assert result.metadata_source == "BENCHMARK_CATALOG"
        assert result.domain == DOMAIN_TECHNICAL_REASONING
        assert result.complexity_level == 1
        assert len(result.ambiguities) == 0
        assert "required_sections" in result.deterministic_constraints
        assert result.expected_output_type == "MARKDOWN_DOCUMENT"

    def test_custom_task_technical_reasoning(self, analyzer):
        """Technical reasoning prompt is deterministically classified with clear confidence."""
        prompt = (
            "Analyze the bitwise binary representation of two's complement 16-bit integers. "
            "Compute the hexadecimal arithmetic overflow and prove the state machine invariants "
            "using formal mathematical proofs."
        )
        constraints = {"required_sections": ["### Proof", "### Arithmetic"]}
        result = analyzer.analyze_task(task_prompt=prompt, deterministic_constraints=constraints)

        assert result.domain == DOMAIN_TECHNICAL_REASONING
        assert result.metadata_source == "DETERMINISTIC_INFERENCE"
        assert result.confidence >= 0.70
        assert "deductive_reasoning" in result.required_capabilities

    def test_custom_task_structured_extraction(self, analyzer):
        """Extraction prompt is deterministically classified as Structured Extraction."""
        prompt = (
            "Parse the unstructured input log and extract all fields into a delimited CSV table. "
            "Ensure regex pattern matches the timestamp, IP address, and JSON payload."
        )
        result = analyzer.analyze_task(task_prompt=prompt)
        assert result.domain == DOMAIN_STRUCTURED_EXTRACTION
        assert result.expected_output_type in ("TABULAR_DATA", "JSON_OBJECT")
        assert "fact_extraction" in result.required_capabilities

    def test_custom_task_synthesis_summarization(self, analyzer):
        """Summarization prompt is deterministically classified as Synthesis & Summarization."""
        prompt = (
            "Synthesize the provided meeting transcript into an executive summary and brief overview. "
            "Consolidate key takeaways and distill core findings."
        )
        result = analyzer.analyze_task(task_prompt=prompt)
        assert result.domain == DOMAIN_SYNTHESIS_SUMMARIZATION
        assert "context_synthesis" in result.required_capabilities

    def test_custom_task_analysis_critique(self, analyzer):
        """Critique prompt is deterministically classified as Analysis & Critique."""
        prompt = (
            "Critique the methodology of this study. Evaluate architectural trade-offs, identify "
            "cognitive biases and logical fallacies, and assess the empirical validity of findings."
        )
        result = analyzer.analyze_task(task_prompt=prompt)
        assert result.domain == DOMAIN_ANALYSIS_CRITIQUE
        assert "implication_analysis" in result.required_capabilities
        assert "tradeoff_evaluation" in result.required_capabilities

    def test_ambiguous_custom_task_handling(self, analyzer):
        """Conflicting or zero keyword signals must produce explicit ambiguity notes and reduced confidence."""
        # Ambiguous prompt mixing technical math with methodology critique equally
        ambiguous_prompt = "Evaluate the trade-off and methodology fallacy while computing the bitwise algorithm proof."
        result = analyzer.analyze_task(task_prompt=ambiguous_prompt)

        assert len(result.ambiguities) > 0
        assert result.confidence <= 0.80
        # Check that ambiguity note explains the situation
        assert any("Conflicting" in a or "Weak" in a for a in result.ambiguities)

    def test_missing_constraints_and_vague_prompt(self, analyzer):
        """Tasks with empty constraints or very short text must flag ambiguity and reduce confidence."""
        vague_prompt = "Help me."
        result = analyzer.analyze_task(task_prompt=vague_prompt)

        assert result.confidence <= 0.50
        assert any("short" in a.lower() for a in result.ambiguities)
        assert any("constraints" in a.lower() for a in result.ambiguities)

    def test_no_historical_memory_access_during_analysis(self, analyzer):
        """Task analysis must execute purely in-memory without accessing historical performance tables."""
        with patch("backend.evaluation.historical_worker.process_run_for_historical_store") as mock_hw:
            result = analyzer.analyze_task(
                task_prompt="Compute the binary XOR algorithm",
                task_key="AETHER-TASK-001",
            )
            assert result.confidence == 1.0
            mock_hw.assert_not_called()


# ==============================================================================
# Suite 3: Concurrency Safety and 3-Repetition Ceiling Tests
# ==============================================================================

class TestConcurrencyRepetitionCeiling:
    """Verifies that the 3-repetition limit per task-condition cell is strictly enforced under concurrency."""

    @pytest.fixture
    def setup_task_and_batch(self, test_db_session: Session):
        """Prepare registered benchmark task, condition, and batch in test database."""
        # 1. Condition
        cond = test_db_session.query(ExperimentalCondition).filter_by(id="GROUP_A").first()
        if not cond:
            cond = ExperimentalCondition(
                id="GROUP_A",
                name="Group A: Fixed Baseline",
                selection_policy="FIXED_PIPELINE",
                historical_memory_enabled=False,
            )
            test_db_session.add(cond)

        # 2. Benchmark Task
        task_id = uuid.uuid4()
        task = Task(
            id=task_id,
            task_key=f"AETHER-CONCUR-TASK-{uuid.uuid4().hex[:6]}",
            title="Concurrency Verification Task",
            prompt="Analyze the algorithmic concurrency safety invariants under high race conditions.",
            category="Technical Reasoning",
            complexity_level=1,
            protocol_split="CALIBRATION",
            deterministic_constraints={"max_words": 500},
        )
        test_db_session.add(task)

        # 3. Batch
        batch_id = uuid.uuid4()
        batch = ExperimentBatch(
            id=batch_id,
            name="Concurrency Test Batch",
            status="OPEN",
            audit_metadata={"condition_id": "GROUP_A"},
        )
        test_db_session.add(batch)
        test_db_session.commit()

        return task, batch

    def test_three_repetition_limit_safe_under_concurrent_requests(
        self,
        test_client: TestClient,
        test_db_session: Session,
        setup_task_and_batch,
    ):
        """Simulate concurrent execution requests; verify exactly 3 runs complete and 4th is rejected."""
        task, batch = setup_task_and_batch

        # Mock BaselineWorkflow.run to return fast mock results without invoking Ollama
        mock_output = {
            "node_traces": [
                {
                    "agent_name": "Writer",
                    "execution_order": 1,
                    "prompt_tokens": 50,
                    "completion_tokens": 50,
                    "latency_ms": 100,
                    "status": "COMPLETED",
                }
            ],
            "writer_output": {"content": "Concurrent safe output.", "key_takeaways": []},
            "reviewer_output": {
                "passed": True,
                "rubric_assessment": {
                    "correctness_score": 1.0,
                    "completeness_score": 1.0,
                    "coherence_score": 1.0,
                    "compliance_score": 1.0,
                },
            },
            "final_output": "Concurrent safe output.",
            "status": "COMPLETED",
            "error_message": None,
        }

        # First, pre-populate 3 completed runs
        for run_num in [1, 2, 3]:
            r = ExperimentalRun(
                task_id=task.id,
                condition_id="GROUP_A",
                batch_id=batch.id,
                run_number=run_num,
                status="COMPLETED",
                model_id="qwen2.5:7b",
                model_quantization="Q4_K_M",
                context_window=4096,
                temperature=0.2,
                started_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
            )
            test_db_session.add(r)
        test_db_session.commit()

        # Now launch 4 concurrent execution requests targeting the already full cell
        payload = {
            "task_key": task.task_key,
            "condition_id": "GROUP_A",
            "batch_id": str(batch.id),
            "execution_mode": "CONTROLLED",
            "evaluator_type": "AUTOMATED",
        }

        responses = []
        with patch("backend.routes.tasks.BaselineWorkflow.run", return_value=mock_output):
            def send_request():
                return test_client.post("/api/tasks/execute", json=payload)

            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = [executor.submit(send_request) for _ in range(4)]
                for f in as_completed(futures):
                    responses.append(f.result())

        # Assert all concurrent requests were rejected with HTTP 409 Conflict
        for resp in responses:
            assert resp.status_code == 409
            assert "completed all 3 scheduled repetitions" in resp.json()["detail"] or "exceeded the maximum 3 repetitions" in resp.json()["detail"]

        # Assert database record count remains strictly 3 (NO 4th run created!)
        db_runs = (
            test_db_session.query(ExperimentalRun)
            .filter_by(task_id=task.id, condition_id="GROUP_A")
            .all()
        )
        assert len(db_runs) == 3
        run_numbers = [r.run_number for r in db_runs]
        assert sorted(run_numbers) == [1, 2, 3]

    def test_multi_session_concurrency_blocks_duplicate_or_excess_runs(
        self,
        test_db_engine: Engine,
    ):
        """Two independent database sessions racing to allocate run_number cannot duplicate or exceed R=3."""
        with Session(bind=test_db_engine) as init_session:
            # Seed condition if not exists
            if not init_session.get(ExperimentalCondition, "GROUP_A"):
                init_session.add(
                    ExperimentalCondition(
                        id="GROUP_A",
                        name="Group A: Fixed Baseline",
                        selection_policy="FIXED_PIPELINE",
                        historical_memory_enabled=False,
                    )
                )

            task = Task(
                id=uuid.uuid4(),
                task_key=f"AETHER-CONCUR-DB-{uuid.uuid4().hex[:6]}",
                title="Multi-Session Concurrency Task",
                prompt="Benchmark concurrency safety at database transaction level.",
                category="Technical Reasoning",
                complexity_level=1,
                protocol_split="CALIBRATION",
                deterministic_constraints={},
            )
            init_session.add(task)

            # Pre-populate 2 completed runs (run 1 and run 2)
            for r_num in [1, 2]:
                r = ExperimentalRun(
                    task_id=task.id,
                    condition_id="GROUP_A",
                    run_number=r_num,
                    status="COMPLETED",
                    model_id="qwen2.5:7b",
                    model_quantization="Q4_K_M",
                    context_window=4096,
                    temperature=0.2,
                    started_at=datetime.now(timezone.utc),
                    completed_at=datetime.now(timezone.utc),
                )
                init_session.add(r)
            init_session.commit()
            task_id = task.id

        barrier = threading.Barrier(2)
        results = []

        def attempt_insert_third_run():
            with Session(bind=test_db_engine) as sess:
                try:
                    barrier.wait(timeout=5)
                    # Check current count
                    current_count = (
                        sess.query(ExperimentalRun)
                        .filter_by(task_id=task_id, condition_id="GROUP_A")
                        .count()
                    )
                    next_run_number = current_count + 1
                    if next_run_number > 3:
                        results.append(("REJECTED_EXCEEDS_CEILING", next_run_number))
                        return

                    new_run = ExperimentalRun(
                        task_id=task_id,
                        condition_id="GROUP_A",
                        run_number=next_run_number,
                        status="COMPLETED",
                        model_id="qwen2.5:7b",
                        model_quantization="Q4_K_M",
                        context_window=4096,
                        temperature=0.2,
                        started_at=datetime.now(timezone.utc),
                        completed_at=datetime.now(timezone.utc),
                    )
                    sess.add(new_run)
                    sess.commit()
                    results.append(("SUCCESS", next_run_number))
                except Exception as exc:
                    sess.rollback()
                    results.append(("INTEGRITY_CONFLICT", str(exc)))

        # Launch two concurrent threads racing to take the final remaining slot (run 3)
        t1 = threading.Thread(target=attempt_insert_third_run)
        t2 = threading.Thread(target=attempt_insert_third_run)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        # Exactly one session should succeed (or if both read count=2, one succeeds and one gets INTEGRITY_CONFLICT)
        success_count = sum(1 for status, _ in results if status == "SUCCESS")
        conflict_count = sum(1 for status, _ in results if status in ("INTEGRITY_CONFLICT", "REJECTED_EXCEEDS_CEILING"))

        assert success_count == 1
        assert conflict_count == 1

        # Verify in DB that exactly 3 runs exist
        with Session(bind=test_db_engine) as verify_session:
            final_runs = (
                verify_session.query(ExperimentalRun)
                .filter_by(task_id=task_id, condition_id="GROUP_A")
                .all()
            )
            assert len(final_runs) == 3
            assert sorted(r.run_number for r in final_runs) == [1, 2, 3]

            # Cleanup
            verify_session.query(ExperimentalRun).filter_by(task_id=task_id).delete()
            verify_session.query(Task).filter_by(id=task_id).delete()
            verify_session.commit()
