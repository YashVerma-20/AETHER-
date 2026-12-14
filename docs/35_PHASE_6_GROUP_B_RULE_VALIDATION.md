# Document 35: Phase 6.2.1 Group B Heuristic Rule Validation and Research Alignment

## 1. Executive Summary

This document presents the formal audit of the Group B Heuristic Team Selection Engine implemented in Phase 6.2 (`backend/routing/heuristic_selector.py`). 

The objective of Phase 6.2.1 is to establish complete scientific rigor, rule traceability, and capability-coverage guarantees for Experimental Condition B (Uninformed Adaptive Collaboration) prior to authorizing the implementation of Group C (Phase 6.3).

### Key Audit Findings
1. **Rule Classification Clarity**: All selection rules have been audited and explicitly categorized into:
   - *Explicitly Approved Research Rules*: Grounded in `docs/05_RESEARCH_DESIGN.md` and frozen specifications.
   - *Engineering Architecture Rules*: Required to implement registry validation, sequential ordering, and fallback safety.
   - *Provisional Operational Heuristics*: Practical team-size mappings and resource pruning thresholds that require explicit labeling as provisional pending empirical calibration.
2. **Capability-Coverage Integrity**: The engine has been audited and updated to ensure that if a task requires an unsupported capability, the selector **never silently claims 100% coverage**. It returns an explicit unresolved capability gap (`has_unresolved_gaps = True`, `coverage_ratio < 1.0`, `uncovered_capabilities`).
3. **Decoupled Decision Lifecycle**: `HeuristicSelectionResult` cleanly handles pre-run generation (`run_id = None`), while `persist_team_selection_decision` enforces non-nullable database foreign key requirements without inventing synthetic run IDs.
4. **Historical Isolation Confirmed**: AST static analysis and database mutation tests verify that Group B maintains zero imports, queries, or modifications to `historical_performance_records` or Bayesian posteriors.

---

## 2. Rule Traceability Audit

| Rule Identifier | Implementation Mechanism | Explicitly Specified in Approved Research? | Source Reference | Classification & Research Status |
|---|---|---|---|---|
| **`RULE-B-01-COMPLEXITY-TIER`** | Maps Complexity Tier 1 $\rightarrow$ 2 agents, Tier 2 $\rightarrow$ 3 agents, Tier 3 $\rightarrow$ 4 agents. | **No** (Hypothesis 3 states roles may be pruned for complexity $\le 2$, but exact 2/3/4 step sizes were proposed in roadmap). | `docs/05_RESEARCH_DESIGN.md` §3 (H3); `docs/29_EOD_COMPLETION_EXECUTION_PLAN.md` §Phase 6 | **Provisional Operational Heuristic** (Labeled provisional; requires project owner approval). |
| **`RULE-B-02-DOMAIN-SPECIALIZATION`** | Low complexity: `{Analyst, Writer}` for Technical/Critique; `{Researcher, Writer}` for Extraction/Synthesis. Moderate: `{Analyst, Writer, Reviewer}` for verified tasks; `{Researcher, Analyst, Writer}` for synthesis. | **Partial** (`{Analyst, Writer}` and `{Researcher, Analyst, Writer}` are explicitly cited as target topologies, but specific domain assignment branches are engineering design choices). | `docs/05_RESEARCH_DESIGN.md` §3 (line 99), §5 (line 171) | **Engineering Design Decision** (Grounded in approved candidate topologies; domain branch logic is implementation design). |
| **`RULE-B-03-COMPREHENSIVE-TRIAD`** | Mandates full 4-agent sequential pipeline `{Researcher, Analyst, Writer, Reviewer}` for High Complexity ($L=3$). | **Yes** (Identical to approved Group A baseline pipeline). | `docs/05_RESEARCH_DESIGN.md` §5; `docs/12_PHASE_5_EVALUATION_SPECIFICATION.md` §1 | **Explicitly Approved Baseline Fallback** (Fully aligned with frozen methodology). |
| **`RULE-B-04-RESOURCE-CONSTRAINED-PRUNING`** | Prunes non-essential downstream nodes if `token_budget < 600` or `latency_budget_ms < 20,000`. | **No** (Research design specifies target percentage reductions, e.g. $\ge 30\%$ latency, $\ge 35\%$ tokens, but no static absolute thresholds). | `docs/05_RESEARCH_DESIGN.md` §3 (H3) | **Provisional Operational Heuristic** (Configurable, explicitly versioned, not empirically calibrated). |
| **`RULE-B-05-REGISTRY-COMPATIBILITY-VERIFICATION`** | Verifies agent availability, enforces `Writer` presence, and validates sequential pipeline compatibility via registry. | **Yes** (Required by core four-agent architectural constraints). | `docs/05_RESEARCH_DESIGN.md` §2; `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md` §2 | **Engineering Architecture Rule** (Enforces architectural contracts and system invariants). |
| **`RULE-B-FALLBACK-CAPABILITY-ESCALATION`** | Escalates team with registered agents when initial heuristic team lacks a required task capability. | **Yes** (Prevents executing teams with known capability deficiencies). | `docs/05_RESEARCH_DESIGN.md` §3 (H4 capability gap vectors) | **Engineering Safety Rule** (Fail-safe mechanism; reports unresolved gaps if no registered agent provides the capability). |

---

## 3. Complexity-to-Team-Size Mapping Audit

### 3.1 Research Basis vs. Operational Choice
In `docs/05_RESEARCH_DESIGN.md` (§3, Hypothesis 3):
> *"For tasks classified as Low or Moderate complexity (complexity $\le 2$), adaptive pruning of unnecessary agent roles (e.g., executing `{Analyst, Writer}` instead of the full pipeline) yields substantial reductions in wall-clock latency and token consumption without statistically significant degradation in task quality."*

The approved research specification establishes:
1. Low and Moderate complexity tasks are eligible for adaptive role pruning.
2. High complexity tasks ($L=3$) require comprehensive multi-agent execution.
3. Topologies such as `{Analyst, Writer}` (size 2) and `{Researcher, Analyst, Writer}` (size 3) are valid candidate configurations.

However, the rigid monotonic mapping:
- Tier 1 (Low) = exactly 2 agents
- Tier 2 (Moderate) = exactly 3 agents
- Tier 3 (High) = exactly 4 agents

was formulated in `docs/29_EOD_COMPLETION_EXECUTION_PLAN.md` (§Phase 6) as an operational implementation guideline. It is **not** a frozen empirical finding or an invariant mandated by Documents 12–18.

### 3.2 Methodological Status and Governance
- **Classification**: Retained as a **Provisional Operational Heuristic**.
- **Traceability**: Decisions log `RULE-B-01-COMPLEXITY-TIER` with explicit provisional status:
  `"RULE-B-01 [PROVISIONAL]: Complexity tier X maps to provisional target team size of Y agents..."`.
- **Limitation**: This mapping is a heuristic baseline control. It does not claim empirical optimality; its purpose is to provide a fixed, reproducible comparison baseline against Group C's data-driven Thompson sampling.

---

## 4. Resource Threshold Audit

### 4.1 Threshold Provenance
The initial selector implementation introduced two resource pruning cutoffs:
1. `token_budget < 600`: Prunes non-author roles.
2. `latency_budget_ms < 20,000`: Prunes the Reviewer node.

**Audit Finding**: Neither threshold appears in the frozen research specifications (Documents 12–18) or Document 05. Document 05 defines proportional reduction targets ($\ge 30\%$ latency, $\ge 35\%$ tokens), but does not mandate fixed numeric ceilings.

### 4.2 Hardened Implementation and Configuration
In Phase 6.2.1, resource thresholds have been refactored to prevent ungrounded claims:
1. **Explicit Constants**:
   ```python
   DEFAULT_TOKEN_BUDGET_PRUNE_THRESHOLD = 600
   DEFAULT_LATENCY_BUDGET_PRUNE_THRESHOLD_MS = 20000
   ```
2. **Exposed Configuration**: `HeuristicTeamSelector` accepts custom thresholds in `__init__`, allowing experimental manipulation without code changes.
3. **Decision Audit Metadata**: Every decision records the exact threshold configuration evaluated:
   ```json
   "resource_thresholds_applied": {
       "token_budget_prune_threshold": 600,
       "latency_budget_prune_threshold_ms": 20000,
       "status": "PROVISIONAL_OPERATIONAL_HEURISTIC",
       "evaluated_token_budget": null,
       "evaluated_latency_budget_ms": null
   }
   ```
4. **Missing Budget Safety**: If `token_budget` or `latency_budget_ms` is `None` (the default for standard benchmark tasks), resource pruning rules **never fire**. Verified by automated test `test_missing_resource_constraints_do_not_trigger_pruning`.

---

## 5. Capability Coverage and Fallback Audit

### 5.1 Fallback Guarantee
Phase 6.2.1 audits the capability verification stage:
- The selector compares `task_analysis.required_capabilities` against the union of capabilities provided by the selected agents.
- If a capability is missing, `RULE-B-FALLBACK-CAPABILITY-ESCALATION` attempts to escalate the team by querying `registry.get_agents_by_capability(cap)`.
- **Unresolved Gap Protection**: If a required capability cannot be provided by any available registered agent (e.g. an unsupported capability like `"impossible_quantum_solver"` or an agent is disabled):
  - `has_unresolved_gaps` is set to `True`.
  - `coverage_ratio` reflects the actual partial ratio ($< 1.00$).
  - `uncovered_capabilities` lists the exact missing competencies.
  - The selector **never silently claims 100% coverage**.
  - `tradeoff_analysis` explicitly alerts to unresolved capability gaps.

### 5.2 Writer Presence Enforcement
The `Writer` agent is responsible for synthesizing structured deliverables. The selector guarantees `Writer` presence in any team configured for tasks requiring deliverable synthesis, while verifying that `Writer` is active and available in the capability registry.

---

## 6. Strict Historical Isolation Verification

The uninformed adaptive experimental condition (Group B) must maintain absolute separation from historical experience stores.

### 6.1 Architectural Isolation Guarantees
1. **Zero Module Imports**: `backend/routing/heuristic_selector.py` contains zero imports from `backend.evaluation.historical_worker`, `HistoricalPerformanceRecord`, or `TaskEvaluationAggregate`.
2. **Automated AST Static Analysis**: Test `test_ast_inspection_zero_historical_imports` parses the Abstract Syntax Tree of the selector module, asserting that forbidden historical modules or functions are never imported.
3. **Database Immutability**: Test `test_group_b_selection_does_not_mutate_or_query_historical_store` asserts that executing Group B selections performs zero queries or row modifications against `historical_performance_records`.
4. **Zero Historical Cases**: In `TeamSelectionDecision`, `historical_case_ids` is strictly initialized to `[]` (empty list).

---

## 7. Decision Lifecycle and Explainability

### 7.1 Decoupled Lifecycle for `run_id`
In multi-agent workflows, team selection logically precedes run creation:
1. `HeuristicSelectionResult.run_id`: Can be `None` when a team is selected during pre-execution planning.
2. `persist_team_selection_decision`: Once an `ExperimentalRun` is created in PostgreSQL, `persist_team_selection_decision(db, task_id, decision_result, run_id=run.id)` persists the relational records.
3. If an attempt is made to persist a decision without a valid `run_id`, the function raises an explicit `ValueError` rather than inventing an ungrounded synthetic UUID, preserving foreign key integrity.

### 7.2 Decision Record Schema Compliance
Every persisted decision populates:
- `TeamSelectionDecision`: `id`, `run_id`, `task_id`, `condition_id="GROUP_B"`, `selected_topology`, `candidate_topologies`, `capability_gap_vector`, `triggered_rule_ids`, `confidence_score`, `latency_estimate_ms`.
- `DecisionExplanation`: `decision_id`, `justification_text`, `rule_rationale`, `tradeoff_analysis`, `historical_evidence_summary="Group B operates under uninformed adaptive protocol (zero historical evidence utilized)."`.

---

## 8. Verification and Test Results

Phase 6.2.1 is validated by 19 tests in [`backend/tests/test_heuristic_selector.py`](file:///d:/AETHER/backend/tests/test_heuristic_selector.py):

| Test Category | Test Name | Outcome |
|---|---|---|
| **Determinism** | `test_deterministic_repeated_selection` | **PASSED** |
| **Domain & Complexity** | `test_low_complexity_technical_reasoning` | **PASSED** |
| | `test_low_complexity_structured_extraction` | **PASSED** |
| | `test_low_complexity_synthesis_summarization` | **PASSED** |
| | `test_low_complexity_analysis_critique` | **PASSED** |
| | `test_moderate_complexity_with_verification_constraints` | **PASSED** |
| | `test_moderate_complexity_synthesis_without_strict_verification` | **PASSED** |
| | `test_high_complexity_full_pipeline` | **PASSED** |
| **Resource Thresholds** | `test_token_budget_pruning` | **PASSED** |
| | `test_latency_budget_pruning` | **PASSED** |
| | `test_missing_resource_constraints_do_not_trigger_pruning` | **PASSED** |
| **Capability & Fallback** | `test_fallback_escalation_on_missing_critical_capability` | **PASSED** |
| | `test_unsupported_capability_explicit_unresolved_gap` | **PASSED** |
| | `test_unavailable_agent_in_registry_skipped` | **PASSED** |
| | `test_lifecycle_run_id_optional_in_decision_required_in_db` | **PASSED** |
| **Explainability** | `test_explainability_record_fields` | **PASSED** |
| **Persistence** | `test_persist_team_selection_decision_integration` | **PASSED** |
| **Historical Isolation** | `test_ast_inspection_zero_historical_imports` | **PASSED** |
| | `test_group_b_selection_does_not_mutate_or_query_historical_store` | **PASSED** |

Full backend test suite regression: **212 of 212 tests passed in 2.02s** on `aether_test_db`.

---

## 9. Items Requiring Project Owner Review

The following items are explicitly surfaced for owner review before Phase 6.3:
1. **Approval of Provisional Team-Size Mapping**: Confirm retention of the monotonic mapping (Low $\rightarrow$ 2, Moderate $\rightarrow$ 3, High $\rightarrow$ 4) as the Group B heuristic baseline.
2. **Approval of Provisional Resource Ceilings**: Confirm provisional status for token cutoff ($600$) and latency cutoff ($20,000$ ms) pending Phase 2/4 empirical baseline calibration.
3. **Authorization to Implement Phase 6.3**: Proceed to implement the Group C History-Informed Adaptive Selector (Thompson Sampling / Pareto optimization with cold-start fallback).

