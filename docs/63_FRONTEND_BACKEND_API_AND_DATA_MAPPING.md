# AETHER — Frontend-Backend API Inventory and Data Entity Mapping

**Document Identifier:** `docs/63_FRONTEND_BACKEND_API_AND_DATA_MAPPING.md`  
**Phase:** Phase 8 Planning & Discovery  
**Title:** Comprehensive Backend API Inventory, Pydantic Schema Contracts, Database Entity Exposure, and Gap Audit  
**Status:** PROPOSED / SPECIFICATION  
**Date:** 2026-11-06  
**Auditor / Agent:** Google Antigravity Agentic IDE  
**Database:** PostgreSQL 17 (`aether_db` / `aether_test_db` on Port 5433)  
**Backend Framework:** FastAPI / SQLAlchemy / Pydantic v2  

---

## 1. Executive Summary

This deliverable provides an exhaustive technical audit of the **AETHER** backend interface layer, detailing all existing API routes, Pydantic request/response schemas, SQLAlchemy database entities, and identifying the exact missing endpoints required to power the Phase 8 frontend application.

### Key Audit Findings
1. **Existing Backend Surface:** The backend currently mounts exactly **3 endpoints**:
   - `GET /health` (App status)
   - `GET /health/database` (PostgreSQL ping)
   - `POST /api/tasks/execute` (Synchronous multi-agent execution with Phase 5 evaluation integration)
2. **Execution Schema Scope:** `POST /api/tasks/execute` returns a rich `TaskExecutionResponse`, but currently omits `selected_topology`, `decision_explanation`, and `collaboration_traces` from the top-level return model.
3. **Primary Frontend Data Gap:** The backend contains robust persistence services storing runs, agent traces, decisions, evaluations, aggregates, and historical performance records in PostgreSQL, but **lacks all REST query (`GET`) endpoints** necessary for historical browsing, task catalog exploration, run inspection, and dashboard analytics.
4. **Required Backend Expansion:** Phase 8 requires adding dedicated, read-only query endpoints without modifying previously accepted core execution logic.

---

## 2. Complete Backend API Inventory (Part 4)

### 2.1 Existing API Endpoints Audit

| Endpoint | Method | Implemented Status | Purpose | Request Schema | Response Schema | Database Dependencies | Frontend Consumer |
|:---|:---:|:---:|:---|:---|:---|:---|:---|
| `/health` | `GET` | **IMPLEMENTED** | Application availability and environment health check | None | `HealthStatusResponse` | None | System Status Page, Global Header |
| `/health/database` | `GET` | **IMPLEMENTED** | Active PostgreSQL connectivity verification (Port 5433) | None | `DatabaseHealthResponse` | Live ping query | System Status Page, Global Header |
| `/api/tasks/execute` | `POST` | **IMPLEMENTED** | Synchronous execution of multi-agent pipeline, evaluation, and feedback | `TaskExecutionRequest` | `TaskExecutionResponse` | `Task`, `ExperimentalRun`, `AgentExecutionRecord`, `PerformanceMeasurement`, `TeamSelectionDecision`, `EvaluationResult`, `TaskEvaluationAggregate`, `HistoricalPerformanceRecord` | Task Studio, Execution Monitor, Report Viewer |

---

### 2.2 Critical Missing Read/Query Endpoints Required for Frontend

To prevent frontend components from having to re-execute LLM pipelines merely to view historical records, the following read-only query routes must be implemented in Phase 8:

| Recommended Endpoint | Method | Required Status | Purpose | Query Parameters | Response Schema | Related Database Model |
|:---|:---:|:---:|:---|:---|:---|:---|
| `/api/tasks` | `GET` | **MISSING** | List all registered benchmark and custom tasks | `protocol_split`, `category`, `complexity`, `limit`, `offset` | `TaskListResponse` | `Task` |
| `/api/tasks/{task_id}` | `GET` | **MISSING** | Retrieve detailed task definition and constraints | `task_id` (UUID or task_key) | `TaskDetailResponse` | `Task` |
| `/api/benchmark/catalog` | `GET` | **MISSING** | Retrieve authoritative 60-task benchmark catalog with verification flags | `split`, `domain` | `BenchmarkCatalogResponse` | Benchmark Catalog JSON / `Task` |
| `/api/runs` | `GET` | **MISSING** | Paginated list of completed experimental runs | `condition_id`, `task_id`, `batch_id`, `status`, `limit`, `offset` | `RunListResponse` | `ExperimentalRun` |
| `/api/runs/{run_id}` | `GET` | **MISSING** | Detailed execution summary for a specific run | `run_id` (UUID) | `RunDetailResponse` | `ExperimentalRun`, `PerformanceMeasurement` |
| `/api/runs/{run_id}/traces` | `GET` | **MISSING** | Agent attempt traces, recovery events, and handoff contracts | `run_id` (UUID) | `RunTracesResponse` | `AgentExecutionRecord`, Collaboration Traces |
| `/api/runs/{run_id}/evaluation`| `GET` | **MISSING** | Qualitative rubric scores and constraint evaluation details | `run_id` (UUID) | `EvaluationDetailResponse` | `EvaluationResult` |
| `/api/decisions/{decision_id}` | `GET` | **MISSING** | Team selection decision, rule rationale, and posterior draws | `decision_id` (UUID) | `DecisionDetailResponse` | `TeamSelectionDecision`, `DecisionExplanation` |
| `/api/metrics/dashboard` | `GET` | **MISSING** | Global KPI aggregates (total runs, success rate, mean latency, token efficiency) | `time_range`, `batch_id` | `DashboardMetricsResponse` | Aggregated from `ExperimentalRun`, `EvaluationResult` |
| `/api/metrics/conditions` | `GET` | **MISSING** | Comparative summary comparing Group A vs Group B vs Group C | `batch_id`, `protocol_split` | `ConditionComparisonResponse` | `TaskEvaluationAggregate` |
| `/api/history/records` | `GET` | **MISSING** | Group C empirical performance records by evidence cell | `domain`, `complexity` | `HistoricalRecordsResponse` | `HistoricalPerformanceRecord` |
| `/api/history/snapshots` | `GET` | **MISSING** | Prequential evidence snapshot progression ($S_0 \to S_{40}$) | `watermark`, `task_id` | `SnapshotProgressionResponse` | In-memory Snapshot Engine |
| `/api/system/diagnostics` | `GET` | **MISSING** | Integrated status of Backend, PostgreSQL, and local Ollama model | None | `SystemDiagnosticsResponse` | Process checks & DB ping |

---

### 2.3 Proposed Enhancements to Existing Execution Endpoint

The existing `TaskExecutionResponse` should be non-destructively augmented with fields already calculated during pipeline execution:
```python
class TaskExecutionResponse(BaseModel):
    # Existing fields preserved
    task_id: Optional[str] = None
    run_id: Optional[str] = None
    condition_id: str = "GROUP_A"
    status: str
    total_wall_clock_ms: int
    total_tokens: Optional[int] = None
    total_prompt_tokens: Optional[int] = None
    total_completion_tokens: Optional[int] = None
    token_measurement_status: Optional[str] = "COMPLETE"
    prompt_tokens_status: Optional[str] = "COMPLETE"
    completion_tokens_status: Optional[str] = "COMPLETE"
    known_tokens_subtotal: Optional[int] = None
    final_output: Optional[str] = None
    reviewer_passed: Optional[bool] = None
    agent_outputs: List[AgentOutputSummary] = Field(default_factory=list)
    evaluation: Optional[EvaluationSummary] = None
    aggregation: Optional[TaskAggregateSummary] = None
    historical_update: Optional[HistoricalUpdateSummary] = None
    error_message: Optional[str] = None

    # Proposed Additions for Frontend Transparency:
    selected_topology: List[str] = Field(default_factory=list, description="Ordered agent display names")
    decision_id: Optional[uuid.UUID] = Field(None, description="Associated TeamSelectionDecision UUID")
    decision_rationale: Optional[str] = Field(None, description="Human-readable selection rationale")
    collaboration_traces: List[Dict[str, Any]] = Field(default_factory=list, description="Handoff traces between agents")
```

---

## 3. Database Entity to Frontend Data Mapping (Part 5)

AETHER defines 11 core SQLAlchemy entities in `backend/models.py`. The table below establishes how each model maps to frontend views, which attributes are exposed, which are computed, and how privacy/security constraints are maintained:

| SQLAlchemy Model | Frontend Views Consuming Entity | Exposed Fields | Computed / Synthesized Properties | Security & Integrity Constraints |
|:---|:---|:---|:---|:---|
| **`Task`** | Task Studio, Benchmark Catalog Browser, Run Reports | `id`, `task_key`, `title`, `prompt`, `category`, `complexity_level`, `protocol_split`, `deterministic_constraints`, `expected_output_format` | Human-review pending badge (for tasks 014, 016, 017, 018, 019, 020, 034, 040, 048, 049, 050) | Read-only; reference answers hidden during preview runs; no arbitrary SQL writes. |
| **`ExperimentalCondition`** | Task Studio, Condition Comparison, Dashboard | `id`, `name`, `description`, `historical_memory_enabled`, `selection_policy` | Condition color badges (Group A: Slate, Group B: Blue, Group C: Emerald) | Whitelisted IDs strictly enforced (`GROUP_A`, `GROUP_B`, `GROUP_C`, `CUSTOM`). |
| **`ExperimentBatch`** | Task Studio (Batch selector), Analytics Filter | `id`, `name`, `description`, `status`, `batch_sequence`, `created_at`, `closed_at` | Total runs in batch, batch completion % | Prevents execution against `CLOSED` batches. |
| **`ExperimentalRun`** | Dashboard activity feed, Execution Monitor, Run Reports | `id`, `task_id`, `condition_id`, `batch_id`, `run_number`, `status`, `model_id`, `model_quantization`, `context_window`, `temperature`, `final_output`, `started_at`, `completed_at` | Elapsed wall-clock time formatted ($s, ms$), status color badge | Secrets and internal host paths stripped; execution mode validated. |
| **`AgentExecutionRecord`** | Live Monitor, Collaboration Visualizer, Report Waterfall | `id`, `run_id`, `agent_name`, `execution_order`, `status`, `prompt_tokens`, `completion_tokens`, `latency_ms`, `error_message` | Prompt vs Completion token ratio, per-agent latency share | Token missingness preserved as null; never converted to 0. |
| **`PerformanceMeasurement`**| Telemetry cards, Report Metrics, Analytics | `total_wall_clock_ms`, `total_tokens`, `prompt_tokens_total`, `completion_tokens_total`, `agent_invocations_count`, `retry_attempts_count`, `successful_recovery`, `token_measurement_status`, `known_tokens_subtotal` | Efficiency metric $J_{\text{eff}}$, measurement completeness pill (`COMPLETE`, `PARTIAL`, `UNMEASURED`) | Decoupled Gate 5 telemetry status explicitly surfaced. |
| **`TeamSelectionDecision`** | Orchestration Page, Adaptive Intelligence | `id`, `run_id`, `task_id`, `condition_id`, `selected_topology`, `candidate_topologies`, `confidence_score`, `selection_rationale` | Topology signature string (e.g., `Researcher->Writer`), pruned agent count | Group C cold-start fallback status clearly distinguished from empirical selection. |
| **`DecisionExplanation`** | Adaptive Intelligence, Decision Drawer | `rule_rationale`, `tradeoff_analysis`, `agent_necessity_explanations`, `cold_start_status`, `fallback_reason` | Structured rule list, capability matrix | Explanations preserved verbatim without post-hoc rationalization. |
| **`HistoricalPerformanceRecord`** | Historical Analytics, Heatmap, Adaptive Deep Dive | `task_category`, `complexity_level`, `topology_signature`, `protocol_origin`, `sample_count`, `distinct_tasks`, `mean_quality_score`, `std_quality_score`, `mean_wall_clock_ms`, `mean_tokens`, `success_rate` | Empirical cell confidence tier, Bayesian shrinkage weight | Protocol split strictly `CALIBRATION`; held-out records permanently barred. |
| **`EvaluationResult`** | Evaluation Page, 4D Rubric Radar, Reports | `evaluator_type`, `rubric_quality_score`, `rubric_correctness`, `rubric_completeness`, `rubric_coherence`, `rubric_relevance`, `constraint_score`, `constraint_success`, `constraint_evaluations`, `pipeline_completion`, `task_success`, `task_success_reason`, `composite_utility` | Discrete anchor verification, task success boolean formula representation | Evaluator type strictly verified (`AUTOMATED` vs `HUMAN` vs `ADJUDICATED`). |
| **`TaskEvaluationAggregate`** | Cross-Condition Analytics, Benchmark Tables | `task_id`, `condition_id`, `repetition_count`, `task_success_rate`, `mean_quality_score`, `mean_wall_clock_ms`, `mean_tokens`, `pareto_efficiency_score`, `is_admissible_for_group_c` | Repetition completion status ($r/3$), 3-repetition barrier status badge | Read-only aggregates; updated only via atomic evaluator finalizer. |

---

## 4. Schema Contracts for Recommended New Query Endpoints

To maintain clean type safety across the TypeScript frontend and FastAPI backend, the following Pydantic schemas will be defined:

### 4.1 Task Catalog & Detail Schemas
```python
class TaskSummaryResponse(BaseModel):
    id: uuid.UUID
    task_key: str
    title: str
    category: str
    complexity_level: int
    protocol_split: str
    human_verification_pending: bool

class TaskDetailResponse(TaskSummaryResponse):
    prompt: str
    expected_output_format: Optional[str] = None
    deterministic_constraints: Dict[str, Any] = Field(default_factory=dict)
    latency_budget_ms: Optional[int] = None
    token_budget: Optional[int] = None
    created_at: datetime
```

### 4.2 Run History & Execution Schemas
```python
class RunSummaryResponse(BaseModel):
    id: uuid.UUID
    task_key: str
    condition_id: str
    run_number: int
    status: str
    wall_clock_ms: int
    total_tokens: Optional[int] = None
    token_measurement_status: str
    task_success: Optional[bool] = None
    quality_score: Optional[float] = None
    completed_at: Optional[datetime] = None

class RunDetailResponse(RunSummaryResponse):
    final_output: Optional[str] = None
    selected_topology: List[str]
    agent_executions: List[AgentOutputSummary]
    evaluation: Optional[EvaluationSummary]
    decision_rationale: Optional[str]
    barrier_status: Optional[str]
```

### 4.3 Analytics & Historical Snapshot Schemas
```python
class DashboardMetricsResponse(BaseModel):
    total_runs: int
    successful_runs: int
    global_success_rate: float
    mean_latency_ms: float
    mean_token_cost: Optional[float]
    condition_breakdown: Dict[str, Dict[str, Any]]
    system_status: str

class HistoricalEvidenceCellResponse(BaseModel):
    domain: str
    complexity_level: int
    topology_signature: str
    sample_count: int
    distinct_tasks: int
    success_rate: float
    mean_quality: float
    mean_tokens: Optional[float]
    mean_latency_ms: float
```

---

## 5. Security, Trust Boundary & Data Isolation Rules

1. **No External API Keys or Credentials:** AETHER runs exclusively on local Ollama. The frontend must never request, store, or display third-party API keys (OpenAI, Anthropic, etc.).
2. **Database Protection:** The frontend communicates solely over HTTP REST to FastAPI. Direct PostgreSQL database connections from the browser are strictly prohibited.
3. **Impersonation Prevention:** The frontend cannot submit requests with `evaluator_type="HUMAN"` or `"ADJUDICATED"` to `/api/tasks/execute`. Only `AUTOMATED` is permitted through execution endpoints.
4. **Test Database Boundary:** During testing and demonstration, frontend calls will target the isolated test database environment without writing to production `aether_db`.
5. **Research Integrity Guard:** The frontend UI must visibly warn the user if a held-out task ($k \in [41, 60]$) is selected, clearly displaying that historical learning is frozen ($S_{40}$) and feedback cannot update memory.

