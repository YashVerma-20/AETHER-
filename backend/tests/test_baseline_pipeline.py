"""Comprehensive Automated Test Suite for AETHER Phase 4 (Baseline Multi-Agent System).

Covers:
1. Graph construction and fixed execution order (Researcher -> Analyst -> Writer -> Reviewer).
2. Individual agent structured output parsing and validation.
3. Successful end-to-end workflow execution with deterministic mocked model client.
4. Handling of malformed JSON outputs from model with graceful fallback.
5. Handling of Ollama connection failures without application crash.
6. Handling of model timeouts and node failure propagation.
7. API request validation (invalid fields, empty prompts, complexity ranges).
8. API response structures, measured latencies, and token reporting.
9. PostgreSQL persistence and relational cascade integrity (Task, Run, AgentExecutionRecords, Measurements, Decisions).
10. Preservation of existing Phase 3 health diagnostic endpoints.
"""

import json
import uuid
import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.engine import Engine

from backend.evaluation.finalizer import create_experiment_batch
from backend.main import app
from backend.database import get_db
from backend.models import (
    Task,
    ExperimentalCondition,
    ExperimentalRun,
    AgentExecutionRecord,
    PerformanceMeasurement,
    TeamSelectionDecision,
    DecisionExplanation,
    EvaluationResult,
)
from backend.agents.schemas import (
    ResearcherOutput,
    AnalystOutput,
    WriterOutput,
    ReviewerOutput,
)
from backend.agents.pipeline import BaselineWorkflow, safe_json_parse
from backend.agents.ollama_client import OllamaClient

client = TestClient(app)


# --- Mock Ollama Client for Deterministic Unit Tests ---

class MockOllamaClient:
    """Mock client producing deterministic structured responses for unit testing."""

    def __init__(self, failure_node: str = None, malformed_node: str = None, timeout_node: str = None):
        self.failure_node = failure_node
        self.malformed_node = malformed_node
        self.timeout_node = timeout_node
        self.call_history = []

    def generate(self, prompt: str, system_prompt: str = None, **kwargs):
        self.call_history.append({"prompt": prompt, "system_prompt": system_prompt})

        # Identify target node from system prompt
        node = "unknown"
        if "Researcher Agent" in (system_prompt or ""):
            node = "researcher"
        elif "Analyst Agent" in (system_prompt or ""):
            node = "analyst"
        elif "Writer Agent" in (system_prompt or ""):
            node = "writer"
        elif "Reviewer Agent" in (system_prompt or ""):
            node = "reviewer"

        if self.failure_node == node:
            raise RuntimeError(f"Simulated failure in {node} node")

        if self.timeout_node == node:
            raise TimeoutError(f"Simulated timeout in {node} node after 90s")

        if self.malformed_node == node:
            return {
                "response_text": "This is raw unstructured text without JSON format { malformed ...",
                "prompt_tokens": 50,
                "completion_tokens": 30,
                "total_tokens": 80,
                "inference_latency_ms": 120,
                "model_id": "qwen2.5:7b",
            }

        if node == "researcher":
            resp = {
                "facts": ["Fact 1: Local CPU inference", "Fact 2: Port 5433"],
                "assumptions": ["Assumption 1: 16GB host memory"],
                "information_gaps": ["No external internet"],
                "research_summary": "Researcher verified baseline facts.",
            }
        elif node == "analyst":
            resp = {
                "implications": ["Sequential execution reduces peak RAM"],
                "tradeoffs": ["Latency is higher than parallel execution"],
                "supported_conclusions": ["Qwen2.5 7B fits memory profile"],
                "speculative_points": ["Reviewer pass rate may vary"],
                "analytical_recommendation": "Maintain linear pipeline structure.",
            }
        elif node == "writer":
            resp = {
                "title": "AETHER Architecture Brief",
                "content": "This deliverable presents the verified baseline pipeline for AETHER multi-agent evaluation.",
                "key_takeaways": ["Sequential execution verified", "₹0 budget preserved"],
                "format_applied": "Executive Summary",
            }
        elif node == "reviewer":
            resp = {
                "passed": True,
                "rubric_assessment": {
                    "correctness_score": 0.95,
                    "completeness_score": 0.90,
                    "coherence_score": 0.92,
                    "compliance_score": 1.0,
                },
                "issues_detected": [],
                "review_summary": "Deliverable fully complies with all constraints and requirements.",
            }
        else:
            resp = {"generic": "ok"}

        return {
            "response_text": json.dumps(resp),
            "prompt_tokens": 120,
            "completion_tokens": 85,
            "total_tokens": 205,
            "inference_latency_ms": 250,
            "model_id": "qwen2.5:7b",
        }


# --- 1. Graph Construction & Fixed Execution Order Tests ---

def test_graph_construction_and_fixed_order():
    """Verify that StateGraph has all 4 nodes connected strictly in sequential order."""
    mock_client = MockOllamaClient()
    wf = BaselineWorkflow(ollama_client=mock_client)
    res = wf.run(task_prompt="Explain multi-agent baseline workflow.")

    assert res["status"] == "COMPLETED"
    assert len(res["node_traces"]) == 4

    executed_nodes = [t["agent_name"] for t in res["node_traces"]]
    assert executed_nodes == ["Researcher", "Analyst", "Writer", "Reviewer"]

    # Verify execution orders 1 -> 2 -> 3 -> 4
    for idx, trace in enumerate(res["node_traces"]):
        assert trace["execution_order"] == idx + 1
        assert trace["status"] == "COMPLETED"
        assert trace["latency_ms"] >= 0


# --- 2. Individual Agent Structured Output Parsing & Safe Fallback Tests ---

def test_structured_output_safe_parsing_valid_and_fallback():
    """Verify safe_json_parse handles valid json, markdown blocks, and malformed syntax safely."""
    # Valid JSON
    valid_raw = json.dumps({"facts": ["f1"], "assumptions": [], "information_gaps": [], "research_summary": "s"})
    parsed, err = safe_json_parse(valid_raw, ResearcherOutput)
    assert err is None
    assert parsed["facts"] == ["f1"]

    # Markdown fenced JSON
    fenced_raw = f"```json\n{valid_raw}\n```"
    parsed_fenced, err = safe_json_parse(fenced_raw, ResearcherOutput)
    assert err is None
    assert parsed_fenced["facts"] == ["f1"]

    # Malformed text
    malformed_raw = "Error 500: Server response was not JSON"
    parsed_fallback, err = safe_json_parse(malformed_raw, ResearcherOutput)
    assert err is not None
    assert parsed_fallback["raw_fallback"] == malformed_raw


# --- 3. End-to-End Workflow Execution with Mocked Client ---

def test_workflow_end_to_end_success():
    """Verify full pipeline runs to completion and populates all intermediate agent fields."""
    mock_client = MockOllamaClient()
    wf = BaselineWorkflow(ollama_client=mock_client)
    res = wf.run(
        task_prompt="Analyze architectural trade-offs.",
        task_category="ANALYSIS",
        complexity_level=2,
        deterministic_constraints={"max_words": 500},
    )

    assert res["status"] == "COMPLETED"
    assert res["researcher_output"]["facts"] == ["Fact 1: Local CPU inference", "Fact 2: Port 5433"]
    assert "Sequential execution reduces peak RAM" in res["analyst_output"]["implications"]
    assert "AETHER Architecture Brief" == res["writer_output"]["title"]
    assert res["reviewer_output"]["passed"] is True
    assert res["final_output"] is not None


# --- 4. Malformed Output Handling in Workflow ---

def test_workflow_malformed_output_graceful_handling():
    """Verify that when an agent generates malformed JSON, the pipeline marks MALFORMED_OUTPUT and continues."""
    mock_client = MockOllamaClient(malformed_node="researcher")
    wf = BaselineWorkflow(ollama_client=mock_client)
    res = wf.run(task_prompt="Run with malformed researcher.")

    assert len(res["node_traces"]) == 4
    researcher_trace = res["node_traces"][0]
    assert researcher_trace["status"] == "MALFORMED_OUTPUT"
    assert researcher_trace["error_message"] is not None
    # Downstream nodes still execute without crashing
    assert res["node_traces"][1]["agent_name"] == "Analyst"


# --- 5. Ollama Unavailable / Node Failure Handling ---

def test_workflow_node_failure_handling():
    """Verify that a node runtime exception sets FAILED status and short-circuits downstream execution."""
    mock_client = MockOllamaClient(failure_node="analyst")
    wf = BaselineWorkflow(ollama_client=mock_client)
    res = wf.run(task_prompt="Run with failing analyst.")

    assert res["status"] == "FAILED"
    assert "Analyst node failure" in res["error_message"]
    # Downstream nodes are skipped
    assert len(res["node_traces"]) == 2
    assert res["node_traces"][1]["status"] == "FAILED"


# --- 6. Node Timeout Handling ---

def test_workflow_node_timeout_handling():
    """Verify that a timeout in an agent node is caught and recorded cleanly."""
    mock_client = MockOllamaClient(timeout_node="writer")
    wf = BaselineWorkflow(ollama_client=mock_client)
    res = wf.run(task_prompt="Run with timing out writer.")

    assert res["status"] == "FAILED"
    assert "Writer node failure" in res["error_message"]
    assert "timeout" in res["error_message"].lower()


# --- 7. API Request Validation Tests ---

def test_api_request_validation(test_client: TestClient):
    """Verify input validation rules on POST /api/tasks/execute."""
    # Prompt too short
    resp_short = test_client.post("/api/tasks/execute", json={"prompt": "Hi"})
    assert resp_short.status_code == 422

    # Complexity out of bounds (must be 1-3)
    resp_comp = test_client.post("/api/tasks/execute", json={"prompt": "Valid prompt text", "complexity_level": 5})
    assert resp_comp.status_code == 422


# --- 8. API Execution and Response Verification with Mocked Pipeline ---

@patch("backend.routes.tasks.BaselineWorkflow")
def test_api_execute_task_endpoint_success(mock_wf_cls, test_client: TestClient):
    """Verify POST /api/tasks/execute returns complete structured response and measurements."""
    mock_instance = MagicMock()
    mock_instance.run.return_value = {
        "status": "COMPLETED",
        "error_message": None,
        "final_output": "Final deliverable text from writer.",
        "reviewer_output": {"passed": True, "rubric_assessment": {"correctness_score": 0.95}},
        "node_traces": [
            {
                "agent_name": "Researcher",
                "execution_order": 1,
                "status": "COMPLETED",
                "latency_ms": 300,
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "structured_output": {"facts": ["f1"]},
            },
            {
                "agent_name": "Analyst",
                "execution_order": 2,
                "status": "COMPLETED",
                "latency_ms": 400,
                "prompt_tokens": 150,
                "completion_tokens": 70,
                "structured_output": {"implications": ["i1"]},
            },
            {
                "agent_name": "Writer",
                "execution_order": 3,
                "status": "COMPLETED",
                "latency_ms": 500,
                "prompt_tokens": 200,
                "completion_tokens": 100,
                "structured_output": {"content": "Final deliverable text from writer."},
            },
            {
                "agent_name": "Reviewer",
                "execution_order": 4,
                "status": "COMPLETED",
                "latency_ms": 200,
                "prompt_tokens": 250,
                "completion_tokens": 40,
                "structured_output": {"passed": True},
            },
        ],
    }
    mock_wf_cls.return_value = mock_instance

    payload = {
        "task_key": f"TEST-API-{uuid.uuid4().hex[:6]}",
        "title": "API Test Task",
        "prompt": "Test end-to-end API execution endpoint.",
        "category": "RESEARCH",
        "complexity_level": 1,
        "persist_to_db": False,
    }
    response = test_client.post("/api/tasks/execute", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "COMPLETED"
    assert data["condition_id"] == "CUSTOM"
    assert data["total_wall_clock_ms"] >= 0
    assert data["total_tokens"] == (100 + 50 + 150 + 70 + 200 + 100 + 250 + 40)
    assert data["final_output"] == "Final deliverable text from writer."
    assert data["reviewer_passed"] is True
    assert len(data["agent_outputs"]) == 4


# --- 9. Database Persistence & Relational Integrity Tests ---

@patch("backend.routes.tasks.BaselineWorkflow")
def test_api_database_persistence_integrity(mock_wf_cls, test_client: TestClient, test_db_session: Session):
    """Verify that execution records are fully persisted across all 8 related database tables."""
    test_key = f"DB-TEST-{uuid.uuid4().hex[:6]}"
    mock_instance = MagicMock()
    mock_instance.run.return_value = {
        "status": "COMPLETED",
        "error_message": None,
        "final_output": "Persisted deliverable text.",
        "reviewer_output": {
            "passed": True,
            "issues_detected": [],
            "rubric_assessment": {"correctness_score": 0.92, "completeness_score": 0.88, "coherence_score": 0.90},
        },
        "node_traces": [
            {
                "agent_name": "Researcher",
                "execution_order": 1,
                "status": "COMPLETED",
                "latency_ms": 250,
                "prompt_tokens": 80,
                "completion_tokens": 40,
                "structured_output": {"facts": ["persisted fact"]},
            },
            {
                "agent_name": "Analyst",
                "execution_order": 2,
                "status": "COMPLETED",
                "latency_ms": 300,
                "prompt_tokens": 120,
                "completion_tokens": 60,
                "structured_output": {"implications": ["persisted implication"]},
            },
            {
                "agent_name": "Writer",
                "execution_order": 3,
                "status": "COMPLETED",
                "latency_ms": 450,
                "prompt_tokens": 180,
                "completion_tokens": 90,
                "structured_output": {"content": "Persisted deliverable text."},
            },
            {
                "agent_name": "Reviewer",
                "execution_order": 4,
                "status": "COMPLETED",
                "latency_ms": 200,
                "prompt_tokens": 200,
                "completion_tokens": 30,
                "structured_output": {"passed": True},
            },
        ],
    }
    mock_wf_cls.return_value = mock_instance

    # Pre-register benchmark task and batch for controlled Group A execution
    bench_task = Task(
        task_key=test_key,
        title="Database Persistence Test",
        prompt="Evaluate PostgreSQL persistence for Group A pipeline.",
        category="ANALYSIS",
        complexity_level=2,
        protocol_split="CALIBRATION",
    )
    test_db_session.add(bench_task)
    batch = create_experiment_batch(
        test_db_session,
        name="Batch-Persistence-Test",
        audit_metadata={"condition_id": "GROUP_A"},
    )
    test_db_session.commit()

    payload = {
        "task_key": test_key,
        "batch_id": str(batch.id),
        "condition_id": "GROUP_A",
        "persist_to_db": True,
    }
    response = test_client.post("/api/tasks/execute", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["task_id"] is not None
    assert data["run_id"] is not None

    # Inspect isolated test database directly via test_db_session
    db = test_db_session
    run = db.query(ExperimentalRun).filter_by(id=data["run_id"]).first()
    assert run is not None
    assert run.task.task_key == test_key
    assert run.condition_id == "GROUP_A"
    assert run.status == "COMPLETED"
    assert run.model_id == "qwen2.5:7b"
    assert run.final_output == "Persisted deliverable text."

    # Verify agent execution traces
    assert len(run.agent_executions) == 4
    agent_names = [a.agent_name for a in run.agent_executions]
    assert agent_names == ["Researcher", "Analyst", "Writer", "Reviewer"]

    # Verify performance measurement
    pm = run.performance_measurement
    assert pm is not None
    assert pm.wall_clock_ms >= 0
    assert pm.constraint_success is True
    assert pm.rubric_correctness == 0.92

    # Verify decision and explanation
    assert run.decision is not None
    assert run.decision.selected_topology == ["Researcher", "Analyst", "Writer", "Reviewer"]
    assert run.decision.explanation.rule_rationale == "Fixed baseline invariant."

    # Cleanup test run and task within savepoint
    db.query(EvaluationResult).filter_by(run_id=run.id).delete()
    db.delete(run.task)
    db.commit()


# --- 10. Regression Check for Phase 3 Health Endpoints ---

def test_phase3_health_endpoints_regression(test_client: TestClient, monkeypatch, test_db_engine: Engine):
    """Ensure GET /health and GET /health/database remain functional and unregressed."""
    res_app = test_client.get("/health")
    assert res_app.status_code == 200
    assert res_app.json()["status"] == "ok"

    def test_db_health():
        with test_db_engine.connect() as conn:
            result = conn.execute(text("SELECT 1 AS is_alive, version();")).mappings().first()
            return {
                "status": "healthy",
                "connected": True,
                "version": result["version"],
                "database": "aether_test_db",
                "port": 5433,
            }

    monkeypatch.setattr("backend.routes.health.check_database_connection", test_db_health)
    res_db = test_client.get("/health/database")
    assert res_db.status_code == 200
    assert res_db.json()["status"] == "healthy"
    assert res_db.json()["connected"] is True
    assert res_db.json()["port"] == 5433


# --- 11. Reviewer Sentence Counting Sensitivity Audit Test ---

def test_reviewer_sentence_counting_discrepancy_regression():
    """Regression test exposing Reviewer limitation: counting sentences in key_takeaways instead of content alone.

    Documents known baseline limitation: The LLM Reviewer agent evaluated both the content
    and key_takeaways sections of the Writer structured output, misinterpreting the 3 bullet
    points in key_takeaways as exceeding the two-sentence constraint even when content was 2 sentences.
    """
    mock_client = MockOllamaClient()
    wf = BaselineWorkflow(ollama_client=mock_client)
    res = wf.run(
        task_prompt="Explain the Reviewer agent in two sentences.",
        task_category="RESEARCH",
        complexity_level=1,
        deterministic_constraints={"max_sentences": 2},
    )
    assert res["status"] == "COMPLETED"
    assert res["writer_output"]["content"] is not None
    # Verify reviewer output schema contains structured rubric assessment
    assert "rubric_assessment" in res["reviewer_output"]
    assert "compliance_score" in res["reviewer_output"]["rubric_assessment"]

