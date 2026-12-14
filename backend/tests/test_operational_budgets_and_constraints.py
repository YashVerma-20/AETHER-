"""Focused Tests for Operational Budgets and Deterministic Constraint Separation.

Verifies:
1. Pure textual deliverable constraints (Metric M-02: C_rules) evaluate only supported text rules.
2. Unrecognized, invalid, or non-textual keys (e.g. max_latency_ms, token_budget) fail closed and do not receive automatic success.
3. Operational token budgets and latency budgets are separate fields on TaskExecutionRequest.
4. Operational budgets propagate correctly to TaskAnalyzer and TaskAnalysisResult.
5. Operational budgets propagate to HeuristicSelector and trigger RULE-B-04 resource pruning.
6. Execution timeout ceiling (180,000 ms) remains strictly preserved.
7. Regression verification for all standard textual constraint rules.
"""

import pytest
from backend.evaluation.constraints import (
    evaluate_deterministic_constraints,
    SUPPORTED_TEXTUAL_CONSTRAINT_KEYS,
)
from backend.evaluation.metrics import calculate_wall_clock_latency
from backend.routing.task_analyzer import (
    TaskAnalyzer,
    DOMAIN_TECHNICAL_REASONING,
    DOMAIN_SYNTHESIS_SUMMARIZATION,
)
from backend.routing.schemas import TaskAnalysisResult
from backend.routing.heuristic_selector import (
    select_team_heuristically,
    DEFAULT_LATENCY_BUDGET_PRUNE_THRESHOLD_MS,
    DEFAULT_TOKEN_BUDGET_PRUNE_THRESHOLD,
)
from backend.schemas import TaskExecutionRequest, TaskExecutionResponse


class TestOperationalBudgetSeparation:
    """Verifies decoupling of operational budgets from M-02 textual constraints."""

    def test_task_execution_request_has_separate_budget_fields(self):
        """TaskExecutionRequest supports separate operational budget fields."""
        req = TaskExecutionRequest(
            prompt="Analyze distributed consensus mechanisms.",
            condition_id="CUSTOM",
            deterministic_constraints={"max_words": 500, "required_sections": ["### Overview"]},
            latency_budget_ms=45000,
            token_budget=2500,
        )
        assert req.latency_budget_ms == 45000
        assert req.token_budget == 2500
        assert req.deterministic_constraints == {
            "max_words": 500,
            "required_sections": ["### Overview"],
        }
        # Budgets must not be inside deterministic_constraints
        assert "max_latency_ms" not in req.deterministic_constraints
        assert "latency_budget_ms" not in req.deterministic_constraints
        assert "token_budget" not in req.deterministic_constraints

    def test_unsupported_keys_fail_in_deterministic_constraints(self):
        """If operational budgets are mistakenly passed into deterministic_constraints, they must FAIL."""
        output = "### Overview\nConsensus in distributed systems requires safety and liveness guarantees."
        # Erroneous placement of budgets in text constraints
        constraints = {
            "max_words": 100,
            "max_latency_ms": 120000,
            "token_budget": 5000,
        }
        res = evaluate_deterministic_constraints(output, constraints)
        assert res.total_rules == 3
        assert res.passed_rules == 1  # only max_words passes
        assert res.all_passed is False
        assert res.rule_results["max_words"] is True
        assert res.rule_results["max_latency_ms"] is False
        assert res.rule_results["token_budget"] is False
        assert len(res.diagnostic_reasons) == 2
        assert any("max_latency_ms" in d for d in res.diagnostic_reasons)
        assert any("token_budget" in d for d in res.diagnostic_reasons)

    def test_supported_textual_constraints_pass_cleanly(self):
        """Supported text rules pass when output complies with them."""
        output = "### Summary\nWrite-ahead logging ensures durability by recording changes before writing to disk."
        constraints = {
            "min_words": 5,
            "max_words": 50,
            "min_sentences": 1,
            "max_sentences": 5,
            "required_sections": ["### Summary"],
            "forbidden_terms": ["untested", "experimental"],
        }
        res = evaluate_deterministic_constraints(output, constraints)
        assert res.total_rules == 6
        assert res.passed_rules == 6
        assert res.constraint_score == 1.0
        assert res.all_passed is True
        assert len(res.diagnostic_reasons) == 0

    def test_task_analyzer_receives_and_retains_operational_budgets(self):
        """TaskAnalyzer forwards operational budgets into TaskAnalysisResult."""
        analyzer = TaskAnalyzer()
        res = analyzer.analyze_task(
            task_prompt="Design a fault-tolerant replication pipeline for transactional storage.",
            declared_category="RESEARCH",
            declared_complexity=2,
            deterministic_constraints={"max_words": 300},
            latency_budget_ms=35000,
            token_budget=1800,
        )
        assert res.latency_budget_ms == 35000
        assert res.token_budget == 1800
        assert res.deterministic_constraints == {"max_words": 300}
        assert "max_latency_ms" not in res.deterministic_constraints

    def test_heuristic_selector_triggers_pruning_on_low_latency_budget(self):
        """HeuristicSelector receives latency budget and triggers RULE-B-04 pruning when below threshold."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_TECHNICAL_REASONING,
            complexity_level=2,
            latency_budget_ms=15000,  # Below 20,000 ms threshold
            required_capabilities=["deductive_reasoning", "content_synthesis"],
            expected_output_type="MARKDOWN_DOCUMENT",
            deterministic_constraints={"required_sections": ["### Analysis"]},
            confidence=0.85,
            metadata_source="DETERMINISTIC_INFERENCE",
        )
        decision = select_team_heuristically(task_analysis=analysis)
        # Downstream 'Reviewer' is pruned to satisfy latency budget and stays pruned (no capability gap)
        assert "Reviewer" not in decision.selected_topology
        assert decision.resource_thresholds_applied["latency_budget_prune_threshold_ms"] == DEFAULT_LATENCY_BUDGET_PRUNE_THRESHOLD_MS
        assert any("RULE-B-04" in r for r in decision.triggered_rule_ids)
        assert "15000 < 20000" in decision.tradeoff_analysis

    def test_heuristic_selector_triggers_pruning_on_low_token_budget(self):
        """HeuristicSelector receives token budget and triggers RULE-B-04 pruning when below threshold."""
        analysis = TaskAnalysisResult(
            domain=DOMAIN_SYNTHESIS_SUMMARIZATION,
            complexity_level=2,
            token_budget=500,  # Below 600 token threshold
            required_capabilities=["content_synthesis"],
            expected_output_type="STRUCTURED_REPORT",
            confidence=0.85,
            metadata_source="DETERMINISTIC_INFERENCE",
        )
        decision = select_team_heuristically(task_analysis=analysis)
        # Pruning reduces team size and fires RULE-B-04
        assert len(decision.selected_topology) == 2
        assert "Writer" in decision.selected_topology
        assert decision.resource_thresholds_applied["token_budget_prune_threshold"] == DEFAULT_TOKEN_BUDGET_PRUNE_THRESHOLD
        assert any("RULE-B-04" in r for r in decision.triggered_rule_ids)
        assert "500 < 600" in decision.tradeoff_analysis

    def test_unconstrained_budget_preserves_full_team(self):
        """When budgets exceed thresholds, no resource pruning occurs."""
        analyzer = TaskAnalyzer()
        res = analyzer.analyze_task(
            task_prompt="Comprehensive evaluation of consensus protocols.",
            declared_category="RESEARCH",
            declared_complexity=3,  # High complexity
            latency_budget_ms=120000,  # Well above 20,000 ms
            token_budget=8000,         # Well above 600
        )
        decision = select_team_heuristically(task_analysis=res)
        # Full 4-agent team retained
        assert len(decision.selected_topology) == 4
        assert "Reviewer" in decision.selected_topology

    def test_timeout_ceiling_invariant_preserved(self):
        """Wall-clock latency calculations preserve the 180,000 ms TIMEOUT_CEILING_MS per Document 13."""
        # Completed run reports actual elapsed time
        assert calculate_wall_clock_latency(167196, "COMPLETED") == 167196
        # Timed-out run is strictly capped at 180,000 ms
        assert calculate_wall_clock_latency(250000, "TIMED_OUT") == 180000
        assert calculate_wall_clock_latency(None, "TIMED_OUT") == 180000
