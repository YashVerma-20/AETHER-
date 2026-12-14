# Document 33: Phase 6.1 Agent Capability Registry and Task Analyzer Specification

## 1. Executive Summary

This document establishes the architectural and empirical foundations for the AETHER Adaptive Decision Engine (Phase 6.1). The Adaptive Decision Engine enables dynamic multi-agent team selection (Group B heuristic rules and Group C history-informed Thompson sampling).

To support principled team selection without experimental contamination, Phase 6.1 implements two isolated subsystems:
1. **Centralized Agent Capability Registry (`backend/routing/registry.py`)**: An explicit, typed in-memory registry maintaining the operational specifications, contracts, and capability profiles of the four core AETHER agents (`Researcher`, `Analyst`, `Writer`, `Reviewer`).
2. **Deterministic Task Analyzer (`backend/routing/task_analyzer.py`)**: A deterministic analyzer that extracts domain, complexity, expected output type, and required capabilities from incoming tasks, giving absolute precedence to authoritative benchmark catalog metadata while providing transparent ambiguity tracking for custom tasks.

### Strict Research Safeguards Enforced
- **Zero Historical Contamination**: Neither the registry nor the task analyzer accesses `historical_performance_records` or empirical cell aggregates.
- **Absence of Outcome Priors**: The registry contains operational capabilities and contracts only—never arbitrary performance scores or historical win rates.
- **Preservation of Core Architecture**: The four-agent sequential pipeline remains intact as the Group A baseline control.
- **Fail-Closed Ambiguity**: Custom tasks with conflicting or sparse signals are never silently promoted to high confidence.

---

## 2. Agent Capability Registry Architecture

### 2.1 Schema Definition (`backend/routing/schemas.py`)

Each registered agent is modeled by `AgentCapabilityProfile`:

| Field | Type | Description |
|---|---|---|
| `agent_id` | `str` | Stable canonical identifier (`researcher`, `analyst`, `writer`, `reviewer`). |
| `display_name` | `str` | Human-readable name (`Researcher`, `Analyst`, `Writer`, `Reviewer`). |
| `role_description` | `str` | Core architectural role and operational responsibility. |
| `supported_domains` | `List[str]` | Benchmark domains supported (`Technical Reasoning`, `Synthesis & Summarization`, `Structured Extraction`, `Analysis & Critique`, `General`). |
| `supported_complexities` | `List[int]` | Complexity tiers supported (`[1, 2, 3]`). |
| `input_requirements` | `List[str]` | Upstream context attributes required for execution. |
| `output_contract` | `Dict[str, Any]` | JSON Schema specification for the agent's structured output. |
| `capabilities` | `List[str]` | Explicit functional competencies provided by this agent. |
| `token_weight` | `Optional[float]` | Proportional generation token consumption weight derived from baseline evidence. |
| `execution_constraints` | `Dict[str, Any]` | Timeout ceiling, max retries, and temperature settings. |
| `compatible_agents` | `List[str]` | Authorized adjacent agents in collaboration topologies. |
| `is_available` | `bool` | Operational availability flag for team composition. |

### 2.2 Core Agent Capability Profiles

The four profiles directly reflect the system prompts (`backend/agents/prompts.py`) and schemas (`backend/agents/schemas.py`) established in Phase 4:

#### 1. Researcher (`agent_id = "researcher"`)
- **Role**: Extracts verified facts, assumptions, and information gaps directly from task context without hallucination.
- **Capabilities**: `["fact_extraction", "assumption_identification", "information_gap_detection", "context_synthesis"]`.
- **Input Requirements**: `["task_prompt", "task_category", "complexity_level", "deterministic_constraints"]`.
- **Output Schema**: `ResearcherOutput` (`facts: List[str]`, `assumptions: List[str]`, `information_gaps: List[str]`, `research_summary: str`).
- **Token Weight**: `0.22` (Empirical baseline share: ~20–25% of generated tokens).
- **Compatible Adjacent Agents**: `["analyst", "writer"]`.

#### 2. Analyst (`agent_id = "analyst"`)
- **Role**: Evaluates technical implications, trade-offs, supported conclusions, and strategic guidance for the writer.
- **Capabilities**: `["implication_analysis", "tradeoff_evaluation", "deductive_reasoning", "recommendation_generation"]`.
- **Input Requirements**: `["facts", "assumptions", "information_gaps", "research_summary", "task_prompt"]`.
- **Output Schema**: `AnalystOutput` (`implications: List[str]`, `tradeoffs: List[str]`, `supported_conclusions: List[str]`, `speculative_points: List[str]`, `analytical_recommendation: str`).
- **Token Weight**: `0.28` (Empirical baseline share: ~25–30% of generated tokens).
- **Compatible Adjacent Agents**: `["researcher", "writer"]`.

#### 3. Writer (`agent_id = "writer"`)
- **Role**: Synthesizes findings into a coherent, structured, constraint-compliant final deliverable.
- **Capabilities**: `["content_synthesis", "formatting", "constraint_compliance", "technical_writing"]`.
- **Input Requirements**: `["facts", "analytical_recommendation", "task_prompt", "deterministic_constraints"]`.
- **Output Schema**: `WriterOutput` (`title: str`, `content: str`, `key_takeaways: List[str]`, `format_applied: str`).
- **Token Weight**: `0.35` (Empirical baseline share: ~30–40% of generated tokens; primary output author).
- **Compatible Adjacent Agents**: `["researcher", "analyst", "reviewer"]`.

#### 4. Reviewer (`agent_id = "reviewer"`)
- **Role**: Critically audits deliverable against constraints, correctness, completeness, and consistency to determine explicit pass/fail verdict.
- **Capabilities**: `["rubric_evaluation", "constraint_verification", "defect_detection", "quality_assessment"]`.
- **Input Requirements**: `["writer_output", "task_prompt", "facts", "deterministic_constraints"]`.
- **Output Schema**: `ReviewerOutput` (`passed: bool`, `rubric_assessment: RubricAssessment`, `issues_detected: List[str]`, `review_summary: str`).
- **Token Weight**: `0.15` (Empirical baseline share: ~15–20% of generated tokens).
- **Compatible Adjacent Agents**: `["writer"]`.

Sum of baseline token weights: $0.22 + 0.28 + 0.35 + 0.15 = 1.00$.

---

## 3. Deterministic Task Analyzer Architecture

### 3.1 Dual-Priority Analysis Pipeline

The `TaskAnalyzer` operates via a two-tier resolution hierarchy:

```
                         [ Task Analysis Request ]
                                    │
                       Is task_key or task_id in 
                     Benchmark Catalog / DB Task?
                                  /   \
                                YES    NO
                                /       \
           [ Priority 1: AUTHORITATIVE ]  [ Priority 2: DETERMINISTIC INFERENCE ]
           ─────────────────────────────  ──────────────────────────────────────
           • Domain from Catalog          • Lexical Regex Pattern Scoring
           • Complexity Tier from Catalog • Structural Complexity Matrix
           • Constraints from Catalog     • Output Type Inference
           • Confidence = 1.00            • Explicit Ambiguity Detection
           • Ambiguities = []             • Confidence Bounded (0.30 - 0.85)
```

### 3.2 Authoritative Benchmark Precedence (Priority 1)
When a task references a pre-registered benchmark task (`task_key` matching `AETHER-TASK-001` through `AETHER-TASK-060` or registered DB task):
- Domain, complexity level, and deterministic constraints are retrieved directly from the verified catalog metadata (`metadata/benchmark_catalog_v1.0.json`).
- Analysis confidence is set to `1.00` (absolute empirical certainty).
- Ambiguities list is strictly empty (`[]`).
- Metadata source is stamped `"BENCHMARK_CATALOG"`.

### 3.3 Transparent Custom Task Analysis (Priority 2)
For ad-hoc or uncataloged prompts:
1. **Domain Classification**:
   - Matches regex patterns across the 4 benchmark domains (`Technical Reasoning`, `Structured Extraction`, `Synthesis & Summarization`, `Analysis & Critique`).
   - If keyword counts are tied or zero, the analyzer logs an explicit ambiguity (`"Conflicting domain indicators"` or `"No domain-specific keyword signals matched"`) and penalizes confidence.
2. **Complexity Classification**:
   - Evaluates a deterministic structural matrix combining character length, constraint schema density, presence of code blocks (` ``` `), and mathematical expressions (`$`, `\(`, arithmetic operators).
   - If indicators conflict (e.g., short prompt with high constraint count), the conflict is logged in `ambiguities` and confidence is discounted.
3. **Output Type Inference**:
   - Maps explicit format tokens to standard classes: `JSON_OBJECT`, `TABULAR_DATA`, `MARKDOWN_DOCUMENT`, `CODE_IMPLEMENTATION`, or `STRUCTURED_REPORT`.
4. **Required Capabilities Derivation**:
   - Maps inferred domain and complexity to foundational capabilities (e.g., `Technical Reasoning` $\rightarrow$ `deductive_reasoning`, `fact_extraction`, `technical_writing`).
5. **Confidence Ceiling**:
   - Unverified custom tasks have a strict confidence ceiling of `0.85`. Confidence discounts apply cumulatively down to a floor of `0.30`. Uncertain tasks are never falsely represented as high-confidence.

---

## 4. Concurrency Safety of the 3-Repetition Ceiling

Under the AETHER research protocol, each task-condition cell is strictly limited to $R = 3$ technical replicates. Milestone 1.2 and Phase 6.1 implement multi-layered defenses against race conditions:

### 4.1 Defense-in-Depth Mechanisms
1. **Pipelined Cell Pre-Check**: Checks `completed_runs >= 3` at request acceptance. Once 3 completed runs exist, subsequent requests fail immediately with `HTTP 409 Conflict`.
2. **Post-Execution Allocation Ceiling**: Immediately prior to inserting `ExperimentalRun`, `run_number = existing_runs_count + 1` is evaluated. If `run_number > 3`, the request raises `HTTP 409 Conflict`.
3. **Database Uniqueness Constraint**: The PostgreSQL table `experimental_runs` maintains a unique composite index:
   `Index("ix_runs_task_condition_runnum", "task_id", "condition_id", "run_number", unique=True)`
   This guarantees that two identical `run_number` entries for the same cell can never be committed simultaneously.
4. **Integrity Conflict Translation**: Any concurrent database commit attempting to create a colliding `run_number` trips the unique index, triggering an `IntegrityError` that is caught, rolled back, and translated to `HTTP 409 Conflict`.

### 4.2 Concurrency Verification
Validated via automated tests in `backend/tests/test_routing_registry_and_task_analyzer.py`:
- `test_three_repetition_limit_safe_under_concurrent_requests`: 4 concurrent requests against an already-full cell ($R=3$) all received `HTTP 409 Conflict`. Database record count remained exactly 3.
- `test_multi_session_concurrency_blocks_duplicate_or_excess_runs`: Two independent database sessions racing across threads to insert the 3rd run: exactly one session succeeded (`SUCCESS`), the racing session was rejected (`INTEGRITY_CONFLICT`), and final database records were strictly `[1, 2, 3]`.

---

## 5. Audit of Previous Milestone Test-Count Discrepancies

The user prompt noted test-count differences between historical log references and the Milestone 1.2 completion report:
- Historical worker: 25 vs 14
- Persistence services: 25 vs 12
- Database isolation: 18 vs 6
- Telemetry consistency: 12 vs 11

### Investigation Findings
An exhaustive inspection of the actual test files on disk revealed:

| Test File | Actual Tests in File | Milestone 1.2 Reported | Root Cause of Discrepancy |
|---|---|---|---|
| `backend/tests/test_historical_worker.py` | **25 tests** | 14 | Clerical transcription transposition: the report author accidentally entered `14` (the test count of `test_integration_safety_and_consistency.py`, which immediately preceded it). |
| `backend/tests/test_persistence_services.py` | **25 tests** | 12 | Clerical transcription transposition: the report author entered `12` (the test count of `test_telemetry_consistency.py`). |
| `backend/tests/test_database_isolation.py` | **18 tests** | 6 | Clerical transcription error: entered `6` instead of `18`. |
| `backend/tests/test_telemetry_consistency.py` | **12 tests** | 11 | Clerical transposition: entered `11` (the test count of `test_baseline_pipeline.py`). |

### Verification of Test Integrity
- **Zero Tests Deleted**: No tests were removed, commented out, or disabled.
- **Zero Coverage Lost**: All 25 historical worker tests, all 25 persistence service tests, all 18 database isolation tests, and all 12 telemetry consistency tests were present, executed, and passed.
- **Current Total Backend Test Count**: With the 18 new Phase 6.1 tests, the total backend suite stands at **193 tests passed** in 2.10s.

---

## 6. Test Suite and Verification

The Phase 6.1 additions are validated by 18 dedicated tests in [`backend/tests/test_routing_registry_and_task_analyzer.py`](file:///d:/AETHER/backend/tests/test_routing_registry_and_task_analyzer.py):

| Test Case | Scope | Outcome |
|---|---|---|
| `test_registry_completeness` | Registry completeness (4 approved agents) | **PASSED** |
| `test_stable_agent_identifiers` | Canonical IDs (`researcher`, `analyst`, `writer`, `reviewer`) | **PASSED** |
| `test_valid_domain_and_complexity_declarations` | Domain & complexity support across all agents | **PASSED** |
| `test_input_and_output_contracts_defined` | Contract specifications and JSON schemas | **PASSED** |
| `test_token_weights_sum_to_one` | Empirical token consumption weights ($\sum w_i = 1.0$) | **PASSED** |
| `test_capability_validation_and_unsupported_rejection` | Capability queries and unsupported capability rejections | **PASSED** |
| `test_agent_compatibility_check` | Directed team sequence validation | **PASSED** |
| `test_registry_contains_no_historical_or_outcome_data` | Absence of historical success rates or win scores | **PASSED** |
| `test_benchmark_metadata_precedence` | Benchmark catalog precedence (Confidence = 1.0, 0 ambiguities) | **PASSED** |
| `test_custom_task_technical_reasoning` | Deterministic Technical Reasoning classification | **PASSED** |
| `test_custom_task_structured_extraction` | Deterministic Structured Extraction classification | **PASSED** |
| `test_custom_task_synthesis_summarization` | Deterministic Synthesis & Summarization classification | **PASSED** |
| `test_custom_task_analysis_critique` | Deterministic Analysis & Critique classification | **PASSED** |
| `test_ambiguous_custom_task_handling` | Conflicting keywords flag ambiguity and reduce confidence | **PASSED** |
| `test_missing_constraints_and_vague_prompt` | Missing constraints/vague prompt handling | **PASSED** |
| `test_no_historical_memory_access_during_analysis` | Verifies zero calls to historical worker during analysis | **PASSED** |
| `test_three_repetition_limit_safe_under_concurrent_requests` | 4 concurrent requests against full cell rejected with 409 | **PASSED** |
| `test_multi_session_concurrency_blocks_duplicate_or_excess_runs` | Multi-session race cleanly blocks duplicate run 3 | **PASSED** |

Full suite regression: **193 of 193 passed in 2.10s**.

