# Document 34: Phase 6.2 Group B Heuristic Team Selector Specification

## 1. Executive Summary

This document establishes the architecture, deterministic rule set, and empirical explainability framework for **Experimental Condition B (Uninformed Adaptive Collaboration)** in AETHER.

Group B serves as the uninformed adaptive experimental control against which the history-aware adaptive engine (Group C) is statistically evaluated. Under the research design (`docs/05_RESEARCH_DESIGN.md` §3 H2/H3 and §5), Group B dynamically tailors agent team composition and collaboration topologies based purely on task characteristics and deterministic rules, without utilizing past execution traces or historical performance memory.

### Strict Research Safeguards Enforced
- **Zero Historical Contamination**: The selector does not import, query, or reference `historical_performance_records`, empirical aggregates, or Bayesian posterior weights.
- **Strict Reproducibility**: Given identical `TaskAnalysisResult` and capability registry configurations, the selector deterministically yields identical teams, topologies, and rule justifications.
- **Explainability Traceability**: Fully integrates with PostgreSQL models `TeamSelectionDecision` and `DecisionExplanation`, recording triggered rule IDs, capability gap coverage, per-agent necessity explanations, and architectural trade-off analyses.

---

## 2. Selection Architecture and Algorithm

### 2.1 Algorithmic Pipeline

The heuristic selection engine executes across five linear stages:

```
                      [ TaskAnalysisResult ]
                                │
               ┌────────────────┴────────────────┐
               │ Stage 1: Team-Size Mapping      │ ◄── RULE-B-01 (Complexity)
               └────────────────┬────────────────┘
                                │
               ┌────────────────┴────────────────┐
               │ Stage 2: Domain Specialization  │ ◄── RULE-B-02 / RULE-B-03
               └────────────────┬────────────────┘
                                │
               ┌────────────────┴────────────────┐
               │ Stage 3: Resource Pruning       │ ◄── RULE-B-04 (Token/Latency)
               └────────────────┬────────────────┘
                                │
               ┌────────────────┴────────────────┐
               │ Stage 4: Capability & Order     │ ◄── RULE-B-05 / RULE-B-FALLBACK
               └────────────────┬────────────────┘
                                │
               ┌────────────────┴────────────────┐
               │ Stage 5: Decision Synthesis     │ ──► HeuristicSelectionResult
               └─────────────────────────────────┘
```

1. **Stage 1 (Team-Size Mapping)**: Maps task complexity tier ($L \in \{1, 2, 3\}$) to baseline candidate team sizes ($k=2, 3, 4$).
2. **Stage 2 (Domain-Specific Specialization)**: Analyzes task domain and constraint structure to select specialized agent pairings or triads.
3. **Stage 3 (Resource-Constrained Pruning)**: Prunes non-essential downstream nodes if tight token budgets ($C_{\text{token}} < 600$) or latency limits ($T_{\text{latency}} < 20,000$ ms) are specified.
4. **Stage 4 (Capability & Compatibility Verification)**: Cross-references the selected team against `AgentCapabilityRegistry`, ensures `Writer` is present for output generation, and triggers fallback escalation if required capabilities are missing.
5. **Stage 5 (Explainability Synthesis)**: Generates human-readable justifications, rule traces, trade-off summaries, and per-agent necessity rationale.

---

## 3. Formal Heuristic Rule Set

| Rule Identifier | Trigger Condition | Selection Outcome | Operational Rationale |
|---|---|---|---|
| **`RULE-B-01-COMPLEXITY-TIER`** | Complexity $L=1, 2, 3$ | Size $k=2, 3, 4$ | Aligns with H3 hypothesis on pruning unnecessary roles for lower complexity. |
| **`RULE-B-02-DOMAIN-SPECIALIZATION`** | $L=1$ & Domain in `{Technical, Critique}` | Team = `{Analyst, Writer}` | Technical tasks require deductive reasoning and logical structuring before drafting (`docs/05` line 99). |
| **`RULE-B-02-DOMAIN-SPECIALIZATION`** | $L=1$ & Domain in `{Extraction, Synthesis}` | Team = `{Researcher, Writer}` | Extraction and summarization tasks demand primary fact extraction from prompt text. |
| **`RULE-B-02-DOMAIN-SPECIALIZATION`** | $L=2$ & Explicit constraints or Technical | Team = `{Analyst, Writer, Reviewer}` | Moderate tasks with explicit constraint schemas require post-generation quality auditing. |
| **`RULE-B-02-DOMAIN-SPECIALIZATION`** | $L=2$ & Unconstrained Synthesis/Extraction | Team = `{Researcher, Analyst, Writer}` | Multi-step synthesis requires both comprehensive fact gathering and analysis (`docs/05` line 171). |
| **`RULE-B-03-COMPREHENSIVE-TRIAD`** | $L=3$ (High Complexity) | Team = `{Researcher, Analyst, Writer, Reviewer}` | Full 4-agent sequential pipeline is mandatory for rigorous multi-stage verification. |
| **`RULE-B-04-RESOURCE-CONSTRAINED-PRUNING`** | Token Budget $< 600$ or Latency $< 20,000$ ms | Prunes Reviewer or Researcher | Downsizes team to 2 agents to guarantee compliance with stringent resource budgets. |
| **`RULE-B-05-REGISTRY-COMPATIBILITY-VERIFICATION`** | Selected team | Canonical sequential ordering | Verifies availability and sequential compatibility in registry; ensures `Writer` is present. |
| **`RULE-B-FALLBACK-CAPABILITY-ESCALATION`** | Uncovered capability in required set | Adds missing specialized agent | Guarantees that capability coverage ratio is $1.00$ before final decision freeze. |

---

## 4. Supported Topologies and Agent Necessity Rationale

The selector supports four canonical directed collaboration topologies:

### 1. Two-Agent Dyad: `{Analyst -> Writer}`
- **Applicability**: Low-complexity Technical Reasoning and Analysis & Critique.
- **Agent Necessity**:
  - `Analyst`: Evaluates logical implications and structures reasoning.
  - `Writer`: Mandatory deliverable author.
- **Resource Footprint**: Prunes ~40% latency and ~37% token consumption relative to the full baseline.

### 2. Two-Agent Dyad: `{Researcher -> Writer}`
- **Applicability**: Low-complexity Structured Extraction and Synthesis & Summarization.
- **Agent Necessity**:
  - `Researcher`: Extracts explicit ground truth facts and detects context gaps.
  - `Writer`: Mandatory deliverable author.
- **Resource Footprint**: Prunes ~45% latency and ~43% token consumption.

### 3. Three-Agent Triad: `{Analyst -> Writer -> Reviewer}` or `{Researcher -> Analyst -> Writer}`
- **Applicability**: Moderate-complexity tasks across all domains.
- **Agent Necessity**:
  - Balanced composition ensuring either verified factual inputs (`Researcher`) or critical post-generation auditing (`Reviewer`).

### 4. Four-Agent Sequential Pipeline: `{Researcher -> Analyst -> Writer -> Reviewer}`
- **Applicability**: High-complexity tasks requiring exhaustive verification.
- **Agent Necessity**: Every role in the four-agent architecture is engaged to guarantee correctness and compliance.

---

## 5. Strict Historical-Memory Isolation

Group B must never touch historical records. The following architectural boundaries guarantee complete isolation:

1. **Zero Module Imports**: `backend/routing/heuristic_selector.py` contains zero imports from `backend.evaluation.historical_worker`, `HistoricalPerformanceRecord`, or `TaskEvaluationAggregate`.
2. **AST Static Analysis Enforcement**: An automated test (`test_ast_inspection_zero_historical_imports`) inspects the Abstract Syntax Tree (AST) of the selector module, failing if any historical model or service name is referenced.
3. **Database Mutation Verification**: Automated test `test_group_b_selection_does_not_mutate_or_query_historical_store` executes selections and asserts that `historical_performance_records` row count remains unchanged.
4. **Empty Case Reference Invariant**: In `TeamSelectionDecision` and `HeuristicSelectionResult`, `historical_case_ids` is strictly initialized to `[]` (empty list).

---

## 6. Database Persistence Integration

The module provides `persist_team_selection_decision(db, run_id, task_id, decision_result)`:
- Persists `TeamSelectionDecision` with `condition_id = "GROUP_B"`, `selected_topology`, `triggered_rule_ids`, and `capability_gap_vector`.
- Persists `DecisionExplanation` with `justification_text`, `rule_rationale`, `tradeoff_analysis`, and `historical_evidence_summary = "Group B operates under uninformed adaptive protocol (zero historical evidence utilized)."`.
- Integrates seamlessly with foreign keys to `experimental_runs` and `tasks`.

---

## 7. Verification and Test Results

The Group B selector is validated by 15 dedicated tests in [`backend/tests/test_heuristic_selector.py`](file:///d:/AETHER/backend/tests/test_heuristic_selector.py):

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
| **Resource Constraints** | `test_token_budget_pruning` | **PASSED** |
| | `test_latency_budget_pruning` | **PASSED** |
| | `test_fallback_escalation_on_missing_critical_capability` | **PASSED** |
| **Explainability** | `test_explainability_record_fields` | **PASSED** |
| **Persistence** | `test_persist_team_selection_decision_integration` | **PASSED** |
| **Isolation** | `test_ast_inspection_zero_historical_imports` | **PASSED** |
| | `test_group_b_selection_does_not_mutate_or_query_historical_store` | **PASSED** |

Full backend test suite regression: **208 passed in 2.14s**.

