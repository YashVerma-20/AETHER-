"""AETHER Routing and Capability Schemas (Phase 6.1).

Defines explicit, typed data models for:
- Agent capability profiles in the centralized capability registry.
- Structured task analysis results produced by the deterministic task analyzer.

Research Safeguards:
- No historical performance metrics, empirical success rates, or experimental
  outcome data are stored in capability profiles or task analysis results.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, Field


def utcnow() -> datetime:
    """Return timezone-aware current UTC datetime."""
    return datetime.now(timezone.utc)


class AgentCapabilityProfile(BaseModel):
    """Explicit, typed capability profile for an AETHER agent.

    Maintains operational specifications, supported scopes, contracts,
    and constraints without any historical performance scores.
    """

    agent_id: str = Field(
        ...,
        description="Stable canonical agent identifier (e.g., 'researcher', 'analyst', 'writer', 'reviewer')",
    )
    display_name: str = Field(
        ...,
        description="Human-readable display name (e.g., 'Researcher')",
    )
    role_description: str = Field(
        ...,
        description="Core operational role and architectural purpose within the collaborative team",
    )
    supported_domains: List[str] = Field(
        default_factory=list,
        description="Benchmark and application domains supported by this agent",
    )
    supported_complexities: List[int] = Field(
        default_factory=lambda: [1, 2, 3],
        description="Supported complexity tiers (1=Low, 2=Moderate, 3=High)",
    )
    input_requirements: List[str] = Field(
        default_factory=list,
        description="Input context fields and upstream artifacts required by this agent",
    )
    output_contract: Dict[str, Any] = Field(
        default_factory=dict,
        description="Schema specification for the agent's structured JSON output",
    )
    capabilities: List[str] = Field(
        default_factory=list,
        description="Fine-grained functional capabilities provided by this agent",
    )
    token_weight: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Proportional share of token consumption estimated from baseline execution evidence",
    )
    execution_constraints: Dict[str, Any] = Field(
        default_factory=dict,
        description="Operational constraints (e.g., max retries, timeout ceiling, tool requirements)",
    )
    compatible_agents: List[str] = Field(
        default_factory=list,
        description="List of agent IDs this agent can interface with directly in a collaboration topology",
    )
    is_available: bool = Field(
        default=True,
        description="Whether this agent is currently active and available for team selection",
    )


class TaskAnalysisResult(BaseModel):
    """Structured representation of task characteristics produced by the Deterministic Task Analyzer.

    Extracts operational requirements for team selection without accessing
    historical performance memory or empirical aggregates.
    """

    task_key: Optional[str] = Field(
        default=None,
        description="Authoritative task key if pre-registered (e.g., 'AETHER-TASK-001')",
    )
    domain: str = Field(
        ...,
        description="Classified or authoritative task domain",
    )
    complexity_level: int = Field(
        ...,
        ge=1,
        le=3,
        description="Classified or authoritative complexity tier (1=Low, 2=Moderate, 3=High)",
    )
    required_capabilities: List[str] = Field(
        default_factory=list,
        description="Capabilities required to execute and fulfill this task",
    )
    expected_output_type: str = Field(
        ...,
        description="Format category of expected output (e.g., 'MARKDOWN_DOCUMENT', 'JSON_OBJECT', 'STRUCTURED_REPORT')",
    )
    deterministic_constraints: Dict[str, Any] = Field(
        default_factory=dict,
        description="Explicit deterministic constraints extracted or registered for the task",
    )
    latency_budget_ms: Optional[int] = Field(
        default=None,
        gt=0,
        description="Optional maximum wall-clock latency budget in milliseconds",
    )
    token_budget: Optional[int] = Field(
        default=None,
        gt=0,
        description="Optional maximum total token budget",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Analysis confidence (1.0 for registered benchmark tasks; lower for uncertain custom tasks)",
    )
    ambiguities: List[str] = Field(
        default_factory=list,
        description="Explicit list of identified uncertainties, conflicting signals, or missing parameters",
    )
    metadata_source: str = Field(
        ...,
        description="Provenance of analysis ('BENCHMARK_CATALOG', 'DATABASE_RECORD', or 'DETERMINISTIC_INFERENCE')",
    )
    analyzed_at: datetime = Field(
        default_factory=utcnow,
        description="Timestamp when analysis was performed",
    )


class HeuristicSelectionResult(BaseModel):
    """Structured decision output produced by the Group B Heuristic Selector.

    Contains the selected team, ordered topology, explainable rationale,
    rule traces, and capability gap analysis.
    """

    decision_id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        description="Unique identifier for this team selection decision",
    )
    run_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Optional associated experimental run UUID (None if decision occurs prior to run creation)",
    )
    task_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Optional associated task UUID",
    )
    task_key: Optional[str] = Field(
        default=None,
        description="Optional associated task key (e.g., 'AETHER-TASK-001')",
    )
    condition_id: str = Field(
        default="GROUP_B",
        description="Experimental condition identifier (strictly 'GROUP_B')",
    )
    selected_team: List[str] = Field(
        ...,
        description="List of selected canonical agent IDs (e.g., ['analyst', 'writer'])",
    )
    selected_topology: List[str] = Field(
        ...,
        description="Ordered list of agent display names defining collaboration topology (e.g., ['Analyst', 'Writer'])",
    )
    candidate_topologies: List[List[str]] = Field(
        default_factory=list,
        description="Alternative candidate topologies evaluated during rule processing",
    )
    triggered_rule_ids: List[str] = Field(
        default_factory=list,
        description="Ordered list of heuristic rule identifiers that fired to determine the selection",
    )
    capability_gap_vector: Dict[str, Any] = Field(
        default_factory=dict,
        description="Audit mapping of required capabilities vs. capabilities provided by selected team",
    )
    has_unresolved_gaps: bool = Field(
        default=False,
        description="Flag indicating whether any required capabilities remain uncovered after fallback",
    )
    resource_thresholds_applied: Dict[str, Any] = Field(
        default_factory=dict,
        description="Explicit record of provisional resource prune thresholds used during evaluation",
    )
    justification_text: str = Field(
        ...,
        description="Human-readable justification synthesizing the selection decision",
    )
    rule_rationale: str = Field(
        ...,
        description="Technical breakdown of heuristic rules and parameters evaluated",
    )
    tradeoff_analysis: str = Field(
        ...,
        description="Analysis of architectural trade-offs, resource savings, and rejected candidate topologies",
    )
    agent_necessity_explanations: Dict[str, str] = Field(
        default_factory=dict,
        description="Per-agent explanation stating why each selected agent is required",
    )
    historical_case_ids: List[str] = Field(
        default_factory=list,
        description="Referenced historical case UUIDs (strictly empty list for Group B)",
    )
    confidence_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Selection confidence score inherited from task analysis",
    )
    latency_estimate_ms: Optional[int] = Field(
        default=None,
        description="Theoretical estimated latency ceiling based on selected agent composition",
    )
    registry_version: str = Field(
        default="v1.0",
        description="Version of agent capability registry used during selection",
    )
    selector_version: str = Field(
        default="v1.0",
        description="Version of the heuristic team selection engine",
    )
    created_at: datetime = Field(
        default_factory=utcnow,
        description="Timestamp when selection decision was generated",
    )


class HistoricalTopologyAggregate(BaseModel):
    """Aggregate performance summary for a specific topology signature in an evidence cell.

    Adheres strictly to Protocol 1 calibration evidence boundaries.
    """

    task_category: str = Field(..., description="Task domain category")
    complexity_level: Optional[int] = Field(
        None,
        description="Complexity tier (1=Low, 2=Moderate, 3=High; None for domain-wide)",
    )
    topology_signature: str = Field(
        ...,
        description="Canonical topology signature, e.g. 'Analyst->Writer'",
    )
    protocol_origin: str = Field(
        default="CALIBRATION",
        description="Protocol origin, strictly 'CALIBRATION'",
    )
    source_run_ids: List[str] = Field(
        default_factory=list,
        description="List of contributing experimental run UUIDs",
    )
    distinct_task_ids: List[str] = Field(
        default_factory=list,
        description="List of unique benchmark task UUIDs contributing to this partition",
    )
    sample_count: int = Field(
        default=0,
        ge=0,
        description="Total eligible run observations N_runs",
    )
    distinct_tasks: int = Field(
        default=0,
        ge=0,
        description="Unique distinct benchmark task count N_tasks",
    )
    mean_quality_score: Optional[float] = Field(
        None,
        ge=0.0,
        le=1.0,
        description="Empirical arithmetic mean quality score Q_bar",
    )
    std_quality_score: Optional[float] = Field(
        None,
        ge=0.0,
        description="Sample standard deviation of quality s_Q",
    )
    mean_wall_clock_ms: Optional[float] = Field(
        None,
        gt=0.0,
        description="Empirical arithmetic mean wall-clock latency in ms T_bar",
    )
    std_wall_clock_ms: Optional[float] = Field(
        None,
        ge=0.0,
        description="Sample standard deviation of wall-clock latency s_T",
    )
    mean_tokens: Optional[float] = Field(
        None,
        ge=0.0,
        description="Empirical arithmetic mean tokens C_bar",
    )
    success_rate: Optional[float] = Field(
        None,
        ge=0.0,
        le=100.0,
        description="Empirical task success rate percentage (0.0 to 100.0)",
    )
    shrinkage_weight: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Hierarchical evidence shrinkage weight (1.0 exact, 0.5 domain, 0.2 global)",
    )
    lookup_level: str = Field(
        default="EXACT_CELL",
        description="Lookup tier: 'EXACT_CELL', 'DOMAIN_TOPOLOGY', 'GLOBAL_TOPOLOGY'",
    )

    @property
    def task_success_rate(self) -> Optional[float]:
        """Alias for success_rate."""
        return self.success_rate

    @property
    def mean_latency_ms(self) -> Optional[float]:
        """Alias for mean_wall_clock_ms."""
        return self.mean_wall_clock_ms

    @property
    def std_latency_ms(self) -> Optional[float]:
        """Alias for std_wall_clock_ms."""
        return self.std_wall_clock_ms

    @property
    def mean_token_cost(self) -> Optional[float]:
        """Alias for mean_tokens."""
        return self.mean_tokens


class EvidenceSnapshotModel(BaseModel):
    """Immutable evidence snapshot representation for Group C adaptive selection.

    Enforces prequential calibration isolation and frozen held-out snapshot isolation.
    """

    snapshot_id: str = Field(
        ...,
        description="Unique snapshot identifier, e.g. 'CALIB_SNAPSHOT_T012' or 'FROZEN_S40'",
    )
    protocol_origin: str = Field(
        default="CALIBRATION",
        description="Protocol origin, strictly 'CALIBRATION'",
    )
    protocol_split: str = Field(
        default="CALIBRATION",
        description="Protocol split category: 'CALIBRATION' or 'HELD_OUT'",
    )
    watermark: int = Field(
        default=0,
        ge=0,
        le=40,
        description="Maximum included benchmark task index cutoff (0 <= watermark <= 40)",
    )
    is_frozen: bool = Field(
        default=False,
        description="Whether snapshot is frozen (e.g. for held-out evaluation)",
    )
    as_of_task_id: Optional[str] = Field(
        None,
        description="Task ID up to which calibration evidence was admitted",
    )
    excluded_task_ids: List[str] = Field(
        default_factory=list,
        description="Task IDs explicitly excluded from this snapshot (e.g. current task)",
    )
    source_run_ids: List[str] = Field(
        default_factory=list,
        description="Traceable list of contributing experimental run IDs",
    )
    fingerprint: Optional[str] = Field(
        default=None,
        description="Deterministic SHA-256 content fingerprint of canonical snapshot data",
    )
    records: List[HistoricalTopologyAggregate] = Field(
        default_factory=list,
        description="Aggregated historical evidence items",
    )
    created_at: datetime = Field(
        default_factory=utcnow,
        description="Snapshot creation timestamp",
    )


class AdaptiveSelectionResult(BaseModel):
    """Structured decision output produced by the Group C History-Informed Adaptive Selector.

    Adheres strictly to Hypothesis 4 explainability contracts, Protocol 1 provenance,
    and fallback delegation semantics.
    """

    decision_id: uuid.UUID = Field(
        default_factory=uuid.uuid4,
        description="Unique identifier for this selection decision",
    )
    run_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Optional associated experimental run UUID",
    )
    task_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Optional associated task UUID",
    )
    task_key: Optional[str] = Field(
        default=None,
        description="Optional associated task key (e.g., 'AETHER-TASK-001')",
    )
    condition_id: str = Field(
        default="GROUP_C",
        description="Experimental condition identifier (strictly 'GROUP_C')",
    )
    status: str = Field(
        default="SUCCESS",
        description="Decision status: 'SUCCESS', 'FALLBACK_APPLIED', or 'INFEASIBLE_TASK'",
    )
    selected_team: List[str] = Field(
        default_factory=list,
        description="Canonical agent IDs (e.g., ['analyst', 'writer'])",
    )
    selected_topology: List[str] = Field(
        default_factory=list,
        description="Ordered agent display names (e.g., ['Analyst', 'Writer'])",
    )
    candidate_topologies: List[List[str]] = Field(
        default_factory=list,
        description="Alternative candidate topologies evaluated",
    )
    sample_counts_by_topology: Dict[str, Dict[str, int]] = Field(
        default_factory=dict,
        description="N_tasks and N_runs evaluated per candidate",
    )
    posterior_parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Bayesian posterior distribution parameters for evaluated candidate topologies",
    )
    sampled_metrics: Dict[str, Dict[str, float]] = Field(
        default_factory=dict,
        description="Multi-objective Thompson sampling metric draws for evaluated candidate topologies",
    )
    sampled_utilities: Dict[str, float] = Field(
        default_factory=dict,
        description="Pareto-filtered constrained utilities computed for evaluated candidate topologies",
    )
    cold_start_fallback_triggered: bool = Field(
        default=False,
        description="Whether cold-start threshold fallback was triggered",
    )
    fallback_type: Optional[str] = Field(
        default=None,
        description="Fallback type if applicable, e.g. 'COLD_START_DELEGATION' or 'CAPABILITY_EXHAUSTION_DELEGATION'",
    )
    delegated_to_condition: Optional[str] = Field(
        default=None,
        description="Target condition delegated to, strictly 'GROUP_B' if fallback",
    )
    historical_case_ids: List[str] = Field(
        default_factory=list,
        description="Referenced historical run UUIDs contributing to the selected topology",
    )
    capability_gap_vector: Dict[str, Any] = Field(
        default_factory=dict,
        description="Audit mapping of required capabilities vs capabilities provided",
    )
    has_unresolved_gaps: bool = Field(
        default=False,
        description="Flag indicating whether any required capabilities remain uncovered",
    )
    justification_text: str = Field(
        ...,
        description="Human-readable justification synthesizing the selection decision",
    )
    rule_rationale: str = Field(
        ...,
        description="Technical breakdown of admission checks, lookup levels, and fallback traces",
    )
    tradeoff_analysis: str = Field(
        default="",
        description="Architectural trade-off analysis",
    )
    random_seed_used: Optional[int] = Field(
        default=None,
        description="Random seed used for deterministic selection replay",
    )
    prng_algorithm: str = Field(
        default="numpy.random.PCG64",
        description="PRNG algorithm specification",
    )
    evidence_snapshot_id: Optional[str] = Field(
        default=None,
        description="Identifier of the historical evidence snapshot used",
    )
    confidence_score: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Selection confidence score",
    )
    selector_version: str = Field(
        default="GroupC-Foundation-v1.0",
        description="Version of the Group C adaptive selection engine",
    )
    created_at: datetime = Field(
        default_factory=utcnow,
        description="Timestamp when selection decision was generated",
    )


