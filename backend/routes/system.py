"""AETHER System Diagnostics and Model Availability Routes.

Provides health inspection of local Ollama models, context availability,
and execution event logs for developer diagnostics.
"""

import urllib.request
import json
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import ExperimentalRun, AgentExecutionRecord
from backend.schemas import (
    SystemModelResponse,
    LogEntrySchema,
)

router = APIRouter(prefix="/api/system", tags=["System Diagnostics"])

OLLAMA_TAGS_URL = "http://127.0.0.1:11434/api/tags"


@router.get("/models", response_model=List[SystemModelResponse])
def get_system_models():
    """Check local Ollama inference service for installed and active models."""
    target_models = ["qwen2.5:7b"]
    available_tags = set()
    
    try:
        req = urllib.request.Request(OLLAMA_TAGS_URL, headers={"User-Agent": "AETHER-Diagnostics/1.0"})
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for m in data.get("models", []):
                name = m.get("name", "")
                available_tags.add(name)
                # Also add name without tag if it has :latest
                if ":" in name:
                    available_tags.add(name.split(":")[0])
    except Exception:
        # Ollama unavailable or network blocked
        pass

    results: List[SystemModelResponse] = []
    for model_name in target_models:
        is_avail = any(model_name in tag for tag in available_tags)
        results.append(SystemModelResponse(name=model_name, available=is_avail))

    # Also include any other models discovered in Ollama
    for tag in sorted(available_tags):
        if not any(tag == r.name for r in results):
            results.append(SystemModelResponse(name=tag, available=True))

    return results


@router.get("/logs", response_model=List[LogEntrySchema])
def get_system_logs(limit: int = 100, db: Session = Depends(get_db)):
    """Retrieve system diagnostics and execution event logs from recent database runs."""
    runs = (
        db.query(ExperimentalRun)
        .order_by(ExperimentalRun.created_at.desc())
        .limit(20)
        .all()
    )
    logs: List[LogEntrySchema] = []

    for r in reversed(runs):
        created_iso = r.created_at.isoformat() if r.created_at else ""
        completed_iso = r.completed_at.isoformat() if r.completed_at else created_iso

        logs.append(
            LogEntrySchema(
                at=created_iso,
                level="info",
                agent=None,
                message=f"Experimental run {str(r.id)[:8]} initiated under {r.condition_id}.",
            )
        )

        for a in sorted(r.agent_executions, key=lambda x: x.execution_order):
            a_iso = a.created_at.isoformat() if a.created_at else created_iso
            logs.append(
                LogEntrySchema(
                    at=a_iso,
                    level="info" if a.status and a.status.upper() in ("COMPLETED", "SUCCESS") else "error",
                    agent=a.agent_name.lower() if a.agent_name else None,
                    message=f"Agent node '{a.agent_name}' execution {a.status} (latency: {a.latency_ms or 0}ms).",
                )
            )

        if r.error_message:
            logs.append(
                LogEntrySchema(
                    at=completed_iso,
                    level="error",
                    agent=None,
                    message=f"Execution run {str(r.id)[:8]} failed: {r.error_message}",
                )
            )
        else:
            logs.append(
                LogEntrySchema(
                    at=completed_iso,
                    level="info",
                    agent=None,
                    message=f"Execution run {str(r.id)[:8]} finished with status {r.status}.",
                )
            )

    return logs[-limit:]

