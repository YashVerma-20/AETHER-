"""AETHER Execution Progress Registry (Phase 8.4).

Provides an in-memory, thread-safe registry that tracks per-run execution
progress during live pipeline execution.  The SSE events endpoint polls
this registry to stream agent-by-agent state changes to the frontend.

Design decisions:
- Dictionary keyed by run_id (UUID string).
- Append-only event list; clients use an after_index cursor for reconnect.
- TTL-based cleanup (30 minutes) prevents unbounded memory growth.
- RLock ensures thread-safe access from the pipeline background thread and
  the FastAPI async event loop simultaneously.
"""

import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


# ---------------------------------------------------------------------------
# Event data model
# ---------------------------------------------------------------------------

@dataclass
class ExecutionEvent:
    """A single progress event emitted by the pipeline."""

    # Required
    event_type: str         # execution_start | agent_start | agent_complete |
                            # agent_failure | handoff | execution_complete |
                            # execution_error
    run_id: str
    timestamp: str          # ISO-8601 UTC

    # Agent-level (optional)
    agent_name: Optional[str] = None
    execution_order: Optional[int] = None
    latency_ms: Optional[int] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    status: Optional[str] = None
    error_message: Optional[str] = None
    attempts: Optional[int] = None

    # Handoff-level (optional)
    handoff_from: Optional[str] = None
    handoff_to: Optional[str] = None
    handoff_status: Optional[str] = None

    # Topology (optional — included in execution_start)
    selected_topology: Optional[List[str]] = None

    # Deliverable / Final Answer (optional — included in execution_complete)
    final_output: Optional[str] = None
    final_answer: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Return a JSON-serialisable dict (None values excluded)."""
        d = {
            "event_type": self.event_type,
            "run_id": self.run_id,
            "timestamp": self.timestamp,
        }
        for attr in (
            "agent_name", "execution_order", "latency_ms",
            "prompt_tokens", "completion_tokens", "status",
            "error_message", "attempts",
            "handoff_from", "handoff_to", "handoff_status",
            "selected_topology", "final_output", "final_answer",
        ):
            v = getattr(self, attr)
            if v is not None:
                d[attr] = v
        return d


# ---------------------------------------------------------------------------
# Per-run progress snapshot
# ---------------------------------------------------------------------------

@dataclass
class ExecutionProgress:
    """Live snapshot of one in-progress (or recently finished) run."""

    run_id: str
    status: str = "PENDING"              # PENDING | RUNNING | COMPLETED | FAILED
    selected_topology: List[str] = field(default_factory=list)
    completed_agents: List[str] = field(default_factory=list)
    current_agent: Optional[str] = None
    error_message: Optional[str] = None
    events: List[ExecutionEvent] = field(default_factory=list)
    final_output: Optional[str] = None
    final_answer: Optional[str] = None
    created_at: float = field(default_factory=time.monotonic)
    finished_at: Optional[float] = None

    @property
    def is_terminal(self) -> bool:
        return self.status in ("COMPLETED", "FAILED")


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

# TTL in seconds before a finished run's events are purged from memory.
_TTL_SECONDS: int = 30 * 60   # 30 minutes


class ExecutionProgressRegistry:
    """Thread-safe in-memory store of per-run execution events.

    Lifecycle
    ---------
    1. ``register(run_id)`` — called before the pipeline starts.
    2. ``emit_event(run_id, event)`` — called from pipeline callbacks.
    3. ``get_events(run_id, after_index)`` — polled by the SSE endpoint.
    4. ``clear(run_id)`` — called manually or by TTL cleanup.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._runs: Dict[str, ExecutionProgress] = {}

    # ------------------------------------------------------------------
    # Write path (called from pipeline thread)
    # ------------------------------------------------------------------

    def register(self, run_id: str, selected_topology: Optional[List[str]] = None) -> None:
        """Create a progress entry for *run_id*.  Safe to call twice."""
        with self._lock:
            if run_id not in self._runs:
                self._runs[run_id] = ExecutionProgress(
                    run_id=run_id,
                    selected_topology=selected_topology or [],
                )

    def emit_event(self, run_id: str, event: ExecutionEvent) -> None:
        """Append *event* to *run_id*'s history and update the snapshot."""
        with self._lock:
            if run_id not in self._runs:
                self.register(run_id)
            progress = self._runs[run_id]
            progress.events.append(event)

            # Keep the live snapshot in sync with incoming events
            et = event.event_type
            if et == "execution_start":
                progress.status = "RUNNING"
                if event.selected_topology:
                    progress.selected_topology = event.selected_topology
            elif et == "agent_start":
                progress.current_agent = event.agent_name
                progress.status = "RUNNING"
            elif et in ("agent_complete", "agent_failure"):
                if event.agent_name and event.agent_name not in progress.completed_agents:
                    progress.completed_agents.append(event.agent_name)
                if progress.current_agent == event.agent_name:
                    progress.current_agent = None
            elif et == "execution_complete":
                progress.status = "COMPLETED"
                progress.current_agent = None
                progress.finished_at = time.monotonic()
                if event.final_output is not None:
                    progress.final_output = event.final_output
                if event.final_answer is not None:
                    progress.final_answer = event.final_answer
            elif et == "execution_error":
                progress.status = "FAILED"
                progress.error_message = event.error_message
                progress.current_agent = None
                progress.finished_at = time.monotonic()

    # ------------------------------------------------------------------
    # Read path (called from SSE endpoint in async loop)
    # ------------------------------------------------------------------

    def get_events(self, run_id: str, after_index: int = 0) -> List[ExecutionEvent]:
        """Return events for *run_id* starting at *after_index*."""
        with self._lock:
            progress = self._runs.get(run_id)
            if progress is None:
                return []
            return list(progress.events[after_index:])

    def get_progress(self, run_id: str) -> Optional[ExecutionProgress]:
        """Return the current snapshot for *run_id*, or None if not found."""
        with self._lock:
            return self._runs.get(run_id)

    def is_registered(self, run_id: str) -> bool:
        with self._lock:
            return run_id in self._runs

    def is_terminal(self, run_id: str) -> bool:
        with self._lock:
            p = self._runs.get(run_id)
            return p is not None and p.is_terminal

    # ------------------------------------------------------------------
    # Maintenance
    # ------------------------------------------------------------------

    def clear(self, run_id: str) -> None:
        with self._lock:
            self._runs.pop(run_id, None)

    def purge_expired(self) -> int:
        """Remove entries older than TTL.  Returns count of purged entries."""
        now = time.monotonic()
        expired = []
        with self._lock:
            for run_id, progress in self._runs.items():
                if progress.finished_at is not None:
                    age = now - progress.finished_at
                    if age > _TTL_SECONDS:
                        expired.append(run_id)
            for run_id in expired:
                del self._runs[run_id]
        return len(expired)

    def active_count(self) -> int:
        with self._lock:
            return sum(1 for p in self._runs.values() if not p.is_terminal)


# ---------------------------------------------------------------------------
# Module-level singleton (imported by routes and pipeline)
# ---------------------------------------------------------------------------

execution_registry = ExecutionProgressRegistry()


# ---------------------------------------------------------------------------
# Convenience callback factory
# ---------------------------------------------------------------------------

def make_progress_callback(run_id: str) -> Callable[[ExecutionEvent], None]:
    """Return a callable that emits events into the global registry."""
    def _cb(event: ExecutionEvent) -> None:
        execution_registry.emit_event(run_id, event)
    return _cb

