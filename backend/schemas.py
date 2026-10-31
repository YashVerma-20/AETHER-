"""AETHER Pydantic Validation Schemas.

Defines schemas for foundational health endpoints and initial data contracts.
"""

from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class HealthStatusResponse(BaseModel):
    """Schema for basic application health check."""

    status: str = Field(..., description="Application operational status")
    environment: str = Field(..., description="Current running environment")
    version: str = Field(..., description="AETHER application version")


class DatabaseHealthResponse(BaseModel):
    """Schema for live database connectivity check."""

    status: str = Field(..., description="Database connectivity status: healthy or unhealthy")
    connected: bool = Field(..., description="Boolean flag confirming live connection")
    database: str = Field(..., description="Target database name")
    port: int = Field(..., description="PostgreSQL TCP port")
    version: Optional[str] = Field(None, description="PostgreSQL server version string")
    error: Optional[str] = Field(None, description="Error detail if connection fails")


# --- Task Execution API Request and Response Schemas ---

class TaskExecutionRequest(BaseModel):
    """Request payload for initiating multi-agent workflow execution."""
    task_key: Optional[str] = Field(None, description="Optional unique task key; generated if omitted")
    title: Optional[str] = Field(None, description="Task title")
    prompt: str = Field(..., min_length=5, description="Full prompt text for the task")
    category: str = Field(default="RESEARCH", description="Task domain category: RESEARCH, ANALYSIS, WRITING, CODE")
    complexity_level: int = Field(default=1, ge=1, le=3, description="Complexity level (1=Low, 2=Moderate, 3=High)")
    protocol_split: str = Field(default="CALIBRATION", description="CALIBRATION vs HELD_OUT")
    deterministic_constraints: Dict[str, Any] = Field(default_factory=dict, description="Constraints/rules dictionary")
    persist_to_db: bool = Field(default=True, description="Whether to persist execution records to PostgreSQL")


class AgentOutputSummary(BaseModel):
    """Summary of an individual agent node execution."""
    agent_name: str
    execution_order: int
    status: str
    latency_ms: int
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    structured_output: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


class TaskExecutionResponse(BaseModel):
    """Response payload returned upon task execution completion."""
    task_id: Optional[str] = None
    run_id: Optional[str] = None
    condition_id: str = "GROUP_A"
    status: str  # COMPLETED or FAILED
    total_wall_clock_ms: int
    total_tokens: Optional[int] = None
    total_prompt_tokens: Optional[int] = None
    total_completion_tokens: Optional[int] = None
    final_output: Optional[str] = None
    reviewer_passed: Optional[bool] = None
    agent_outputs: List[AgentOutputSummary] = Field(default_factory=list)
    error_message: Optional[str] = None

