"""Comprehensive Unit Tests for Core Pure Evaluation Modules (Task 5.3).

Verifies:
1. Rubric Quality Evaluator (Metric M-04: Q_out, discrete anchors, null propagation, no weight renormalization).
2. Deterministic Constraint Evaluator (Metric M-02: C_rules, word/sentence limits, AST syntax, JSON, diagnostics).
3. Telemetry & Metrics Calculator (Metrics M-01, M-05, M-06, M-07a/b, M-08a/b).
4. Task Success Synthesizer (Metric M-03: S_task ternary gate, outcome matrix, unobserved/abandoned protection).
5. Mock LLM Judge and Synthetic Fixtures determinism.
"""

import pytest
from backend.evaluation.rubric import (
    evaluate_rubric_quality,
    validate_anchor,
    APPROVED_RUBRIC_ANCHORS,
    RUBRIC_WEIGHTS,
)
from backend.evaluation.constraints import (
    evaluate_deterministic_constraints,
)
from backend.evaluation.metrics import (
    calculate_pipeline_completion,
    calculate_wall_clock_latency,
    calculate_token_consumption,
    calculate_agent_utilization,
    calculate_efficiency_index,
    evaluate_pareto_dominance,
    TIMEOUT_LATENCY_CAP_MS,
)
from backend.evaluation.synthesizer import (
    synthesize_task_success,
    classify_unobserved_or_abandoned_replicate,
    DEFAULT_TAU_RULES,
    DEFAULT_TAU_QUAL,
)
from backend.evaluation.mock_judge import (
    MockLLMJudge,
)
from backend.tests.fixtures.synthetic_evaluation_fixtures import (
    create_synthetic_task_metadata,
    create_synthetic_agent_execution_records,
    create_synthetic_experimental_run,
    SYNTHETIC_OUTPUT_VALID,
    SYNTHETIC_OUTPUT_WORD_LIMIT_EXCEEDED,
    SYNTHETIC_OUTPUT_FORBIDDEN_TERM,
    SYNTHETIC_OUTPUT_VALID_PYTHON,
    SYNTHETIC_OUTPUT_INVALID_PYTHON,
    SYNTHETIC_OUTPUT_VALID_JSON,
    SYNTHETIC_OUTPUT_INVALID_JSON,
)


# ==============================================================================
# GROUP 1: RUBRIC QUALITY EVALUATOR TESTS (Metric M-04: Q_out)
# ==============================================================================

class TestRubricQualityEvaluator:
    """Tests for evaluate_rubric_quality and anchor validation."""

    def test_composite_quality_frozen_weights(self):
        """Assert Q_out = 0.35*corr + 0.25*comp + 0.20*coh + 0.20*rel on valid anchors."""
        # 0.35*0.75 + 0.25*1.00 + 0.20*0.75 + 0.20*1.00 = 0.2625 + 0.2500 + 0.1500 + 0.2000 = 0.8625
        res = evaluate_rubric_quality(
            correctness=0.75,
            completeness=1.00,
            coherence=0.75,
            relevance=1.00,
        )
        assert res.composite_quality == pytest.approx(0.8625, abs=1e-5)
        assert res.is_complete is True
        assert res.evaluator_type == "AUTOMATED"

    def test_composite_quality_all_anchors(self):
        """Verify minimum (0.00) and maximum (1.00) bounds."""
        res_min = evaluate_rubric_quality(0.00, 0.00, 0.00, 0.00)
        assert res_min.composite_quality == 0.00

        res_max = evaluate_rubric_quality(1.00, 1.00, 1.00, 1.00)
        assert res_max.composite_quality == 1.00

        res_mid = evaluate_rubric_quality(0.50, 0.50, 0.50, 0.50)
        assert res_mid.composite_quality == pytest.approx(0.50, abs=1e-5)

    def test_composite_quality_missing_dimension_yields_null(self):
        """If any single dimension is None, composite_quality must be None."""
        # Missing relevance
        res1 = evaluate_rubric_quality(0.75, 1.00, 0.75, None)
        assert res1.composite_quality is None
        assert res1.is_complete is False

        # Missing correctness
        res2 = evaluate_rubric_quality(None, 1.00, 0.75, 1.00)
        assert res2.composite_quality is None
        assert res2.is_complete is False

        # Missing completeness
        res3 = evaluate_rubric_quality(0.75, None, 0.75, 1.00)
        assert res3.composite_quality is None
        assert res3.is_complete is False

        # Missing coherence
        res4 = evaluate_rubric_quality(0.75, 1.00, None, 1.00)
        assert res4.composite_quality is None
        assert res4.is_complete is False

    def test_no_silent_weight_renormalisation(self):
        """Assert that missing dimensions do NOT redivide remaining weights."""
        res = evaluate_rubric_quality(0.75, 1.00, 0.75, None)
        # Should be None, NOT (0.35*0.75 + 0.25*1.00 + 0.20*0.75) / 0.80 = 0.8281
        assert res.composite_quality is None
        assert res.correctness == 0.75
        assert res.completeness == 1.00
        assert res.coherence == 0.75
        assert res.relevance is None

    def test_rubric_anchor_discrete_values_validation(self):
        """Reject scores that do not belong to {0.00, 0.25, 0.50, 0.75, 1.00}."""
        with pytest.raises(ValueError, match="not an approved discrete anchor"):
            evaluate_rubric_quality(0.60, 0.75, 0.75, 0.75)

        with pytest.raises(ValueError, match="not an approved discrete anchor"):
            evaluate_rubric_quality(0.75, 0.85, 0.75, 0.75)

        with pytest.raises(ValueError, match="not an approved discrete anchor"):
            evaluate_rubric_quality(0.75, 0.75, 0.33, 0.75)

    def test_rubric_out_of_range_rejection(self):
        """Reject scores outside [0.0, 1.0]."""
        with pytest.raises(ValueError, match="out of valid range"):
            evaluate_rubric_quality(-0.25, 0.75, 0.75, 0.75)

        with pytest.raises(ValueError, match="out of valid range"):
            evaluate_rubric_quality(0.75, 1.25, 0.75, 0.75)

    def test_evaluator_type_distinction_and_id_requirement(self):
        """Ensure human evaluator requires evaluator_id; automated handles model name."""
        # Automated without ID is valid (has default/model)
        res_auto = evaluate_rubric_quality(0.75, 0.75, 0.75, 0.75, evaluator_type="AUTOMATED")
        assert res_auto.evaluator_type == "AUTOMATED"

        # Human with ID is valid
        res_human = evaluate_rubric_quality(
            0.75, 0.75, 0.75, 0.75, evaluator_type="HUMAN", evaluator_id="auditor-01"
        )
        assert res_human.evaluator_type == "HUMAN"
        assert res_human.evaluator_id == "auditor-01"

        # Human without ID raises ValueError
        with pytest.raises(ValueError, match="evaluator_id is strictly required"):
            evaluate_rubric_quality(0.75, 0.75, 0.75, 0.75, evaluator_type="HUMAN", evaluator_id=None)

        # Invalid type raises ValueError
        with pytest.raises(ValueError, match="Invalid evaluator_type"):
            evaluate_rubric_quality(0.75, 0.75, 0.75, 0.75, evaluator_type="UNKNOWN")


# ==============================================================================
# GROUP 2: DETERMINISTIC CONSTRAINT EVALUATOR TESTS (Metric M-02: C_rules)
# ==============================================================================

class TestDeterministicConstraintEvaluator:
    """Tests for evaluate_deterministic_constraints."""

    def test_all_required_constraints_satisfied(self):
        """When all rules are satisfied, C_rules = 1.0 and all_passed is True."""
        constraints = {
            "max_words": 100,
            "min_words": 10,
            "max_sentences": 6,
            "forbidden_terms": ["TensorFlow"],
            "required_sections": ["### Analysis", "### Conclusion"],
        }
        res = evaluate_deterministic_constraints(SYNTHETIC_OUTPUT_VALID, constraints)
        assert res.constraint_score == 1.0
        assert res.total_rules == 5
        assert res.passed_rules == 5
        assert res.all_passed is True
        assert len(res.diagnostic_reasons) == 0

    def test_one_constraint_violated(self):
        """Word limit violation reduces score proportionally."""
        constraints = {
            "max_words": 50,  # Output has ~30 words, 50 is fine. Let's make max 15 words.
            "min_words": 5,
            "forbidden_terms": ["TensorFlow"],
            "required_sections": ["### Analysis"],
        }
        constraints["max_words"] = 15  # Will fail
        res = evaluate_deterministic_constraints(SYNTHETIC_OUTPUT_VALID, constraints)
        assert res.total_rules == 4
        assert res.passed_rules == 3
        assert res.constraint_score == 0.75
        assert res.all_passed is False
        assert res.rule_results["max_words"] is False
        assert any("Word count" in r for r in res.diagnostic_reasons)

    def test_forbidden_terms_violation(self):
        """Presence of forbidden term fails that rule."""
        constraints = {
            "forbidden_terms": ["TensorFlow", "PyTorch"],
            "required_sections": ["### Analysis"],
        }
        res = evaluate_deterministic_constraints(SYNTHETIC_OUTPUT_FORBIDDEN_TERM, constraints)
        assert res.rule_results["forbidden_terms"] is False
        assert res.rule_results["required_sections"] is True
        assert res.constraint_score == 0.50
        assert any("forbidden terms: TensorFlow" in r for r in res.diagnostic_reasons)

    def test_multiple_simultaneous_violations(self):
        """When 3 out of 4 constraints fail simultaneously, score is 0.25 and all 3 diagnostics preserved."""
        failing_output = """### Summary
We deployed TensorFlow across multiple compute clusters to accelerate matrix multiplication.
This analysis covers deep learning acceleration across specialized hardware.
"""
        constraints = {
            "max_words": 5,                                 # Fails (actual ~20 > 5)
            "forbidden_terms": ["TensorFlow"],             # Fails (contains TensorFlow)
            "required_sections": ["### Methodology"],       # Fails (missing section)
            "min_words": 10,                                # Passes (actual ~20 >= 10)
        }
        res = evaluate_deterministic_constraints(failing_output, constraints)
        assert res.total_rules == 4
        assert res.passed_rules == 1
        assert res.constraint_score == 0.25
        assert res.all_passed is False
        assert res.rule_results["max_words"] is False
        assert res.rule_results["forbidden_terms"] is False
        assert res.rule_results["required_sections"] is False
        assert res.rule_results["min_words"] is True
        assert len(res.diagnostic_reasons) == 3
        assert any("Word count" in r for r in res.diagnostic_reasons)
        assert any("forbidden terms" in r for r in res.diagnostic_reasons)
        assert any("missing required" in r for r in res.diagnostic_reasons)

    def test_python_ast_syntax_constraint(self):
        """Valid Python passes AST check; syntax error fails with line number."""
        constraints = {"valid_python": True}

        res_valid = evaluate_deterministic_constraints(SYNTHETIC_OUTPUT_VALID_PYTHON, constraints)
        assert res_valid.constraint_score == 1.0
        assert res_valid.rule_results["valid_python"] is True

        res_invalid = evaluate_deterministic_constraints(SYNTHETIC_OUTPUT_INVALID_PYTHON, constraints)
        assert res_invalid.constraint_score == 0.0
        assert res_invalid.rule_results["valid_python"] is False
        assert any("syntax error" in r for r in res_invalid.diagnostic_reasons)

    def test_json_syntax_constraint(self):
        """Valid JSON parses successfully; malformed JSON fails."""
        constraints = {"valid_json": True}

        res_valid = evaluate_deterministic_constraints(SYNTHETIC_OUTPUT_VALID_JSON, constraints)
        assert res_valid.constraint_score == 1.0
        assert res_valid.rule_results["valid_json"] is True

        res_invalid = evaluate_deterministic_constraints(SYNTHETIC_OUTPUT_INVALID_JSON, constraints)
        assert res_invalid.constraint_score == 0.0
        assert res_invalid.rule_results["valid_json"] is False

    def test_missing_or_empty_output_handling(self):
        """Null or empty output yields C_rules = 0.0 when constraints exist."""
        constraints = {"max_words": 100, "required_sections": ["Summary"]}

        res_none = evaluate_deterministic_constraints(None, constraints)
        assert res_none.constraint_score == 0.0
        assert res_none.all_passed is False

        res_empty = evaluate_deterministic_constraints("   ", constraints)
        assert res_empty.constraint_score == 0.0
        assert res_empty.all_passed is False

    def test_zero_constraints_vacuous_pass(self):
        """When a task has no constraints, C_rules = 1.0."""
        res = evaluate_deterministic_constraints("Some output", {})
        assert res.constraint_score == 1.0
        assert res.total_rules == 0
        assert res.all_passed is True

    def test_unsupported_or_unknown_constraint_key_fails(self):
        """Unsupported or resource constraint keys must FAIL and not receive automatic pass."""
        constraints = {
            "max_words": 100,
            "max_latency_ms": 120000,  # Resource budget accidentally in text constraints
            "custom_unknown_key": "arbitrary_val",
        }
        res = evaluate_deterministic_constraints(SYNTHETIC_OUTPUT_VALID, constraints)
        assert res.total_rules == 3
        # max_words passes; the other two must fail
        assert res.passed_rules == 1
        assert res.constraint_score == round(1 / 3, 6)
        assert res.all_passed is False
        assert res.rule_results["max_words"] is True
        assert res.rule_results["max_latency_ms"] is False
        assert res.rule_results["custom_unknown_key"] is False
        assert any("max_latency_ms" in r for r in res.diagnostic_reasons)
        assert any("custom_unknown_key" in r for r in res.diagnostic_reasons)

    def test_supported_textual_constraints_constant(self):
        """Verify the canonical set of supported M-02 textual constraint keys."""
        from backend.evaluation.constraints import SUPPORTED_TEXTUAL_CONSTRAINT_KEYS
        expected_keys = {
            "max_words",
            "min_words",
            "max_sentences",
            "min_sentences",
            "forbidden_terms",
            "forbidden_keywords",
            "required_sections",
            "required_keywords",
            "required_terms",
            "valid_json",
            "require_json",
            "valid_python",
            "python_ast",
            "require_python",
            "regex_patterns",
        }
        assert SUPPORTED_TEXTUAL_CONSTRAINT_KEYS == expected_keys


# ==============================================================================
# GROUP 3: TELEMETRY & EFFICIENCY CALCULATOR TESTS (Metrics M-01, M-05, M-06, etc.)
# ==============================================================================

class TestTelemetryCalculator:
    """Tests for pure telemetry calculations."""

    def test_pipeline_completion(self):
        """Assert M-01 binary status."""
        assert calculate_pipeline_completion("COMPLETED") is True
        assert calculate_pipeline_completion("completed") is True
        assert calculate_pipeline_completion("FAILED") is False
        assert calculate_pipeline_completion("TIMED_OUT") is False
        assert calculate_pipeline_completion("RUNNING") is False
        assert calculate_pipeline_completion(None) is False

    def test_wall_clock_latency_normal_and_timeout(self):
        """Assert M-05 latency calculation and timeout cap."""
        assert calculate_wall_clock_latency(1500, "COMPLETED") == 1500
        assert calculate_wall_clock_latency(None, "FAILED") is None
        # Timed out is capped at 180,000 ms per Document 13 M-05
        assert calculate_wall_clock_latency(195000, "TIMED_OUT") == TIMEOUT_LATENCY_CAP_MS

        with pytest.raises(ValueError, match="cannot be negative"):
            calculate_wall_clock_latency(-100, "COMPLETED")

    def test_token_consumption_complete(self):
        """Assert M-06 cumulative token calculation over complete linear records."""
        records = create_synthetic_agent_execution_records(scenario="complete_linear")
        # 350+210 + 620+180 + 850+240 + 1120+110 = 560 + 800 + 1090 + 1230 = 3680
        total, prompt, comp, incomplete = calculate_token_consumption(records)
        assert total == 3680
        assert prompt == (350 + 620 + 850 + 1120)  # 2940
        assert comp == (210 + 180 + 240 + 110)      # 740
        assert incomplete is False

    def test_token_consumption_missing_telemetry(self):
        """Incomplete agent records flag incomplete_telemetry=True without dropping valid tokens."""
        records = create_synthetic_agent_execution_records(scenario="missing_tokens")
        total, prompt, comp, incomplete = calculate_token_consumption(records)
        assert total == 450  # 300 prompt + 150 comp from researcher
        assert incomplete is True

    def test_token_consumption_all_zero_tokens(self):
        """Genuine zero token counts return 0, not None."""
        records = create_synthetic_agent_execution_records(scenario="all_zero_tokens")
        total, prompt, comp, incomplete = calculate_token_consumption(records)
        assert total == 0
        assert prompt == 0
        assert comp == 0
        assert incomplete is False

    def test_token_consumption_negative_rejection(self):
        """Negative token values raise ValueError."""
        bad_records = [{"prompt_tokens": -5, "completion_tokens": 10}]
        with pytest.raises(ValueError, match="Negative token"):
            calculate_token_consumption(bad_records)

    def test_agent_utilization_linear_vs_adaptive(self):
        """Assert M-08a utilization ratio |T_unique| / 4.0 and M-08b invocation count."""
        # 4 unique roles: Researcher, Analyst, Writer, Reviewer
        records_linear = create_synthetic_agent_execution_records(scenario="complete_linear")
        u_count, u_ratio, k_total = calculate_agent_utilization(records_linear)
        assert u_count == 4
        assert u_ratio == 1.0
        assert k_total == 4

        # 2 unique roles: Analyst, Writer
        records_adaptive = create_synthetic_agent_execution_records(scenario="partial_adaptive")
        u_count, u_ratio, k_total = calculate_agent_utilization(records_adaptive)
        assert u_count == 2
        assert u_ratio == 0.50
        assert k_total == 2

        # 5 invocations with 4 roles (repeated node)
        records_rep = create_synthetic_agent_execution_records(scenario="repeated_node")
        u_count, u_ratio, k_total = calculate_agent_utilization(records_rep)
        assert u_count == 4
        assert u_ratio == 1.0
        assert k_total == 5

    def test_efficiency_index_calculation(self):
        """Assert M-07b J_eff = Q_bar * (T_ref / T_bar), capped at 10.0."""
        # Baseline: Q=0.80, T=30000ms, T_ref=30000ms -> 0.80 * 1.0 = 0.80
        assert calculate_efficiency_index(0.80, 30_000.0, 30_000.0) == 0.80

        # Faster adaptive: Q=0.80, T=15000ms, T_ref=30000ms -> 0.80 * 2.0 = 1.60
        assert calculate_efficiency_index(0.80, 15_000.0, 30_000.0) == 1.60

        # Asymptotic cap at 10.0
        assert calculate_efficiency_index(1.00, 100.0, 30_000.0) == 10.0

        # Null handling
        assert calculate_efficiency_index(None, 15_000.0) is None
        assert calculate_efficiency_index(0.80, None) is None
        assert calculate_efficiency_index(0.80, 0.0) is None

    def test_pareto_dominance_evaluation(self):
        """Assert M-07a 3D coordinate Pareto dominance."""
        # Condition X: Q=0.85, T=20000ms, C=2000 tokens
        # Condition Y: Q=0.80, T=30000ms, C=3000 tokens
        # X strictly dominates Y on all 3
        dom, avail = evaluate_pareto_dominance(0.85, 20000, 2000, 0.80, 30000, 3000)
        assert dom is True
        assert avail is True

        # Y does not dominate X
        dom_rev, _ = evaluate_pareto_dominance(0.80, 30000, 3000, 0.85, 20000, 2000)
        assert dom_rev is False

        # Equal coordinates: neither dominates
        dom_eq, _ = evaluate_pareto_dominance(0.80, 30000, 3000, 0.80, 30000, 3000)
        assert dom_eq is False

        # Incomplete cell: comparison unavailable
        dom_null, avail_null = evaluate_pareto_dominance(0.85, None, 2000, 0.80, 30000, 3000)
        assert dom_null is False
        assert avail_null is False


# ==============================================================================
# GROUP 4: TASK SUCCESS SYNTHESIZER TESTS (Metric M-03: S_task)
# ==============================================================================

class TestTaskSuccessSynthesizer:
    """Tests for synthesize_task_success ternary gate."""

    def test_verified_task_success(self):
        """R=1, C >= 0.85, Q >= 0.70 -> S_task = True, reason 'PASSED'."""
        res = synthesize_task_success(r_pipeline=1, c_rules=1.00, q_out=0.85)
        assert res.task_success is True
        assert res.task_success_reason == "PASSED"
        assert res.is_evaluable is True

    def test_pipeline_crash_precedence(self):
        """R=0 takes precedence over everything -> S_task = False, reason FAILED_PIPELINE_TERMINATION."""
        res = synthesize_task_success(r_pipeline=0, c_rules=1.00, q_out=1.00)
        assert res.task_success is False
        assert res.task_success_reason == "FAILED_PIPELINE_TERMINATION"
        assert res.is_evaluable is True

    def test_missing_constraints_yields_indeterminate(self):
        """R=1, C=None -> S_task = None, reason INDETERMINATE_MISSING_CONSTRAINT_EVALUATION."""
        res = synthesize_task_success(r_pipeline=1, c_rules=None, q_out=0.90)
        assert res.task_success is None
        assert res.task_success_reason == "INDETERMINATE_MISSING_CONSTRAINT_EVALUATION"
        assert res.is_evaluable is False

    def test_constraint_violation_precedence(self):
        """R=1, C < 0.85 -> S_task = False, reason FAILED_DETERMINISTIC_CONSTRAINTS."""
        res = synthesize_task_success(r_pipeline=1, c_rules=0.75, q_out=0.95)
        assert res.task_success is False
        assert res.task_success_reason == "FAILED_DETERMINISTIC_CONSTRAINTS"
        assert res.is_evaluable is True

    def test_missing_quality_score_yields_indeterminate(self):
        """R=1, C >= 0.85, Q=None -> S_task = None, reason INDETERMINATE_MISSING_QUALITY_EVALUATION."""
        res = synthesize_task_success(r_pipeline=1, c_rules=1.00, q_out=None)
        assert res.task_success is None
        assert res.task_success_reason == "INDETERMINATE_MISSING_QUALITY_EVALUATION"
        assert res.is_evaluable is False

    def test_quality_score_failure(self):
        """R=1, C >= 0.85, Q < 0.70 -> S_task = False, reason FAILED_OUTPUT_QUALITY."""
        res = synthesize_task_success(r_pipeline=1, c_rules=1.00, q_out=0.65)
        assert res.task_success is False
        assert res.task_success_reason == "FAILED_OUTPUT_QUALITY"
        assert res.is_evaluable is True

    def test_unobserved_and_abandoned_never_agent_failures(self):
        """Assert unobserved and abandoned replicates receive S_task=None and are not agent failures."""
        res_unobs = classify_unobserved_or_abandoned_replicate("UNOBSERVED")
        assert res_unobs.task_success is None
        assert res_unobs.task_success_reason == "UNOBSERVED_SCHEDULED_REPETITION"
        assert res_unobs.is_evaluable is False

        res_aband = classify_unobserved_or_abandoned_replicate("ABANDONED")
        assert res_aband.task_success is None
        assert res_aband.task_success_reason == "ABANDONED_EXECUTION_UNRESOLVED_AT_FINALIZATION"
        assert res_aband.is_evaluable is False


# ==============================================================================
# GROUP 5: MOCK LLM JUDGE & FIXTURE DETERMINISM TESTS
# ==============================================================================

class TestMockJudgeAndFixtures:
    """Tests for MockLLMJudge determinism and fixture generation."""

    def test_mock_judge_deterministic_repeated_calls(self):
        """Repeated invocations of MockLLMJudge produce identical responses."""
        judge = MockLLMJudge(default_scores={"correctness": 0.75, "completeness": 1.0, "coherence": 0.75, "relevance": 0.75})

        resp1 = judge.evaluate("Output text", "Prompt instruction")
        resp2 = judge.evaluate("Output text", "Prompt instruction")

        assert resp1.parsed_scores == resp2.parsed_scores
        assert resp1.raw_response == resp2.raw_response
        assert len(judge.call_history) == 2

    def test_mock_judge_controlled_failure(self):
        """Simulate failure produces is_failure=True with error message."""
        judge = MockLLMJudge(simulate_failure=True)
        resp = judge.evaluate("Output", "Prompt")
        assert resp.is_failure is True
        assert "timeout" in resp.error_message.lower()

    def test_mock_judge_malformed_response(self):
        """Simulate malformed response produces is_malformed=True with unparseable payload."""
        judge = MockLLMJudge(simulate_malformed=True)
        resp = judge.evaluate("Output", "Prompt")
        assert resp.is_malformed is True
        assert "invalid_json" in resp.raw_response
        assert resp.error_message is not None
        assert len(resp.parsed_scores) == 0
        assert len(judge.call_history) == 1

    def test_mock_judge_missing_dimension(self):
        """Simulate missing dimension omits that specific key."""
        judge = MockLLMJudge(missing_dimension="relevance")
        resp = judge.evaluate("Output", "Prompt")
        assert resp.parsed_scores["relevance"] is None
        assert resp.parsed_scores["correctness"] is not None

    def test_synthetic_task_metadata_consistency(self):
        """Synthetic task fixtures generate expected schemas."""
        task = create_synthetic_task_metadata(task_id="t042", category="CODE", complexity_level=3)
        assert task["id"] == "t042"
        assert task["category"] == "CODE"
        assert task["complexity_level"] == 3
        assert "max_words" in task["deterministic_constraints"]

