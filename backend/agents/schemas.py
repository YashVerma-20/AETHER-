"""AETHER Agent Data Models and State Definitions.

Defines:
- Structured Pydantic models for agent outputs.
- LangGraph shared execution state.
- Telemetry trace objects.
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from typing_extensions import TypedDict


# --- Structured Agent Output Schemas ---

class ResearcherOutput(BaseModel):
    """Structured output schema for Researcher Agent."""
    facts: List[str] = Field(default_factory=list, description="Verified facts from prompt")
    assumptions: List[str] = Field(default_factory=list, description="Assumptions noted")
    information_gaps: List[str] = Field(default_factory=list, description="Missing or ambiguous information")
    research_summary: str = Field(default="", description="High-level research summary")


class AnalystOutput(BaseModel):
    """Structured output schema for Analyst Agent."""
    implications: List[str] = Field(default_factory=list, description="Key implications")
    tradeoffs: List[str] = Field(default_factory=list, description="Identified trade-offs")
    supported_conclusions: List[str] = Field(default_factory=list, description="Directly supported conclusions")
    speculative_points: List[str] = Field(default_factory=list, description="Uncertain points")
    analytical_recommendation: str = Field(default="", description="Guidance for writer")


class WriterOutput(BaseModel):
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


class ReviewerOutput(BaseModel):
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

