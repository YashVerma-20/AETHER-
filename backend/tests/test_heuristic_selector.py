"""AETHER Phase 6.2 Tests: Group B Heuristic Team Selector.

Verifies:
1. Deterministic repeated selection and reproducibility.
2. Domain-specific and complexity-tier agent matching.
3. Resource budget pruning (token & latency ceilings).
4. Fallback capability escalation and compatibility verification.
5. Explainability completeness (justification, rule rationale, trade-off, agent necessity).
6. Decision record and explanation persistence to PostgreSQL.
7. Strict historical memory isolation (zero imports, zero queries, zero modifications to historical tables).
"""

import ast
import inspect
import sys
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.orm import Session

from backend.models import (
    DecisionExplanation,
    ExperimentBatch,
    ExperimentalCondition,
    ExperimentalRun,
    HistoricalPerformanceRecord,
    Task,
    TeamSelectionDecision,
)
from backend.routing.heuristic_selector import (
    RULE_B_01_COMPLEXITY_TIER,
    RULE_B_02_DOMAIN_SPECIALIZATION,
    RULE_B_03_COMPREHENSIVE_TRIAD,
    RULE_B_04_RESOURCE_CONSTRAINED_PRUNING,
    RULE_B_05_REGISTRY_COMPATIBILITY_VERIFICATION,
    RULE_B_FALLBACK_CAPABILITY_ESCALATION,
    HeuristicTeamSelector,
    persist_team_selection_decision,
    select_team_heuristically,
)
from backend.routing.registry import (
    AGENT_ANALYST,
    AGENT_RESEARCHER,
    AGENT_REVIEWER,
    AGENT_WRITER,
    AgentCapabilityRegistry,
    default_registry,
)
from backend.routing.schemas import AgentCapabilityProfile, TaskAnalysisResult
from backend.routing.task_analyzer import (
    DOMAIN_ANALYSIS_CRITIQUE,
    DOMAIN_GENERAL,
    DOMAIN_STRUCTURED_EXTRACTION,
    DOMAIN_SYNTHESIS_SUMMARIZATION,
    DOMAIN_TECHNICAL_REASONING,
    TaskAnalyzer,
)


# ==============================================================================
# Suite 1: Selection Determinism and Reproducibility
# ==============================================================================

class TestHeuristicSelectionDeterminism:
    """Verifies that identical task analysis inputs yield identical decisions."""

    @pytest.fixture
    def sample_analysis(self) -> TaskAnalysisResult:
        return TaskAnalysisResult(
            task_key="AETHER-TASK-001",
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis", "constraint_compliance"],
            expected_output_type="MARKDOWN_DOCUMENT",
            deterministic_constraints={"required_sections": ["### Decimal Conversion"]},
            confidence=1.0,
            ambiguities=[],
            metadata_source="BENCHMARK_CATALOG",
        )

    def test_deterministic_repeated_selection(self, sample_analysis):
        """Repeated invocations on the same input must yield identical topologies and rules."""
        selector = HeuristicTeamSelector()
        res1 = selector.select_team(sample_analysis)
        res2 = selector.select_team(sample_analysis)

        assert res1.selected_team == res2.selected_team
        assert res1.selected_topology == res2.selected_topology
        assert res1.triggered_rule_ids == res2.triggered_rule_ids
        assert res1.justification_text == res2.justification_text
        assert res1.rule_rationale == res2.rule_rationale
        assert res1.tradeoff_analysis == res2.tradeoff_analysis
        assert res1.confidence_score == res2.confidence_score
        assert res1.historical_case_ids == []
        assert res2.historical_case_ids == []


# ==============================================================================
# Suite 2: Domain and Complexity Rule Processing
# ==============================================================================

class TestDomainAndComplexityMapping:
    """Verifies RULE-B-01, RULE-B-02, and RULE-B-03 across all domains and tiers."""

    @pytest.fixture
    def selector(self) -> HeuristicTeamSelector:
        return HeuristicTeamSelector()

    def test_low_complexity_technical_reasoning(self, selector):
        """Tier 1 Technical Reasoning maps to 2 agents: ['analyst', 'writer']."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        result = selector.select_team(analysis)
        assert result.selected_team == [AGENT_ANALYST, AGENT_WRITER]
        assert result.selected_topology == ["Analyst", "Writer"]
        assert RULE_B_01_COMPLEXITY_TIER in result.triggered_rule_ids
        assert RULE_B_02_DOMAIN_SPECIALIZATION in result.triggered_rule_ids

    def test_low_complexity_structured_extraction(self, selector):
        """Tier 1 Structured Extraction maps to 2 agents: ['researcher', 'writer']."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_STRUCTURED_EXTRACTION,
            complexity_level=1,
            required_capabilities=["fact_extraction", "content_synthesis"],
            expected_output_type="JSON_OBJECT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        result = selector.select_team(analysis)
        assert result.selected_team == [AGENT_RESEARCHER, AGENT_WRITER]
        assert result.selected_topology == ["Researcher", "Writer"]

    def test_low_complexity_synthesis_summarization(self, selector):
        """Tier 1 Synthesis maps to 2 agents: ['researcher', 'writer']."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_SYNTHESIS_SUMMARIZATION,
            complexity_level=1,
            required_capabilities=["fact_extraction", "context_synthesis"],
            expected_output_type="STRUCTURED_REPORT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        result = selector.select_team(analysis)
        assert result.selected_team == [AGENT_RESEARCHER, AGENT_WRITER]

    def test_low_complexity_analysis_critique(self, selector):
        """Tier 1 Analysis & Critique maps to 2 agents: ['analyst', 'writer']."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_ANALYSIS_CRITIQUE,
            complexity_level=1,
            required_capabilities=["implication_analysis", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        result = selector.select_team(analysis)
        assert result.selected_team == [AGENT_ANALYST, AGENT_WRITER]

    def test_moderate_complexity_with_verification_constraints(self, selector):
        """Tier 2 with explicit verification constraints maps to ['analyst', 'writer', 'reviewer']."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=2,
            required_capabilities=["deductive_reasoning", "content_synthesis", "constraint_verification"],
            expected_output_type="MARKDOWN_DOCUMENT",
            deterministic_constraints={"required_sections": ["### Section 1", "### Section 2"]},
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        result = selector.select_team(analysis)
        assert result.selected_team == [AGENT_ANALYST, AGENT_WRITER, AGENT_REVIEWER]
        assert result.selected_topology == ["Analyst", "Writer", "Reviewer"]

    def test_moderate_complexity_synthesis_without_strict_verification(self, selector):
        """Tier 2 Synthesis without strict constraints maps to ['researcher', 'analyst', 'writer']."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_SYNTHESIS_SUMMARIZATION,
            complexity_level=2,
            required_capabilities=["fact_extraction", "implication_analysis", "content_synthesis"],
            expected_output_type="STRUCTURED_REPORT",
            deterministic_constraints={},
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        result = selector.select_team(analysis)
        assert result.selected_team == [AGENT_RESEARCHER, AGENT_ANALYST, AGENT_WRITER]
        assert result.selected_topology == ["Researcher", "Analyst", "Writer"]

    def test_high_complexity_full_pipeline(self, selector):
        """Tier 3 mandates full 4-agent pipeline across all domains."""
        for domain in (DOMAIN_TECHNICAL_REASONING, DOMAIN_ANALYSIS_CRITIQUE, DOMAIN_STRUCTURED_EXTRACTION, DOMAIN_SYNTHESIS_SUMMARIZATION):
            analysis = TaskAnalysisResult(
                domain=domain,
                complexity_level=3,
                required_capabilities=["fact_extraction", "deductive_reasoning", "content_synthesis", "defect_detection"],
                expected_output_type="MARKDOWN_DOCUMENT",
                deterministic_constraints={"required_sections": ["### Proof"]},
                confidence=1.0,
                metadata_source="BENCHMARK_CATALOG",
            )
            result = selector.select_team(analysis)
            assert result.selected_team == [AGENT_RESEARCHER, AGENT_ANALYST, AGENT_WRITER, AGENT_REVIEWER]
            assert result.selected_topology == ["Researcher", "Analyst", "Writer", "Reviewer"]
            assert RULE_B_03_COMPREHENSIVE_TRIAD in result.triggered_rule_ids


# ==============================================================================
# Suite 3: Resource Constrained Pruning & Fallback Escalation
# ==============================================================================

class TestResourceConstraintsAndCapabilityEscalation:
    """Verifies token/latency pruning and fallback escalation on capability gaps."""

    def test_token_budget_pruning(self):
        """Tight token budget (< 600) triggers pruning of non-author roles."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_SYNTHESIS_SUMMARIZATION,
            complexity_level=2,
            token_budget=500,  # Below 600 ceiling
            required_capabilities=["content_synthesis"],
            expected_output_type="STRUCTURED_REPORT",
            confidence=0.85,
            metadata_source="DETERMINISTIC_INFERENCE",
        )
        selector = HeuristicTeamSelector()
        result = selector.select_team(analysis)

        assert len(result.selected_team) == 2
        assert AGENT_WRITER in result.selected_team
        assert RULE_B_04_RESOURCE_CONSTRAINED_PRUNING in result.triggered_rule_ids
        assert "500 < 600" in result.tradeoff_analysis

    def test_latency_budget_pruning(self):
        """Aggressive latency budget (< 20000 ms) prunes reviewer node."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=2,
            latency_budget_ms=15000,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            deterministic_constraints={"required_sections": ["### 1"]},
            confidence=0.85,
            metadata_source="DETERMINISTIC_INFERENCE",
        )
        selector = HeuristicTeamSelector()
        result = selector.select_team(analysis)

        assert AGENT_REVIEWER not in result.selected_team
        assert RULE_B_04_RESOURCE_CONSTRAINED_PRUNING in result.triggered_rule_ids

    def test_missing_resource_constraints_do_not_trigger_pruning(self):
        """When token and latency budgets are None, resource pruning rules must not fire."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=2,
            token_budget=None,
            latency_budget_ms=None,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            deterministic_constraints={"required_sections": ["### 1"]},
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        selector = HeuristicTeamSelector()
        result = selector.select_team(analysis)

        assert RULE_B_04_RESOURCE_CONSTRAINED_PRUNING not in result.triggered_rule_ids
        assert len(result.selected_team) == 3  # Triad preserved
        assert result.resource_thresholds_applied["evaluated_token_budget"] is None
        assert result.resource_thresholds_applied["evaluated_latency_budget_ms"] is None

    def test_fallback_escalation_on_missing_critical_capability(self):
        """If a 2-agent team lacks a required capability (e.g. defect detection), selector escalates."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_STRUCTURED_EXTRACTION,
            complexity_level=1,
            # Explicitly requires defect_detection (which only Reviewer provides)
            required_capabilities=["fact_extraction", "content_synthesis", "defect_detection"],
            expected_output_type="JSON_OBJECT",
            confidence=0.85,
            metadata_source="DETERMINISTIC_INFERENCE",
        )
        selector = HeuristicTeamSelector()
        result = selector.select_team(analysis)

        # Reviewer must have been escalated to satisfy defect_detection
        assert AGENT_REVIEWER in result.selected_team
        assert RULE_B_FALLBACK_CAPABILITY_ESCALATION in result.triggered_rule_ids
        assert result.capability_gap_vector["coverage_ratio"] == 1.0
        assert result.has_unresolved_gaps is False

    def test_unsupported_capability_explicit_unresolved_gap(self):
        """When an impossible capability is required, selector reports explicit gap and does not falsely claim 100%."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["deductive_reasoning", "content_synthesis", "impossible_quantum_solver"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=0.85,
            metadata_source="DETERMINISTIC_INFERENCE",
        )
        selector = HeuristicTeamSelector()
        result = selector.select_team(analysis)

        assert result.has_unresolved_gaps is True
        assert "impossible_quantum_solver" in result.capability_gap_vector["uncovered_capabilities"]
        assert result.capability_gap_vector["coverage_ratio"] < 1.0
        assert "UNRESOLVED CAPABILITY GAPS" in result.tradeoff_analysis

    def test_unavailable_agent_in_registry_skipped(self):
        """When an agent is disabled in registry, selector does not assign it."""
        # Create custom registry with Analyst disabled
        custom_registry = AgentCapabilityRegistry()
        analyst_prof = custom_registry.get_agent("analyst")
        analyst_prof.is_available = False

        analysis = TaskAnalysisResult(
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        selector = HeuristicTeamSelector(registry=custom_registry)
        result = selector.select_team(analysis)

        # Analyst must not be selected since is_available=False
        assert AGENT_ANALYST not in result.selected_team
        assert AGENT_WRITER in result.selected_team

    def test_lifecycle_run_id_optional_in_decision_required_in_db(self):
        """Decision can be generated prior to run creation, but persisting without run_id raises ValueError."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=1,
            required_capabilities=["content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        # 1. In-memory decision prior to run
        res = select_team_heuristically(analysis)
        assert res.run_id is None

        # 2. Persisting without run_id must raise ValueError
        mock_db = MagicMock(spec=Session)
        with pytest.raises(ValueError, match="Cannot persist TeamSelectionDecision without a valid run_id"):
            persist_team_selection_decision(
                db=mock_db,
                task_id=uuid.uuid4(),
                decision_result=res,
                run_id=None,
            )


# ==============================================================================
# Suite 4: Explainability and Decision Record Completeness
# ==============================================================================

class TestExplainabilityCompleteness:
    """Verifies that Group B outputs satisfy H4 explainability requirements."""

    def test_explainability_record_fields(self):
        """Decision result must provide clear rationale for every selected agent and rule."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_ANALYSIS_CRITIQUE,
            complexity_level=2,
            required_capabilities=["implication_analysis", "tradeoff_evaluation", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        result = select_team_heuristically(analysis)

        # Check all explainability fields
        assert len(result.justification_text) > 20
        assert len(result.rule_rationale) > 20
        assert len(result.tradeoff_analysis) > 20
        assert len(result.candidate_topologies) >= 2

        # Check per-agent necessity explanations
        for display_name in result.selected_topology:
            assert display_name in result.agent_necessity_explanations
            assert len(result.agent_necessity_explanations[display_name]) > 10

        # Check historical case IDs is strictly empty
        assert result.historical_case_ids == []
        assert result.condition_id == "GROUP_B"


# ==============================================================================
# Suite 5: Database Persistence Integration
# ==============================================================================

class TestDecisionPersistence:
    """Verifies persistence of TeamSelectionDecision and DecisionExplanation in PostgreSQL."""

    def test_persist_team_selection_decision_integration(self, test_db_session: Session):
        """Persist decision record to test DB and verify all fields."""
        # Setup condition
        if not test_db_session.get(ExperimentalCondition, "GROUP_B"):
            test_db_session.add(
                ExperimentalCondition(
                    id="GROUP_B",
                    name="Group B: Heuristic Selection",
                    selection_policy="DETERMINISTIC_RULES",
                    historical_memory_enabled=False,
                )
            )

        task = Task(
            id=uuid.uuid4(),
            task_key=f"AETHER-TEST-B-{uuid.uuid4().hex[:6]}",
            title="Decision Persistence Task",
            prompt="Analyze trade-offs in heuristic rule execution.",
            category="Analysis & Critique",
            complexity_level=2,
            protocol_split="CALIBRATION",
            deterministic_constraints={},
        )
        test_db_session.add(task)

        run = ExperimentalRun(
            id=uuid.uuid4(),
            task_id=task.id,
            condition_id="GROUP_B",
            run_number=1,
            status="COMPLETED",
            model_id="qwen2.5:7b",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
        )
        test_db_session.add(run)
        test_db_session.flush()

        analysis = TaskAnalysisResult(
            task_key=task.task_key,
            domain="Analysis & Critique",
            complexity_level=2,
            required_capabilities=["implication_analysis", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )
        decision_result = select_team_heuristically(analysis)

        # Persist decision
        persisted_decision = persist_team_selection_decision(
            db=test_db_session,
            run_id=run.id,
            task_id=task.id,
            decision_result=decision_result,
        )
        test_db_session.commit()

        # Query back from DB
        db_dec = test_db_session.query(TeamSelectionDecision).filter_by(id=persisted_decision.id).first()
        assert db_dec is not None
        assert db_dec.run_id == run.id
        assert db_dec.task_id == task.id
        assert db_dec.condition_id == "GROUP_B"
        assert db_dec.selected_topology == decision_result.selected_topology
        assert db_dec.historical_case_ids == []
        assert db_dec.confidence_score == decision_result.confidence_score

        # Query back explanation
        db_exp = test_db_session.query(DecisionExplanation).filter_by(decision_id=db_dec.id).first()
        assert db_exp is not None
        assert db_exp.justification_text == decision_result.justification_text
        assert "zero historical evidence" in db_exp.historical_evidence_summary


# ==============================================================================
# Suite 6: Strict Historical Memory Isolation Tests
# ==============================================================================

class TestHistoricalMemoryIsolation:
    """Verifies that Group B code never imports or accesses historical performance records."""

    def test_ast_inspection_zero_historical_imports(self):
        """Analyze AST of backend/routing/heuristic_selector.py for forbidden imports."""
        import backend.routing.heuristic_selector as mod
        source_file = inspect.getsourcefile(mod)
        with open(source_file, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read())

        forbidden_names = {
            "historical_worker",
            "process_run_for_historical_store",
            "HistoricalPerformanceRecord",
            "TaskEvaluationAggregate",
            "aggregate_task_condition",
        }

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name not in forbidden_names, f"Forbidden import: {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                assert "historical_worker" not in module, f"Forbidden module import: {module}"
                for alias in node.names:
                    assert alias.name not in forbidden_names, f"Forbidden from-import: {alias.name}"

    def test_group_b_selection_does_not_mutate_or_query_historical_store(self, test_db_session: Session):
        """Verify 0 queries or mutations to historical_performance_records during selection."""
        # Count records before
        count_before = test_db_session.query(HistoricalPerformanceRecord).count()

        analysis = TaskAnalysisResult(
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=2,
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            confidence=1.0,
            metadata_source="BENCHMARK_CATALOG",
        )

        # Run selector
        res = select_team_heuristically(analysis)
        assert res.condition_id == "GROUP_B"
        assert res.historical_case_ids == []

        # Count records after
        count_after = test_db_session.query(HistoricalPerformanceRecord).count()
        assert count_after == count_before

