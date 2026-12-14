"""AETHER Pydantic Validation Schemas.

Defines schemas for foundational health endpoints and initial data contracts.
"""

import uuid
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
    run_id: Optional[str] = Field(default=None, description="Optional client-generated run ID for live tracking")
    task_key: Optional[str] = Field(None, description="Optional unique task key; generated if omitted")
    title: Optional[str] = Field(None, description="Task title")
    prompt: Optional[str] = Field(default=None, min_length=5, description="Full prompt text; optional if task is pre-registered in database")
    category: Optional[str] = Field(default=None, description="Task domain category: RESEARCH, ANALYSIS, WRITING, CODE")
    complexity_level: Optional[int] = Field(default=None, ge=1, le=3, description="Complexity level (1=Low, 2=Moderate, 3=High)")
    protocol_split: Optional[str] = Field(default=None, description="Optional protocol split hint (CALIBRATION, HELD_OUT, CUSTOM)")
    deterministic_constraints: Dict[str, Any] = Field(default_factory=dict, description="Constraints/rules dictionary")
    latency_budget_ms: Optional[int] = Field(default=None, ge=1, description="Optional operational wall-clock latency budget in milliseconds")
    token_budget: Optional[int] = Field(default=None, ge=1, description="Optional operational token expenditure budget")
    condition_id: Optional[str] = Field(default=None, description="Experimental condition ID: GROUP_A, GROUP_B, GROUP_C for controlled benchmark runs; CUSTOM for custom runs")
    execution_mode: Optional[str] = Field(default=None, description="Optional explicit mode: 'CONTROLLED' or 'CUSTOM'")
    is_preview: bool = Field(default=False, description="Whether this execution is an untrusted preview/test run")
    evaluator_type: str = Field(default="AUTOMATED", description="Evaluator partition: AUTOMATED, HUMAN, ADJUDICATED")
    rubric_scores: Optional[Dict[str, Optional[float]]] = Field(
        default=None,
        description="Optional discrete rubric anchor scores: correctness, completeness, coherence, relevance (untrusted preview only)",
    )
    batch_id: Optional[uuid.UUID] = Field(default=None, description="Optional experiment batch ID")
    persist_to_db: bool = Field(default=True, description="Whether to persist execution records to PostgreSQL")
    async_mode: bool = Field(default=False, description="When true, accept task, pre-register run, start execution in background, and return accepted response with run_id immediately")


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
    attempts: Optional[int] = Field(default=1, description="Number of retry attempts executed")
    token_measurement_status: Optional[str] = Field(default="COMPLETE", description="COMPLETE, PARTIAL, or UNMEASURED")
    prompt_tokens_status: Optional[str] = Field(default="COMPLETE", description="COMPLETE, PARTIAL, or UNMEASURED")
    completion_tokens_status: Optional[str] = Field(default="COMPLETE", description="COMPLETE, PARTIAL, or UNMEASURED")
    known_tokens_subtotal: Optional[int] = Field(default=None, description="Known subtotal of measured tokens")


class EvaluationSummary(BaseModel):
    """Structured summary of Phase 5 evaluation results."""
    evaluation_id: Optional[str] = None
    evaluator_type: str = "AUTOMATED"
    evaluator_status: str = "SUCCESS"  # SUCCESS, INCOMPLETE, FAILED
    task_success: Optional[bool] = None  # True, False, or None
    task_success_reason: Optional[str] = None
    rubric_quality_score: Optional[float] = None
    rubric_correctness: Optional[float] = None
    rubric_completeness: Optional[float] = None
    rubric_coherence: Optional[float] = None
    rubric_relevance: Optional[float] = None
    constraint_success: Optional[bool] = None
    constraint_score: Optional[float] = None
    constraint_details: Optional[Dict[str, Any]] = None
    pipeline_completion: bool = True


class TaskAggregateSummary(BaseModel):
    """Summary of cell-level performance aggregations."""
    aggregate_id: Optional[str] = None
    task_success_rate: Optional[float] = None
    evaluation_coverage: Optional[float] = None
    mean_quality: Optional[float] = None
    std_quality: Optional[float] = None
    mean_latency_ms: Optional[float] = None
    std_latency_ms: Optional[float] = None
    mean_total_tokens: Optional[float] = None
    efficiency_index_j_eff: Optional[float] = None
    aggregation_status: Optional[str] = None
    pareto_eligible: bool = False


class HistoricalUpdateSummary(BaseModel):
    """Summary of empirical experience store update for Group C."""
    status: str
    record_id: Optional[str] = None
    failed_gate: Optional[str] = None
    reason: Optional[str] = None
    sample_count: Optional[int] = None


class TaskExecutionResponse(BaseModel):
    """Response payload returned upon task execution completion."""
    task_id: Optional[str] = None
    run_id: Optional[str] = None
    condition_id: str = "GROUP_A"
    status: str  # COMPLETED, FAILED, or PENDING/ACCEPTED
    total_wall_clock_ms: int = Field(default=0, description="Total wall-clock latency in ms")
    total_tokens: Optional[int] = None
    total_prompt_tokens: Optional[int] = None
    total_completion_tokens: Optional[int] = None
    token_measurement_status: Optional[str] = Field(default="COMPLETE", description="COMPLETE, PARTIAL, or UNMEASURED")
    prompt_tokens_status: Optional[str] = Field(default="COMPLETE", description="COMPLETE, PARTIAL, or UNMEASURED")
    completion_tokens_status: Optional[str] = Field(default="COMPLETE", description="COMPLETE, PARTIAL, or UNMEASURED")
    known_tokens_subtotal: Optional[int] = Field(default=None, description="Known subtotal of measured tokens")
    final_output: Optional[str] = None
    final_answer: Optional[str] = Field(default=None, description="Final reviewed answer produced by multi-agent workflow")
    deliverable: Optional[str] = Field(default=None, description="Deliverable markdown text produced by Writer and reviewed")
    reviewer_passed: Optional[bool] = None
    latency_budget_ms: Optional[int] = Field(default=None, description="Operational latency budget in milliseconds")
    token_budget: Optional[int] = Field(default=None, description="Operational token expenditure budget")
    agent_outputs: List[AgentOutputSummary] = Field(default_factory=list)
    selected_topology: Optional[List[str]] = Field(default=None, description="Ordered list of agent roles executed")
    collaboration_traces: Optional[List[Dict[str, Any]]] = Field(default=None, description="Recorded inter-agent handoff traces")
    evaluation: Optional[EvaluationSummary] = None
    aggregation: Optional[TaskAggregateSummary] = None
    historical_update: Optional[HistoricalUpdateSummary] = None
    error_message: Optional[str] = None


# --- Phase 8.2 Read API Schemas ---

class TaskConstraints(BaseModel):
    maxTokens: Optional[int] = None
    maxLatencyMs: Optional[int] = None


class BenchmarkTaskResponse(BaseModel):
    taskId: str
    task_key: Optional[str] = None
    title: str
    domain: str
    category: Optional[str] = None
    complexity: str
    complexity_level: Optional[int] = None
    split: str
    protocol_split: Optional[str] = None
    status: str = "ready"
    description: str
    prompt: Optional[str] = None
    constraints: TaskConstraints = Field(default_factory=TaskConstraints)
    deterministic_constraints: Dict[str, Any] = Field(default_factory=dict)


class BenchmarkCatalogResponse(BaseModel):
    metadata: Dict[str, Any]
    tasks: List[BenchmarkTaskResponse]


class AgentStepSchema(BaseModel):
    role: str
    order: int
    status: str
    attempts: int = 1
    latencyMs: Optional[int] = None
    tokensIn: Optional[int] = None
    tokensOut: Optional[int] = None
    startedAt: Optional[str] = None
    finishedAt: Optional[str] = None
    error: Optional[str] = None
    output: Optional[str] = None


class HandoffSchema(BaseModel):
    from_role: str = Field(..., alias="from")
    to: str
    status: str = "accepted"
    validated: Optional[bool] = None
    payloadSummary: Optional[str] = None

    model_config = {"populate_by_name": True}


class SelectionCandidateSchema(BaseModel):
    role: str
    selected: bool
    reason: str


class SelectionRationaleSchema(BaseModel):
    group: str
    summary: str
    coldStart: Optional[bool] = None
    evidenceCount: Optional[int] = None
    snapshotId: Optional[str] = None
    candidates: List[SelectionCandidateSchema] = Field(default_factory=list)


class RubricScoresSchema(BaseModel):
    correctness: Optional[float] = None
    completeness: Optional[float] = None
    coherence: Optional[float] = None
    relevance: Optional[float] = None


class EvaluationDetailSchema(BaseModel):
    status: str
    taskSuccess: Optional[bool] = None
    scores: RubricScoresSchema = Field(default_factory=RubricScoresSchema)
    constraintsMet: Optional[bool] = None
    tokenCompleteness: str = "complete"
    notes: Optional[str] = None


class LogEntrySchema(BaseModel):
    at: str
    level: str
    agent: Optional[str] = None
    message: str


class ExecutionRunDetailResponse(BaseModel):
    runId: str
    taskId: Optional[str] = None
    taskTitle: str
    group: str
    status: str
    createdAt: str
    completedAt: Optional[str] = None
    totalLatencyMs: Optional[int] = None
    totalTokens: Optional[int] = None
    steps: List[AgentStepSchema] = Field(default_factory=list)
    handoffs: List[HandoffSchema] = Field(default_factory=list)
    rationale: Optional[SelectionRationaleSchema] = None
    evaluation: Optional[EvaluationDetailSchema] = None
    deliverable: Optional[str] = None
    final_answer: Optional[str] = None
    final_output: Optional[str] = None
    finalAnswer: Optional[str] = None
    logs: List[LogEntrySchema] = Field(default_factory=list)
    raw: Optional[Dict[str, Any]] = None

    # Snake_case aliases for client convenience
    run_id: Optional[str] = None
    task_id: Optional[str] = None
    condition_id: Optional[str] = None
    total_wall_clock_ms: Optional[int] = None


class RunTracesResponse(BaseModel):
    run_id: str
    steps: List[AgentStepSchema] = Field(default_factory=list)
    handoffs: List[HandoffSchema] = Field(default_factory=list)


class RunEvaluationDetailResponse(BaseModel):
    run_id: str
    evaluation: Optional[EvaluationDetailSchema] = None
    evaluations: List[Dict[str, Any]] = Field(default_factory=list)


class ExperimentBatchSummary(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    status: str
    created_at: str
    finalized_at: Optional[str] = None
    total_runs: int = 0
    completed_runs: int = 0


class ExperimentBatchDetailResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    status: str
    created_at: str
    finalized_at: Optional[str] = None
    finalized_by: Optional[str] = None
    runs: List[ExecutionRunDetailResponse] = Field(default_factory=list)


class GroupSummarySchema(BaseModel):
    group: str
    runs: int
    successRate: Optional[float] = None
    meanQuality: Optional[float] = None
    meanLatencyMs: Optional[float] = None
    meanTokens: Optional[float] = None


class AgentUtilizationSchema(BaseModel):
    role: str
    invocations: int


class TrendPointSchema(BaseModel):
    label: str
    A: Optional[float] = None
    B: Optional[float] = None
    C: Optional[float] = None


class DashboardSummaryResponse(BaseModel):
    totalRuns: int
    succeeded: int
    failed: int
    meanLatencyMs: Optional[float] = None
    totalTokens: Optional[int] = None
    tokenCompleteness: str = "complete"
    agentUtilization: List[AgentUtilizationSchema] = Field(default_factory=list)
    groups: List[GroupSummarySchema] = Field(default_factory=list)
    trend: List[TrendPointSchema] = Field(default_factory=list)
    recentRuns: List[ExecutionRunDetailResponse] = Field(default_factory=list)


class ConditionComparisonItem(BaseModel):
    task_id: str
    task_key: str
    condition_id: str
    task_success_rate: Optional[float] = None
    mean_quality: Optional[float] = None
    mean_latency_ms: Optional[float] = None
    mean_total_tokens: Optional[float] = None
    efficiency_index_j_eff: Optional[float] = None
    aggregation_status: str
    pareto_eligible: bool


class PosteriorSchema(BaseModel):
    role: str
    alpha: float
    beta: float
    thompsonSample: Optional[float] = None


class ParetoPointSchema(BaseModel):
    id: str
    group: str
    quality: float
    latencyMs: int
    tokens: Optional[int] = None
    onFrontier: bool


class AdaptiveDecisionSchema(BaseModel):
    decisionId: str
    runId: str
    group: str
    at: str
    selected: List[str]
    summary: str


class AdaptiveOverviewResponse(BaseModel):
    coldStart: Optional[bool] = None
    eligibleEvidence: Optional[int] = None
    latestSnapshotId: Optional[str] = None
    posteriors: List[PosteriorSchema] = Field(default_factory=list)
    pareto: List[ParetoPointSchema] = Field(default_factory=list)
    decisions: List[AdaptiveDecisionSchema] = Field(default_factory=list)
    groups: List[GroupSummarySchema] = Field(default_factory=list)


class AgentHistorySchema(BaseModel):
    role: str
    eligibleSamples: int
    heldOutSamples: int
    successes: int
    failures: int
    meanQuality: Optional[float] = None
    meanLatencyMs: Optional[float] = None
    meanTokens: Optional[float] = None


class HistorySnapshotSchema(BaseModel):
    snapshotId: str
    kind: str
    createdAt: str
    taskCount: int
    contributesToLearning: bool


class HeatCellSchema(BaseModel):
    role: str
    domain: str
    meanQuality: Optional[float] = None
    samples: int


class RepetitionBarrierSchema(BaseModel):
    status: str
    detail: Optional[str] = None


class HistoryOverviewResponse(BaseModel):
    agents: List[AgentHistorySchema] = Field(default_factory=list)
    snapshots: List[HistorySnapshotSchema] = Field(default_factory=list)
    heatmap: List[HeatCellSchema] = Field(default_factory=list)
    trend: List[TrendPointSchema] = Field(default_factory=list)
    repetitionBarrier: RepetitionBarrierSchema


class SystemModelResponse(BaseModel):
    name: str
    available: bool

