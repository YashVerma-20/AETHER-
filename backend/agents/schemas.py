"""AETHER Agent Data Models and State Definitions.

Defines:
- Structured Pydantic models for agent outputs.
- LangGraph shared execution state.
- Telemetry trace objects.
"""

import uuid
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator, model_validator
from typing_extensions import TypedDict


# --- Structured Agent Output Schemas ---

class AgentOutputBase(BaseModel):
    """Base model for agent structured outputs carrying explicit validity metadata."""
    is_valid: bool = Field(default=True, description="Whether output conformed to schema")
    parse_error: Optional[str] = Field(default=None, description="Parse or validation error details")
    raw_fallback: Optional[str] = Field(default=None, description="Raw unparsed text preserved for diagnostics")


class ResearcherOutput(AgentOutputBase):
    """Structured output schema for Researcher Agent."""
    facts: List[str] = Field(default_factory=list, description="Verified facts from prompt")
    assumptions: List[str] = Field(default_factory=list, description="Assumptions noted")
    information_gaps: List[str] = Field(default_factory=list, description="Missing or ambiguous information")
    research_summary: str = Field(default="", description="High-level research summary")


class AnalystOutput(AgentOutputBase):
    """Structured output schema for Analyst Agent."""
    implications: List[str] = Field(default_factory=list, description="Key implications")
    tradeoffs: List[str] = Field(default_factory=list, description="Identified trade-offs")
    supported_conclusions: List[str] = Field(default_factory=list, description="Directly supported conclusions")
    speculative_points: List[str] = Field(default_factory=list, description="Uncertain points")
    analytical_recommendation: str = Field(default="", description="Guidance for writer")


class WriterOutput(AgentOutputBase):
    """Structured output schema for Writer Agent."""
    title: str = Field(default="", description="Title of the output")
    content: str = Field(default="", description="Complete generated content")
    key_takeaways: List[str] = Field(default_factory=list, description="Summary takeaways")
    format_applied: str = Field(default="", description="Structural format followed")


class RubricAssessment(BaseModel):
    """Fine-grained rubric assessment scores."""
    correctness_score: float = Field(default=0.0, ge=0.0, le=1.0)
    completeness_score: float = Field(default=0.0, ge=0.0, le=1.0)
    coherence_score: float = Field(default=0.0, ge=0.0, le=1.0)
    compliance_score: float = Field(default=0.0, ge=0.0, le=1.0)


class ReviewerOutput(AgentOutputBase):
    """Structured output schema for Reviewer Agent."""
    passed: bool = Field(default=False, description="Deterministic pass/fail verdict")
    rubric_assessment: RubricAssessment = Field(default_factory=RubricAssessment)
    issues_detected: List[str] = Field(default_factory=list, description="Issues or violations found")
    review_summary: str = Field(default="", description="Verdict justification")


# --- Node Execution Telemetry ---

class AgentNodeTrace(BaseModel):
    """Execution telemetry captured for each agent node invocation."""
    agent_name: str
    execution_order: int
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    latency_ms: int = 0
    status: str = "COMPLETED"  # COMPLETED, FAILED, MALFORMED_OUTPUT
    error_message: Optional[str] = None
    structured_output: Optional[Dict[str, Any]] = None
    attempts_count: int = 1
    max_attempts: int = 3
    recovered: bool = False
    failure_category: Optional[str] = None
    attempt_traces: List[Dict[str, Any]] = Field(default_factory=list)
    token_measurement_status: str = Field(default="COMPLETE", description="COMPLETE, PARTIAL, or UNMEASURED")
    prompt_tokens_status: str = Field(default="COMPLETE", description="COMPLETE, PARTIAL, or UNMEASURED")
    completion_tokens_status: str = Field(default="COMPLETE", description="COMPLETE, PARTIAL, or UNMEASURED")
    known_tokens_subtotal: Optional[int] = Field(default=None, description="Known subtotal of measured tokens")
    measured_attempts_count: int = Field(default=1, ge=0, description="Count of attempts with measured token usage")
    fully_measured_attempts_count: int = Field(default=1, ge=0, description="Count of attempts with both prompt and completion measured")
    unmeasured_attempts_count: int = Field(default=0, ge=0, description="Count of attempts with unmeasured/missing token usage")


# --- Phase 7.2 Structured Communication Contracts & Traces ---

class AgentHandoffContract(BaseModel):
    """Structured communication contract for agent-to-agent information handoffs."""
    source_agent: str = Field(..., description="Role of the producing agent")
    destination_agent: str = Field(..., description="Role of the consuming agent")
    source_execution_order: int = Field(..., ge=1, description="Execution sequence order of source agent")
    source_output_type: str = Field(..., description="Schema type of the source output")
    validated_content: Optional[Dict[str, Any]] = Field(default=None, description="Validated structured payload; None if invalid")
    is_valid: bool = Field(default=False, description="Whether source output passed schema validation")
    timestamp: str = Field(..., description="ISO 8601 UTC timestamp of handoff creation")
    task_id: Optional[str] = Field(default=None, description="Authoritative task UUID")
    run_id: Optional[str] = Field(default=None, description="Authoritative run UUID")
    condition_id: Optional[str] = Field(default=None, description="Experimental condition")
    validation_warnings: List[str] = Field(default_factory=list, description="Warnings detected during handoff")
    exclusion_reason: Optional[str] = Field(default=None, description="Reason why handoff was excluded or rejected")

    @field_validator("source_agent", "destination_agent")
    @classmethod
    def validate_agent_names(cls, v: str) -> str:
        valid_agents = {"Researcher", "Analyst", "Writer", "Reviewer"}
        if v not in valid_agents:
            raise ValueError(f"Invalid agent identifier '{v}'. Must be one of {sorted(list(valid_agents))}.")
        return v

    @model_validator(mode="after")
    def validate_handoff_rules(self) -> "AgentHandoffContract":
        if self.source_agent == self.destination_agent:
            raise ValueError(f"Self-handoff prohibited: source and destination cannot both be '{self.source_agent}'.")
        if not self.is_valid and self.validated_content is not None:
            raise ValueError("Invalid handoff cannot contain validated_content (raw fallback cannot be promoted to validated context).")
        return self


class CollaborationTrace(BaseModel):
    """Trace record capturing the lifecycle of an agent communication handoff."""
    handoff_order: int = Field(..., ge=1, description="Sequential index of handoff in workflow")
    source_agent: str
    destination_agent: str
    output_type: str
    status: str = Field(..., description="ACCEPTED, REJECTED, or EXCLUDED")
    is_valid: bool
    exclusion_reason: Optional[str] = None
    validation_warnings: List[str] = Field(default_factory=list)
    timestamp: str

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        valid_statuses = {"ACCEPTED", "REJECTED", "EXCLUDED"}
        if v not in valid_statuses:
            raise ValueError(f"Invalid handoff status '{v}'. Must be one of {valid_statuses}.")
        return v


# --- Shared LangGraph State ---

class PipelineState(TypedDict):
    """Typed shared execution state passed along the LangGraph pipeline."""
    task_prompt: str
    task_category: str
    complexity_level: int
    deterministic_constraints: Dict[str, Any]
    
    # Intermediate outputs
    researcher_output: Optional[Dict[str, Any]]
    analyst_output: Optional[Dict[str, Any]]
    writer_output: Optional[Dict[str, Any]]
    reviewer_output: Optional[Dict[str, Any]]
    
    # Node execution traces
    node_traces: List[Dict[str, Any]]
    
    # Workflow status
    status: str  # PENDING, RUNNING, COMPLETED, FAILED
    error_message: Optional[str]
    final_output: Optional[str]


class DynamicPipelineState(TypedDict, total=False):
    """Typed shared execution state for dynamic LangGraph multi-agent orchestration.

    Preserves task and run identity, condition attribution, execution traces,
    per-agent outputs, sequential execution order, and structured failure details.
    """
    # Identity and attribution
    task_id: Optional[str]
    run_id: Optional[str]
    condition_id: Optional[str]

    # Task inputs and constraints
    task_prompt: str
    task_category: str
    complexity_level: int
    deterministic_constraints: Dict[str, Any]

    # Dynamic topology state
    selected_topology: List[str]
    current_agent: Optional[str]
    completed_agents: List[str]
    agent_outputs: Dict[str, Any]

    # Intermediate role outputs (for backward compatibility and downstream evaluation)
    researcher_output: Optional[Dict[str, Any]]
    analyst_output: Optional[Dict[str, Any]]
    writer_output: Optional[Dict[str, Any]]
    reviewer_output: Optional[Dict[str, Any]]
    final_output: Optional[str]

    # Telemetry and traces
    node_traces: List[Dict[str, Any]]
    execution_trace: List[Dict[str, Any]]
    handoff_traces: List[Dict[str, Any]]
    started_at: Optional[str]
    completed_at: Optional[str]

    # Execution lifecycle status
    status: str            # PENDING, RUNNING, COMPLETED, FAILED, INCOMPLETE
    execution_status: str  # PENDING, RUNNING, COMPLETED, FAILED, INCOMPLETE
    error_message: Optional[str]
    error_details: Optional[str]


# --- Runtime State Validation ---

class RuntimeStateValidationError(ValueError):
    """Raised when runtime validation of shared execution state fails."""
    pass


class DynamicPipelineStateModel(BaseModel):
    """Runtime validated Pydantic model for dynamic LangGraph shared execution state."""
    task_id: Optional[str] = None
    run_id: Optional[str] = None
    condition_id: Optional[str] = None
    persisted_execution: bool = Field(default=False, description="Whether this execution is persisted to database")

    task_prompt: str = Field(..., description="Original task prompt text")
    task_category: str = Field(default="GENERAL")
    complexity_level: int = Field(default=1, ge=1, le=5)
    deterministic_constraints: Dict[str, Any] = Field(default_factory=dict)

    selected_topology: List[str] = Field(..., min_length=1)
    current_agent: Optional[str] = None
    completed_agents: List[str] = Field(default_factory=list)
    agent_outputs: Dict[str, Any] = Field(default_factory=dict)

    researcher_output: Optional[Dict[str, Any]] = None
    analyst_output: Optional[Dict[str, Any]] = None
    writer_output: Optional[Dict[str, Any]] = None
    reviewer_output: Optional[Dict[str, Any]] = None
    final_output: Optional[str] = None

    node_traces: List[Dict[str, Any]] = Field(default_factory=list)
    execution_trace: List[Dict[str, Any]] = Field(default_factory=list)
    handoff_traces: List[Dict[str, Any]] = Field(default_factory=list)
    started_at: Optional[str] = None
    completed_at: Optional[str] = None

    status: str = Field(default="PENDING")
    execution_status: str = Field(default="PENDING")
    error_message: Optional[str] = None
    error_details: Optional[str] = None

    @field_validator("task_id", "run_id")
    @classmethod
    def validate_uuid_format(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            if not isinstance(v, str) or not v.strip():
                raise ValueError("Identifier must be a non-empty string.")
            try:
                uuid.UUID(v.strip())
            except Exception:
                raise ValueError(f"Invalid UUID string format '{v}'.")
            return v.strip()
        return None

    @field_validator("task_prompt")
    @classmethod
    def validate_task_prompt(cls, v: str) -> str:
        if not v or len(v.strip()) < 5:
            raise ValueError(f"task_prompt must be non-empty and at least 5 characters (got {v!r})")
        return v

    @field_validator("condition_id")
    @classmethod
    def validate_condition_id(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            clean = v.strip().upper()
            if clean not in {"GROUP_A", "GROUP_B", "GROUP_C", "CUSTOM"}:
                raise ValueError(f"Invalid condition_id '{v}'. Must be one of GROUP_A, GROUP_B, GROUP_C, CUSTOM.")
            return clean
        return None

    @field_validator("status", "execution_status")
    @classmethod
    def validate_statuses(cls, v: str) -> str:
        valid = {"PENDING", "RUNNING", "COMPLETED", "FAILED", "INCOMPLETE"}
        if v not in valid:
            raise ValueError(f"Invalid status '{v}'. Must be one of {valid}.")
        return v

    @model_validator(mode="after")
    def validate_topology_and_progression(self) -> "DynamicPipelineStateModel":
        valid_agents = {"Researcher", "Analyst", "Writer", "Reviewer"}

        # 1. Selected topology validation
        if not self.selected_topology:
            raise ValueError("selected_topology must be a non-empty list of agent identifiers.")
        for a in self.selected_topology:
            if a not in valid_agents:
                raise ValueError(f"Unknown agent identifier '{a}' in selected_topology. Valid agents: {sorted(list(valid_agents))}.")
        if len(self.selected_topology) != len(set(self.selected_topology)):
            raise ValueError(f"Duplicate agent detected in selected_topology: {self.selected_topology}")
        if "Writer" not in self.selected_topology:
            raise ValueError(f"Writer Guarantee violated: 'Writer' must be in selected_topology (got {self.selected_topology}).")

        # 2. Completed agents ordering consistency: must be exact prefix of selected_topology
        if self.completed_agents:
            prefix = self.selected_topology[: len(self.completed_agents)]
            if self.completed_agents != prefix:
                raise ValueError(
                    f"Inconsistent completed_agents sequence: expected prefix {prefix} of selected_topology "
                    f"but got {self.completed_agents}."
                )

        # 3. Final output validity
        if self.execution_status == "COMPLETED" or self.status == "COMPLETED":
            if not self.final_output or not str(self.final_output).strip():
                raise ValueError("Completed execution state requires non-empty final_output.")
        elif self.execution_status == "FAILED" or self.status == "FAILED":
            # On failure, final_output must not be claimed as valid deliverable
            if self.final_output is not None and not self.completed_agents:
                raise ValueError("Failed execution with zero completed agents cannot have final_output.")

        # 4. Persisted execution requirements
        if self.persisted_execution:
            if not self.task_id:
                raise ValueError("Persisted execution requires a valid task_id; prompt text alone cannot substitute for task identity.")
            if not self.run_id:
                raise ValueError("Persisted execution requires a valid run_id.")

        return self


def validate_dynamic_pipeline_state(state: Dict[str, Any], persisted: bool = False) -> DynamicPipelineStateModel:
    """Validate runtime state dictionary against DynamicPipelineStateModel."""
    try:
        state_dict = dict(state)
        if persisted:
            state_dict["persisted_execution"] = True
        return DynamicPipelineStateModel.model_validate(state_dict)
    except Exception as exc:
        raise RuntimeStateValidationError(f"Runtime state validation failed: {exc}") from exc



