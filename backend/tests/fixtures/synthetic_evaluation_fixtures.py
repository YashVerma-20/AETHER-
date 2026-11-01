"""Synthetic Deterministic Fixtures for Evaluation Engine Unit Tests.

Provides predictable, in-memory fixtures for:
- Synthetic experimental runs across operational lifecycle states.
- Synthetic agent execution records with complete, partial, and missing telemetry.
- Synthetic task metadata (calibration & held-out, constraints).
- Synthetic rubric anchor permutations.
- Synthetic multi-objective cell coordinates for Pareto testing.
"""

import uuid
from typing import Any, Dict, List


def create_synthetic_task_metadata(
    task_id: str = "t001-research-01",
    category: str = "RESEARCH",
    complexity_level: int = 2,
    protocol_split: str = "CALIBRATION",
    constraints: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """Generate synthetic task definition dictionary."""
    if constraints is None:
        constraints = {
            "max_words": 150,
            "min_words": 20,
            "max_sentences": 8,
            "forbidden_terms": ["TensorFlow", "hallucination"],
            "required_sections": ["### Analysis", "### Conclusion"],
        }
    return {
        "id": task_id,
        "task_key": f"TASK-{task_id.upper()}",
        "title": f"Synthetic Benchmark Task {task_id}",
        "prompt": "Investigate the computational bounds of multi-agent collaboration.",
        "category": category,
        "complexity_level": complexity_level,
        "protocol_split": protocol_split,
        "deterministic_constraints": constraints,
    }


def create_synthetic_agent_execution_records(
    run_id: str = "run-001",
    scenario: str = "complete_linear",
) -> List[Dict[str, Any]]:
    """Generate synthetic agent execution telemetry records.

    Scenarios:
    - 'complete_linear': 4 agents, full valid tokens.
    - 'partial_adaptive': 2 agents (Analyst, Writer).
    - 'missing_tokens': 4 agents, 2 missing completion tokens.
    - 'all_zero_tokens': 4 agents, all tokens = 0.
    - 'repeated_node': 5 invocations (Analyst visited twice).
    """
    if scenario == "complete_linear":
        return [
            {
                "id": str(uuid.uuid4()),
                "run_id": run_id,
                "agent_name": "RESEARCHER_AGENT",
                "execution_order": 1,
                "status": "COMPLETED",
                "latency_ms": 1200,
                "prompt_tokens": 350,
                "completion_tokens": 210,
            },
            {
                "id": str(uuid.uuid4()),
                "run_id": run_id,
                "agent_name": "ANALYST_AGENT",
                "execution_order": 2,
                "status": "COMPLETED",
                "latency_ms": 1500,
                "prompt_tokens": 620,
                "completion_tokens": 180,
            },
            {
                "id": str(uuid.uuid4()),
                "run_id": run_id,
                "agent_name": "WRITER_AGENT",
                "execution_order": 3,
                "status": "COMPLETED",
                "latency_ms": 2000,
                "prompt_tokens": 850,
                "completion_tokens": 240,
            },
            {
                "id": str(uuid.uuid4()),
                "run_id": run_id,
                "agent_name": "REVIEWER_AGENT",
                "execution_order": 4,
                "status": "COMPLETED",
                "latency_ms": 900,
                "prompt_tokens": 1120,
                "completion_tokens": 110,
            },
        ]

    elif scenario == "partial_adaptive":
        return [
            {
                "id": str(uuid.uuid4()),
                "run_id": run_id,
                "agent_name": "ANALYST_AGENT",
                "execution_order": 1,
                "status": "COMPLETED",
                "latency_ms": 1100,
                "prompt_tokens": 400,
                "completion_tokens": 150,
            },
            {
                "id": str(uuid.uuid4()),
                "run_id": run_id,
                "agent_name": "WRITER_AGENT",
                "execution_order": 2,
                "status": "COMPLETED",
                "latency_ms": 1400,
                "prompt_tokens": 600,
                "completion_tokens": 200,
            },
        ]

    elif scenario == "missing_tokens":
        return [
            {
                "id": str(uuid.uuid4()),
                "run_id": run_id,
                "agent_name": "RESEARCHER_AGENT",
                "execution_order": 1,
                "status": "COMPLETED",
                "latency_ms": 1000,
                "prompt_tokens": 300,
                "completion_tokens": 150,
            },
            {
                "id": str(uuid.uuid4()),
                "run_id": run_id,
                "agent_name": "ANALYST_AGENT",
                "execution_order": 2,
                "status": "COMPLETED",
                "latency_ms": 1200,
                "prompt_tokens": None,  # Missing
                "completion_tokens": None,
            },
        ]

    elif scenario == "all_zero_tokens":
        return [
            {
                "id": str(uuid.uuid4()),
                "run_id": run_id,
                "agent_name": "RESEARCHER_AGENT",
                "execution_order": 1,
                "status": "COMPLETED",
                "latency_ms": 500,
                "prompt_tokens": 0,
                "completion_tokens": 0,
            },
            {
                "id": str(uuid.uuid4()),
                "run_id": run_id,
                "agent_name": "WRITER_AGENT",
                "execution_order": 2,
                "status": "COMPLETED",
                "latency_ms": 600,
                "prompt_tokens": 0,
                "completion_tokens": 0,
            },
        ]

    elif scenario == "repeated_node":
        return [
            {"agent_name": "RESEARCHER", "execution_order": 1, "prompt_tokens": 100, "completion_tokens": 50},
            {"agent_name": "ANALYST", "execution_order": 2, "prompt_tokens": 100, "completion_tokens": 50},
            {"agent_name": "ANALYST", "execution_order": 3, "prompt_tokens": 100, "completion_tokens": 50},
            {"agent_name": "WRITER", "execution_order": 4, "prompt_tokens": 100, "completion_tokens": 50},
            {"agent_name": "REVIEWER", "execution_order": 5, "prompt_tokens": 100, "completion_tokens": 50},
        ]

    return []


def create_synthetic_experimental_run(
    run_id: str = "run-001",
    task_id: str = "t001",
    condition_id: str = "GROUP_A",
    run_number: int = 1,
    status: str = "COMPLETED",
    wall_clock_ms: int = 5600,
) -> Dict[str, Any]:
    """Generate synthetic experimental run dictionary."""
    return {
        "id": run_id,
        "task_id": task_id,
        "condition_id": condition_id,
        "run_number": run_number,
        "status": status,
        "wall_clock_ms": wall_clock_ms,
    }


# Synthetic text outputs for constraint testing
SYNTHETIC_OUTPUT_VALID = """### Analysis
The empirical investigation demonstrates strong scalability across multi-agent configurations.
System performance scales logarithmically with team size.

### Conclusion
Multi-agent collaboration remains viable under bounded communication latency.
"""

SYNTHETIC_OUTPUT_WORD_LIMIT_EXCEEDED = "word " * 250  # 250 words exceeds max_words=150

SYNTHETIC_OUTPUT_FORBIDDEN_TERM = """### Analysis
We utilized TensorFlow for local GPU acceleration in our benchmark suite.

### Conclusion
Results confirmed.
"""

SYNTHETIC_OUTPUT_VALID_PYTHON = """```python
def fibonacci(n: int) -> int:
    if n <= 1:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)
```"""

SYNTHETIC_OUTPUT_INVALID_PYTHON = """```python
def broken_syntax(n:
    return n +
```"""

SYNTHETIC_OUTPUT_VALID_JSON = """```json
{
  "status": "success",
  "result_count": 42,
  "metrics": {"latency_ms": 120}
}
```"""

SYNTHETIC_OUTPUT_INVALID_JSON = """```json
{
  "status": "success",
  "result_count": 42,
  missing_quotes_and_trailing_comma:
}
```"""

