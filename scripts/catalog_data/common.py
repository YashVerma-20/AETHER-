"""Common task definition schema and helper for AETHER benchmark catalog construction."""

import uuid
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

AETHER_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "aether.benchmark.v1")

class BenchmarkTask(BaseModel):
    task_id: str
    task_index: int
    task_key: str
    domain: str
    category: str
    complexity_level: int
    protocol_split: str
    title: str
    prompt: str
    input_material: str
    expected_output_format: str
    reference_answer: str
    deterministic_constraints: Dict[str, Any]
    rubric_criteria: Dict[str, str]
    constraints_and_assumptions: str
    complexity_rationale: str
    human_verification_flag: bool

def create_task(
    task_index: int,
    domain: str,
    complexity_level: int,
    protocol_split: str,
    title: str,
    prompt: str,
    input_material: str,
    expected_output_format: str,
    reference_answer: str,
    deterministic_constraints: Dict[str, Any],
    rubric_criteria: Dict[str, str],
    constraints_and_assumptions: str,
    complexity_rationale: str,
    human_verification_flag: bool,
) -> BenchmarkTask:
    task_key = f"AETHER-TASK-{task_index:03d}"
    task_id = str(uuid.uuid5(AETHER_NAMESPACE, f"task-{task_index:03d}"))
    
    # Validation checks
    assert protocol_split in ("CALIBRATION", "HELD_OUT"), f"Invalid split: {protocol_split}"
    assert complexity_level in (1, 2, 3), f"Invalid complexity: {complexity_level}"
    if task_index <= 40:
        assert protocol_split == "CALIBRATION", f"Task {task_index} must be CALIBRATION"
    else:
        assert protocol_split == "HELD_OUT", f"Task {task_index} must be HELD_OUT"
        
    for k in ("correctness", "completeness", "coherence", "relevance"):
        assert k in rubric_criteria, f"Missing rubric key {k} in task {task_index}"

    return BenchmarkTask(
        task_id=task_id,
        task_index=task_index,
        task_key=task_key,
        domain=domain,
        category=domain,
        complexity_level=complexity_level,
        protocol_split=protocol_split,
        title=title,
        prompt=prompt.strip(),
        input_material=input_material.strip(),
        expected_output_format=expected_output_format.strip(),
        reference_answer=reference_answer.strip(),
        deterministic_constraints=deterministic_constraints,
        rubric_criteria=rubric_criteria,
        constraints_and_assumptions=constraints_and_assumptions.strip(),
        complexity_rationale=complexity_rationale.strip(),
        human_verification_flag=human_verification_flag,
    )

