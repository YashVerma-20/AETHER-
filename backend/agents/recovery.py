"""AETHER Conditional Transitions and Failure Recovery Layer (Phase 7.3).

Provides bounded failure classification, controlled retry policies, attempt-level
telemetry tracing, and conditional LangGraph execution transitions.
"""

import asyncio
import logging
import time
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

from pydantic import BaseModel, Field

from backend.agents.pipeline import safe_json_parse
from backend.agents.schemas import AgentNodeTrace

logger = logging.getLogger(__name__)


class FailureCategory(str, Enum):
    """Taxonomy of observable failure modes in multi-agent execution."""
    TRANSIENT_RUNTIME_ERROR = "TRANSIENT_RUNTIME_ERROR"
    MODEL_TIMEOUT = "MODEL_TIMEOUT"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    RATE_LIMIT_OR_RESOURCE_LIMIT = "RATE_LIMIT_OR_RESOURCE_LIMIT"
    INVALID_OUTPUT = "INVALID_OUTPUT"
    SCHEMA_VALIDATION_FAILURE = "SCHEMA_VALIDATION_FAILURE"
    COMMUNICATION_FAILURE = "COMMUNICATION_FAILURE"
    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
    UNKNOWN_ERROR = "UNKNOWN_ERROR"


RETRYABLE_CATEGORIES: Set[FailureCategory] = {
    FailureCategory.TRANSIENT_RUNTIME_ERROR,
    FailureCategory.MODEL_TIMEOUT,
    FailureCategory.MODEL_UNAVAILABLE,
}


def classify_failure(
    exc: Optional[Exception] = None,
    is_malformed: bool = False,
    parse_error: Optional[str] = None,
) -> FailureCategory:
    """Classify an execution failure or malformed payload into the failure taxonomy."""
    # 1. Output parsing and validation errors
    if is_malformed:
        err_str = (parse_error or "").lower()
        if any(w in err_str for w in ("validation", "value error", "field", "type", "missing")):
            return FailureCategory.SCHEMA_VALIDATION_FAILURE
        return FailureCategory.INVALID_OUTPUT

    # 2. Exception inspection
    if exc is not None:
        exc_str = str(exc).lower()
        exc_type = type(exc).__name__.lower()

        # Timeout classification
        if isinstance(exc, (TimeoutError, asyncio.TimeoutError)) or "timeout" in exc_str or "timed out" in exc_str:
            return FailureCategory.MODEL_TIMEOUT

        # Service unavailable / 500 / 502 / 503 / 504 / Server errors
        if any(code in exc_str for code in ("500", "502", "503", "504", "server error", "internal server error", "bad gateway", "unavailable", "server overloaded")):
            return FailureCategory.MODEL_UNAVAILABLE

        # Rate limits / Resource limits
        if "429" in exc_str or "rate limit" in exc_str or "resource limit" in exc_str or "quota" in exc_str:
            return FailureCategory.RATE_LIMIT_OR_RESOURCE_LIMIT

        # Transient runtime / network errors
        if isinstance(exc, (ConnectionError, ConnectionResetError, BrokenPipeError, ConnectionRefusedError)) or \
           any(w in exc_str for w in ("connection", "transient", "network", "reset by peer", "broken pipe", "stream disconnected")):
            return FailureCategory.TRANSIENT_RUNTIME_ERROR

        # Communication handoff errors
        if "communication" in exc_type or "communication" in exc_str or "handoff" in exc_str:
            return FailureCategory.COMMUNICATION_FAILURE

        # Configuration or identity errors
        if any(w in exc_str for w in ("topology", "configuration", "identity", "unauthorized", "unregistered", "prompt text")):
            return FailureCategory.CONFIGURATION_ERROR

        return FailureCategory.UNKNOWN_ERROR

    return FailureCategory.UNKNOWN_ERROR


def is_retryable_failure(category: FailureCategory) -> bool:
    """Determine whether an error category is eligible for bounded retry."""
    return category in RETRYABLE_CATEGORIES


class RetryPolicy(BaseModel):
    """Bounded retry policy configuration."""
    max_retries: int = Field(default=2, ge=0, le=5, description="Maximum number of retries after initial attempt")
    max_total_attempts: int = Field(default=3, ge=1, le=6, description="Maximum total attempts per agent invocation")
    retryable_categories: List[str] = Field(
        default_factory=lambda: [c.value for c in RETRYABLE_CATEGORIES],
        description="Categories permitted to trigger retry",
    )


class AgentAttemptTrace(BaseModel):
    """Fine-grained execution telemetry captured for an individual model invocation attempt."""
    attempt_number: int = Field(..., ge=1, description="1-indexed attempt number for this agent")
    started_at: str = Field(..., description="ISO 8601 UTC timestamp of attempt start")
    completed_at: str = Field(..., description="ISO 8601 UTC timestamp of attempt completion")
    latency_ms: int = Field(default=0, ge=0, description="Latency of this specific attempt in ms")
    prompt_tokens: Optional[int] = Field(default=None, ge=0, description="Prompt tokens for this attempt")
    completion_tokens: Optional[int] = Field(default=None, ge=0, description="Completion tokens for this attempt")
    prompt_tokens_status: str = Field(default="COMPLETE", description="COMPLETE or UNMEASURED")
    completion_tokens_status: str = Field(default="COMPLETE", description="COMPLETE or UNMEASURED")
    token_measurement_status: str = Field(default="COMPLETE", description="COMPLETE, PARTIAL, or UNMEASURED")
    status: str = Field(..., description="COMPLETED, FAILED, or MALFORMED_OUTPUT")
    failure_category: Optional[str] = Field(default=None, description="Category of failure if attempt failed")
    error_message: Optional[str] = Field(default=None, description="Error diagnostics for this attempt")


def _evaluate_attempt_token_status(p_tok: Optional[int], c_tok: Optional[int]) -> Tuple[str, str, str]:
    """Classify per-field and overall token completeness for an individual physical attempt."""
    p_status = "COMPLETE" if p_tok is not None else "UNMEASURED"
    c_status = "COMPLETE" if c_tok is not None else "UNMEASURED"
    if p_status == "COMPLETE" and c_status == "COMPLETE":
        overall = "COMPLETE"
    elif p_status == "UNMEASURED" and c_status == "UNMEASURED":
        overall = "UNMEASURED"
    else:
        overall = "PARTIAL"
    return p_status, c_status, overall


def execute_agent_with_retry(
    agent_name: str,
    exec_order: int,
    client: Any,
    prompt: str,
    system_prompt: str,
    schema_cls: Any,
    policy: Optional[RetryPolicy] = None,
) -> Tuple[Dict[str, Any], AgentNodeTrace]:
    """Execute a single agent's inference with bounded retry, state isolation, and attempt telemetry."""
    policy = policy or RetryPolicy()
    max_attempts = policy.max_total_attempts
    attempt_traces: List[AgentAttemptTrace] = []

    final_output: Dict[str, Any] = {}
    final_status = "FAILED"
    final_failure_category: Optional[str] = None
    final_error: Optional[str] = None

    for attempt_num in range(1, max_attempts + 1):
        t0 = time.perf_counter()
        t0_iso = datetime.now(timezone.utc).isoformat()
        try:
            res = client.generate(prompt=prompt, system_prompt=system_prompt)
            latency = res.get("inference_latency_ms", int((time.perf_counter() - t0) * 1000))
            t1_iso = datetime.now(timezone.utc).isoformat()
            p_tok = res.get("prompt_tokens")
            c_tok = res.get("completion_tokens")

            parsed_data, parse_err = safe_json_parse(res.get("response_text", ""), schema_cls)
            is_valid = parsed_data.get("is_valid", False) and not parse_err

            p_stat, c_stat, att_stat = _evaluate_attempt_token_status(p_tok, c_tok)

            if not is_valid:
                cat = classify_failure(exc=None, is_malformed=True, parse_error=parse_err)
                trace = AgentAttemptTrace(
                    attempt_number=attempt_num,
                    started_at=t0_iso,
                    completed_at=t1_iso,
                    latency_ms=latency,
                    prompt_tokens=p_tok,
                    completion_tokens=c_tok,
                    prompt_tokens_status=p_stat,
                    completion_tokens_status=c_stat,
                    token_measurement_status=att_stat,
                    status="MALFORMED_OUTPUT",
                    failure_category=cat.value,
                    error_message=parse_err,
                )
                attempt_traces.append(trace)
                final_output = parsed_data
                final_status = "MALFORMED_OUTPUT"
                final_failure_category = cat.value
                final_error = parse_err
                # Malformed output / schema violations are strictly non-retryable
                break
            else:
                trace = AgentAttemptTrace(
                    attempt_number=attempt_num,
                    started_at=t0_iso,
                    completed_at=t1_iso,
                    latency_ms=latency,
                    prompt_tokens=p_tok,
                    completion_tokens=c_tok,
                    prompt_tokens_status=p_stat,
                    completion_tokens_status=c_stat,
                    token_measurement_status=att_stat,
                    status="COMPLETED",
                    failure_category=None,
                    error_message=None,
                )
                attempt_traces.append(trace)
                final_output = parsed_data
                final_status = "COMPLETED"
                final_failure_category = None
                final_error = None
                break

        except Exception as exc:
            latency = int((time.perf_counter() - t0) * 1000)
            t1_iso = datetime.now(timezone.utc).isoformat()
            cat = classify_failure(exc=exc)
            trace = AgentAttemptTrace(
                attempt_number=attempt_num,
                started_at=t0_iso,
                completed_at=t1_iso,
                latency_ms=latency,
                prompt_tokens=None,
                completion_tokens=None,
                prompt_tokens_status="UNMEASURED",
                completion_tokens_status="UNMEASURED",
                token_measurement_status="UNMEASURED",
                status="FAILED",
                failure_category=cat.value,
                error_message=str(exc),
            )
            attempt_traces.append(trace)
            final_status = "FAILED"
            final_failure_category = cat.value
            final_error = str(exc)

            # Evaluate retry eligibility
            if is_retryable_failure(cat) and attempt_num < max_attempts:
                logger.warning(
                    "Agent %s attempt %d/%d failed with transient error (%s): %s. Retrying in 1.5s...",
                    agent_name, attempt_num, max_attempts, cat.value, exc,
                )
                time.sleep(1.5)
                continue
            else:
                break

    # Sum latency across all attempts
    total_latency = sum(t.latency_ms for t in attempt_traces)

    attempts_count = len(attempt_traces)

    # Per-field token aggregation and completeness classification
    p_measured = [t.prompt_tokens for t in attempt_traces if t.prompt_tokens is not None]
    c_measured = [t.completion_tokens for t in attempt_traces if t.completion_tokens is not None]

    p_measured_count = len(p_measured)
    c_measured_count = len(c_measured)

    # Prompt tokens status
    if p_measured_count == attempts_count and attempts_count > 0:
        p_status = "COMPLETE"
        total_p_tok = sum(p_measured)
    elif p_measured_count == 0:
        p_status = "UNMEASURED"
        total_p_tok = None
    else:
        p_status = "PARTIAL"
        total_p_tok = sum(p_measured)

    # Completion tokens status
    if c_measured_count == attempts_count and attempts_count > 0:
        c_status = "COMPLETE"
        total_c_tok = sum(c_measured)
    elif c_measured_count == 0:
        c_status = "UNMEASURED"
        total_c_tok = None
    else:
        c_status = "PARTIAL"
        total_c_tok = sum(c_measured)

    # Overall node token status: only COMPLETE when BOTH prompt and completion are COMPLETE
    if p_status == "COMPLETE" and c_status == "COMPLETE":
        token_measurement_status = "COMPLETE"
    elif p_status == "UNMEASURED" and c_status == "UNMEASURED":
        token_measurement_status = "UNMEASURED"
    else:
        token_measurement_status = "PARTIAL"

    known_subtotal = ((total_p_tok or 0) + (total_c_tok or 0)) if (total_p_tok is not None or total_c_tok is not None) else None

    fully_measured = [t for t in attempt_traces if t.prompt_tokens is not None and t.completion_tokens is not None]
    partially_measured = [t for t in attempt_traces if (t.prompt_tokens is not None) ^ (t.completion_tokens is not None)]
    unmeasured = [t for t in attempt_traces if t.prompt_tokens is None and t.completion_tokens is None]

    recovered = (final_status == "COMPLETED" and attempts_count > 1)

    node_trace = AgentNodeTrace(
        agent_name=agent_name,
        execution_order=exec_order,
        prompt_tokens=total_p_tok,
        completion_tokens=total_c_tok,
        latency_ms=total_latency,
        status=final_status,
        error_message=final_error,
        structured_output=final_output if final_status == "COMPLETED" else (final_output or None),
        attempts_count=attempts_count,
        max_attempts=max_attempts,
        recovered=recovered,
        failure_category=final_failure_category,
        attempt_traces=[t.model_dump() for t in attempt_traces],
        token_measurement_status=token_measurement_status,
        prompt_tokens_status=p_status,
        completion_tokens_status=c_status,
        known_tokens_subtotal=known_subtotal,
        measured_attempts_count=len(fully_measured) + len(partially_measured),
        fully_measured_attempts_count=len(fully_measured),
        unmeasured_attempts_count=len(unmeasured),
    )
    return final_output, node_trace

