# AETHER — Phase 4 Baseline Multi-Agent System Report

**Document ID:** AETHER-REP-004  
**Version:** 1.0 (Phase 4 Baseline)  
**Status:** Approved Implementation Report  
**Active Phase:** Phase 4 (Baseline Multi-Agent System)  
**Experimental Condition:** Group A (Fixed Baseline Pipeline)  
**Pipeline Topology:** `Researcher -> Analyst -> Writer -> Reviewer`  

---

## 1. Executive Summary

Phase 4 establishes the first working multi-agent collaboration workflow for AETHER. In strict accordance with the approved research design (`05_RESEARCH_DESIGN.md`) and agent specifications (`06_AGENT_SPECIFICATIONS.md`), the implementation delivers:
1. **Four Specialised Agents:** Independent system instructions, input/output schemas, and roles (Researcher, Analyst, Writer, Reviewer).
2. **LangGraph StateGraph Orchestration:** A linear, deterministic execution graph with typed shared state (`PipelineState`), robust parsing of structured JSON outputs, graceful error handling, and zero infinite loops.
3. **Local LLM Runtime:** Sequential CPU execution on the verified local `qwen2.5:7b` (Q4_K_M) model via Ollama at `http://127.0.0.1:11434` with zero external API calls or commercial costs (₹0 budget preserved).
4. **FastAPI Task Execution Endpoint:** `POST /api/tasks/execute` accepting tasks, invoking the LangGraph pipeline, recording high-resolution timers and token usage, and returning structured agent outputs.
5. **PostgreSQL Relational Persistence:** Fully mapped persistence into the existing 8-table schema in `aether_db` on port 5433 (Task, ExperimentalRun under Group A, AgentExecutionRecord for all 4 nodes, PerformanceMeasurement, TeamSelectionDecision, and DecisionExplanation).
6. **Empirical Verification:** 17 comprehensive automated unit and integration tests passing (100%), followed by live end-to-end integration runs on the physical host machine against local Ollama.

---

## 2. Agent Specifications & Output Schemas

Each agent is logically isolated and receives only the context required for its analytical role:

### 2.1 Researcher Agent
- **Role:** Extract verified facts directly from prompt context, identify explicit assumptions, and flag missing information or ambiguities without hallucinations.
- **Output Schema (`ResearcherOutput`):**
  ```json
  {
    "facts": ["list of explicit facts"],
    "assumptions": ["list of assumptions noted"],
    "information_gaps": ["list of missing details"],
    "research_summary": "concise synthesis"
  }
  ```

### 2.2 Analyst Agent
- **Role:** Ingest Researcher output and task prompt to evaluate structural patterns, domain implications, and trade-offs. Explicitly distinguish supported conclusions from speculative points.
- **Output Schema (`AnalystOutput`):**
  ```json
  {
    "implications": ["list of technical or domain implications"],
    "tradeoffs": ["list of trade-offs identified"],
    "supported_conclusions": ["justified conclusions"],
    "speculative_points": ["uncertain points"],
    "analytical_recommendation": "strategic guidance for Writer"
  }
  ```

### 2.3 Writer Agent
- **Role:** Synthesize research facts and analyst recommendations into a coherent final deliverable conforming to user-specified constraints (e.g., length, format).
- **Output Schema (`WriterOutput`):**
  ```json
  {
    "title": "Title of deliverable",
    "content": "Full synthesized deliverable",
    "key_takeaways": ["list of main conclusions"],
    "format_applied": "description of structural format followed"
  }
  ```

### 2.4 Reviewer Agent
- **Role:** Objective evaluation of the Writer's deliverable against the prompt, research facts, and constraints. Returns fine-grained rubric assessment and an explicit, unassumed `passed: true/false` verdict.
- **Output Schema (`ReviewerOutput`):**
  ```json
  {
    "passed": false,
    "rubric_assessment": {
      "correctness_score": 0.85,
      "completeness_score": 0.80,
      "coherence_score": 0.90,
      "compliance_score": 0.70
    },
    "issues_detected": ["specific defects or constraint violations"],
    "review_summary": "verdict justification"
  }
  ```

---

## 3. LangGraph Orchestration Architecture

The orchestration engine (`backend/agents/pipeline.py`) compiles a deterministic `StateGraph`:

```
 [START]
    │
    ▼
[researcher] ──► Extracts facts & gaps (telemetry captured)
    │
    ▼
[analyst]    ──► Evaluates implications & trade-offs (telemetry captured)
    │
    ▼
[writer]     ──► Synthesizes final deliverable (telemetry captured)
    │
    ▼
[reviewer]   ──► Assesses compliance & outputs pass/fail (telemetry captured)
    │
    ▼
  [END]
```

### Safety & Fault-Tolerance Features:
- **`safe_json_parse`:** Robustly cleans Markdown code blocks (` ```json `), parses JSON, and validates with Pydantic. If the LLM generates malformed JSON, the raw output is stored under `raw_fallback` and marked as `MALFORMED_OUTPUT` without halting the pipeline.
- **Sequential Execution:** Agents execute strictly in sequence. No concurrent LLM threads are spawned, protecting the CPU and memory envelope.
- **Failure Short-Circuiting:** If an upstream agent suffers an unrecoverable runtime exception or timeout, downstream nodes are marked as skipped, state is set to `FAILED`, and the exact error is recorded.

---

## 4. FastAPI Task Execution Endpoint

**Route:** `POST /api/tasks/execute`  
**Tags:** `Task Execution & Multi-Agent Workflows`

### Example Request:
```json
{
  "task_key": "TASK-EXP-001",
  "title": "Evaluate Multi-Agent Memory",
  "prompt": "Explain the role of the Reviewer agent in two sentences.",
  "category": "RESEARCH",
  "complexity_level": 1,
  "protocol_split": "CALIBRATION",
  "deterministic_constraints": {
    "max_sentences": 2
  },
  "persist_to_db": true
}
```

### Example Response:
```json
{
  "task_id": "94d43f71-4240-4bbc-8d0b-de1eb076ea16",
  "run_id": "e462bc15-9438-4fbd-9bc3-9949b490f475",
  "condition_id": "GROUP_A",
  "status": "COMPLETED",
  "total_wall_clock_ms": 89323,
  "total_tokens": 1716,
  "total_prompt_tokens": 1207,
  "total_completion_tokens": 509,
  "final_output": "The Reviewer agent evaluates content and provides feedback or decisions based on that content...",
  "reviewer_passed": false,
  "agent_outputs": [
    {
      "agent_name": "Researcher",
      "execution_order": 1,
      "status": "COMPLETED",
      "latency_ms": 12468,
      "prompt_tokens": 175,
      "completion_tokens": 80
    },
    {
      "agent_name": "Analyst",
      "execution_order": 2,
      "status": "COMPLETED",
      "latency_ms": 23192,
      "prompt_tokens": 282,
      "completion_tokens": 142
    },
    {
      "agent_name": "Writer",
      "execution_order": 3,
      "status": "COMPLETED",
      "latency_ms": 25888,
      "prompt_tokens": 368,
      "completion_tokens": 132
    },
    {
      "agent_name": "Reviewer",
      "execution_order": 4,
      "status": "COMPLETED",
      "latency_ms": 27760,
      "prompt_tokens": 382,
      "completion_tokens": 155
    }
  ],
  "error_message": null
}
```

---

## 5. PostgreSQL Database Persistence Mapping

Every execution persisted via `/api/tasks/execute` is mapped into the approved Phase 3 relational schema:

1. **`tasks`:** Stores the experimental unit record (`id`, `task_key`, `category`, `complexity_level`, `protocol_split`).
2. **`experimental_runs`:** Stores the replicate technical execution (`id`, `task_id`, `condition_id="GROUP_A"`, `run_number=1`, `status="COMPLETED"`, `model_id="qwen2.5:7b"`, `model_quantization="Q4_K_M"`, `context_window=4096`, `temperature=0.2`).
3. **`agent_execution_records`:** 4 distinct rows capturing node-level telemetry (one for each agent) with sequence order, latency, and measured prompt/completion tokens.
4. **`performance_measurements`:** Captures wall-clock time (M-01), total tokens (M-02), deterministic constraint outcome (M-03), and rubric sub-scores (M-04).
5. **`team_selection_decisions`:** Records the fixed topology `["Researcher", "Analyst", "Writer", "Reviewer"]`.
6. **`decision_explanations`:** Records explainability rationale ("Group A baseline requires execution of the fixed four-agent pipeline.").

---

## 6. Empirical Performance Observations

### Real Live Ollama Execution (`qwen2.5:7b` on CPU):
- **Standalone Pipeline Run:**
  - Total Wall-Clock Latency: **136.81 s**
  - Researcher: 30.38 s (181 prompt toks, 121 compl toks)
  - Analyst: 41.63 s (322 prompt toks, 222 compl toks)
  - Writer: 32.17 s (446 prompt toks, 121 compl toks)
  - Reviewer: 32.60 s (377 prompt toks, 148 compl toks)
  - Total Tokens: 1,938 tokens
- **End-to-End API Run with PostgreSQL Persistence:**
  - Total Wall-Clock Latency: **89.32 s**
  - Total Tokens Processed: **1,716 tokens** (1,207 prompt tokens, 509 completion tokens)
  - Reviewer Evaluation Analysis: In run `e462bc15-9438-4fbd-9bc3-9949b490f475`, the Writer's primary `content` field contained exactly two sentences. However, the Reviewer parsed the entire structured JSON payload of the Writer—including the 3 separate bullet sentences in `key_takeaways`—and cited: `"Exceeded the maximum number of sentences (3 sentences in key takeaways)"` and `"The second sentence is redundant"`, assigning `passed: false`. This demonstrates a baseline LLM evaluation limitation: whole-payload inspection without field-isolation instructions.
- **Hardware RAM Observation:**
  - During and immediately following multi-agent inference, host physical free RAM was measured at **~1.76 GB** (out of 16 GB visible), confirming the necessity of sequential inference and conservative database connection pools.

---

## 7. Automated Test Suite Results

Full automated test suite executed via `pytest`:
```
backend/tests/test_baseline_pipeline.py::test_graph_construction_and_fixed_order PASSED
backend/tests/test_baseline_pipeline.py::test_structured_output_safe_parsing_valid_and_fallback PASSED
backend/tests/test_baseline_pipeline.py::test_workflow_end_to_end_success PASSED
backend/tests/test_baseline_pipeline.py::test_workflow_malformed_output_graceful_handling PASSED
backend/tests/test_baseline_pipeline.py::test_workflow_node_failure_handling PASSED
backend/tests/test_baseline_pipeline.py::test_workflow_node_timeout_handling PASSED
backend/tests/test_baseline_pipeline.py::test_api_request_validation PASSED
backend/tests/test_baseline_pipeline.py::test_api_execute_task_endpoint_success PASSED
backend/tests/test_baseline_pipeline.py::test_api_database_persistence_integrity PASSED
backend/tests/test_baseline_pipeline.py::test_phase3_health_endpoints_regression PASSED
backend/tests/test_baseline_pipeline.py::test_reviewer_sentence_counting_discrepancy_regression PASSED
backend/tests/test_foundation.py::test_fastapi_app_startup PASSED
backend/tests/test_foundation.py::test_health_endpoint PASSED
backend/tests/test_foundation.py::test_database_health_endpoint PASSED
backend/tests/test_foundation.py::test_database_session_creation_and_cleanup PASSED
backend/tests/test_foundation.py::test_models_and_relationship_validity PASSED
backend/tests/test_foundation.py::test_database_connection_failure_safe_handling PASSED
backend/tests/test_foundation.py::test_experimental_runs_uniqueness_enforcement PASSED

============================= 18 passed in 1.60s ==============================
```
- **Pass Rate:** 18 of 18 tests passed (100%).
- **Regression:** All Phase 3 health and database foundation tests remain 100% operational.

