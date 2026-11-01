"""Pure Telemetry & Performance Metrics Calculator.

Computes Category A, C, and D metrics from Phase 5 frozen specifications:
- M-01: Pipeline Completion Status (R_pipeline)
- M-05: Wall-Clock Latency (T_wall)
- M-06: Token Consumption (C_token)
- M-07a: Tri-Objective Pareto Dominance (X ≻ Y)
- M-07b: Baseline-Normalized Efficiency Index (J_eff)
- M-08a: Unique-Agent Utilization Ratio (U_agents)
- M-08b: Total Invocation Count (K_total)

Operates as pure functions with zero database or network dependencies.
"""

from typing import Any, Dict, List, Optional, Set, Tuple
from pydantic import BaseModel, Field


# Canonical nominal baseline 4-agent roles
CANONICAL_BASELINE_ROLES: Set[str] = {"RESEARCHER", "ANALYST", "WRITER", "REVIEWER"}
TIMEOUT_LATENCY_CAP_MS: int = 180_000  # 180 seconds cap per Document 13 M-05


class TelemetryCalculationResult(BaseModel):
    """Aggregated run-level telemetry metrics snapshot."""

    pipeline_completed: bool = Field(..., description="M-01 binary completion flag")
    wall_clock_ms: Optional[int] = Field(None, ge=0, description="M-05 wall clock latency in ms")
    total_tokens: Optional[int] = Field(None, ge=0, description="M-06 total cumulative token count")
    prompt_tokens: Optional[int] = Field(None, ge=0, description="Cumulative prompt token count")
    completion_tokens: Optional[int] = Field(None, ge=0, description="Cumulative completion token count")
    unique_roles_count: int = Field(..., ge=0, description="Number of distinct agent roles invoked")
    unique_agent_utilization: float = Field(
        ..., ge=0.0, le=1.0, description="M-08a utilization ratio |T_unique| / 4.0"
    )
    total_invocations: int = Field(..., ge=0, description="M-08b total node execution calls")
    incomplete_telemetry: bool = Field(
        default=False, description="True if any agent execution record had missing token telemetry"
    )
    is_timed_out: bool = Field(default=False, description="True if run ended via timeout")


def calculate_pipeline_completion(status: Optional[str]) -> bool:
    """Calculate Metric M-01: Pipeline Completion Status (R_pipeline).

    Formula:
        R_pipeline = 1 if status == "COMPLETED" else 0

    Args:
        status: Execution status string (e.g. COMPLETED, FAILED, TIMED_OUT, None).

    Returns:
        Boolean indicating pipeline completion.
    """
    if status is None:
        return False
    return status.strip().upper() == "COMPLETED"


def calculate_wall_clock_latency(
    wall_clock_ms: Optional[int],
    status: Optional[str] = None,
) -> Optional[int]:
    """Calculate Metric M-05: Wall-Clock Latency (T_wall).

    Rules:
        - If timed out: T_wall = T_timeout_cap = 180,000 ms.
        - If negative: ValueError (invalid measurement).
        - If null / failed before start: returns None.

    Args:
        wall_clock_ms: Measured duration in milliseconds.
        status: Run status string.

    Returns:
        Elapsed milliseconds or None.
    """
    normalized_status = status.strip().upper() if status else ""

    if normalized_status == "TIMED_OUT":
        return TIMEOUT_LATENCY_CAP_MS

    if wall_clock_ms is None:
        return None

    if wall_clock_ms < 0:
        raise ValueError(f"Latency cannot be negative: {wall_clock_ms}")

    return wall_clock_ms


def calculate_token_consumption(
    agent_records: Optional[List[Dict[str, Any]]],
) -> Tuple[Optional[int], Optional[int], Optional[int], bool]:
    """Calculate Metric M-06: Token Consumption (C_token).

    Formula:
        C_token = sum_{j=1}^K (p_j + c_j)

    Rules:
        - Missing Ollama metadata is logged as null and excluded from sum,
          flagging incomplete_telemetry = True.
        - If all agent records lack tokens or list is empty, returns (None, None, None, True).
        - Negative tokens raise ValueError.

    Args:
        agent_records: List of agent execution dictionaries or models.

    Returns:
        Tuple of (total_tokens, total_prompt, total_completion, incomplete_telemetry).
    """
    if not agent_records:
        return None, None, None, False

    total_prompt = 0
    total_completion = 0
    had_any_valid_token = False
    incomplete = False

    for rec in agent_records:
        # Support dict or pydantic model attribute access
        p = rec.get("prompt_tokens") if isinstance(rec, dict) else getattr(rec, "prompt_tokens", None)
        c = rec.get("completion_tokens") if isinstance(rec, dict) else getattr(rec, "completion_tokens", None)

        if p is None or c is None:
            incomplete = True
            # If one is present, add it
            if p is not None:
                if p < 0:
                    raise ValueError(f"Negative prompt tokens: {p}")
                total_prompt += p
                had_any_valid_token = True
            if c is not None:
                if c < 0:
                    raise ValueError(f"Negative completion tokens: {c}")
                total_completion += c
                had_any_valid_token = True
        else:
            if p < 0 or c < 0:
                raise ValueError(f"Negative token counts detected: prompt={p}, completion={c}")
            total_prompt += p
            total_completion += c
            had_any_valid_token = True

    if not had_any_valid_token:
        return None, None, None, True

    total = total_prompt + total_completion
    return total, total_prompt, total_completion, incomplete


def calculate_agent_utilization(
    agent_records: Optional[List[Dict[str, Any]]],
) -> Tuple[int, float, int]:
    """Calculate Metrics M-08a and M-08b: Agent Utilization Metrics.

    Formulas:
        M-08a: U_agents = |T_unique| / 4.0
        M-08b: K_total = len(agent_records)

    Args:
        agent_records: List of agent execution records.

    Returns:
        Tuple of (unique_roles_count, unique_agent_utilization, total_invocations).
    """
    if not agent_records:
        return 0, 0.0, 0

    unique_roles = set()
    total_invocations = len(agent_records)

    for rec in agent_records:
        name = rec.get("agent_name") if isinstance(rec, dict) else getattr(rec, "agent_name", "")
        if name:
            # Normalize agent role (e.g. "RESEARCHER_AGENT" -> "RESEARCHER")
            clean_role = name.strip().upper().replace("_AGENT", "")
            unique_roles.add(clean_role)

    unique_count = len(unique_roles)
    # Utilization ratio against 4 nominal baseline roles
    utilization = round(min(unique_count / 4.0, 1.0), 4)

    return unique_count, utilization, total_invocations


def calculate_efficiency_index(
    mean_quality: Optional[float],
    mean_latency_ms: Optional[float],
    ref_latency_ms: float = 30_000.0,
    cap: float = 10.0,
) -> Optional[float]:
    """Calculate Metric M-07b: Baseline-Normalized Efficiency Index (J_eff).

    Formula:
        J_eff = mean_quality * (T_ref / mean_latency_ms)

    Rules:
        - If quality or latency is None or <= 0: returns None.
        - Capped at 10.0 to prevent asymptotic distortion as T -> 0.

    Args:
        mean_quality: Task-level mean output quality in [0.0, 1.0].
        mean_latency_ms: Task-level mean wall-clock latency in ms.
        ref_latency_ms: Frozen baseline reference latency in ms (T_ref).
        cap: Maximum allowed value (default 10.0).

    Returns:
        Continuous scalar J_eff or None.
    """
    if mean_quality is None or mean_latency_ms is None:
        return None

    if mean_latency_ms <= 0 or ref_latency_ms <= 0 or mean_quality < 0:
        return None

    norm_latency = mean_latency_ms / ref_latency_ms
    if norm_latency == 0:
        return None

    j_eff = mean_quality / norm_latency
    return round(min(j_eff, cap), 4)


def evaluate_pareto_dominance(
    q_x: Optional[float],
    t_x: Optional[float],
    c_x: Optional[float],
    q_y: Optional[float],
    t_y: Optional[float],
    c_y: Optional[float],
) -> Tuple[bool, bool]:
    """Evaluate Metric M-07a: Tri-Objective Pareto Dominance (X ≻ Y).

    Formula:
        X ≻ Y iff (Q_X >= Q_Y and T_X <= T_Y and C_X <= C_Y)
                  and (Q_X > Q_Y or T_X < T_Y or C_X < C_Y)

    Objectives:
        - Output Quality (Q): Maximize (↑)
        - Latency (T): Minimize (↓)
        - Token Consumption (C): Minimize (↓)

    Rules:
        - Both conditions must have complete, non-null measurements.
        - If any measurement is missing, comparison is unavailable.

    Args:
        q_x, t_x, c_x: Condition X quality, latency (ms), and tokens.
        q_y, t_y, c_y: Condition Y quality, latency (ms), and tokens.

    Returns:
        Tuple of (dominates: bool, is_available: bool).
    """
    # Check completeness
    if any(v is None for v in (q_x, t_x, c_x, q_y, t_y, c_y)):
        return False, False  # Not available due to incomplete data

    # Weak dominance across all 3 objectives
    weak_dominance = (q_x >= q_y) and (t_x <= t_y) and (c_x <= c_y)

    # Strict inequality on at least one objective
    strict_inequality = (q_x > q_y) or (t_x < t_y) or (c_x < c_y)

    dominates = weak_dominance and strict_inequality
    return dominates, True

