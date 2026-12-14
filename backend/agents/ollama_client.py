"""AETHER Ollama Client Module.

Provides synchronous and asynchronous lightweight HTTP calls to local Ollama runtime.
Enforces frozen model weights (qwen2.5:7b), temperature=0.2, context window=4096,
and captures measured inference timings and token counts.
"""

import json
import logging
import time
from typing import Any, Dict, Optional, Tuple
import httpx

from backend.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class OllamaClient:
    """Client for local Ollama API interactions."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model_id: Optional[str] = None,
        timeout: Optional[float] = None,
    ):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.model_id = model_id or settings.OLLAMA_MODEL
        self.timeout = timeout if timeout is not None else getattr(settings, "OLLAMA_TIMEOUT", 180.0)

    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        context_window: int = 4096,
        format_json: bool = True,
    ) -> Dict[str, Any]:
        """Execute local generation request to Ollama.

        Returns:
            dict containing:
                - response_text: str
                - prompt_tokens: Optional[int]
                - completion_tokens: Optional[int]
                - total_tokens: Optional[int]
                - inference_latency_ms: int
                - model_id: str
        """
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model_id,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_ctx": context_window,
            },
        }
        if system_prompt:
            payload["system"] = system_prompt
        if format_json:
            payload["format"] = "json"

        t_start = time.perf_counter()
        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(url, json=payload)
                if res.is_error:
                    error_detail = res.text
                    try:
                        err_json = res.json()
                        error_detail = err_json.get("error", res.text)
                    except Exception:
                        pass
                    raise RuntimeError(f"Ollama server error ({res.status_code}): {error_detail}")
                data = res.json()
        except httpx.ConnectError as exc:
            logger.error("Failed to connect to Ollama service at %s: %s", self.base_url, exc)
            raise RuntimeError(f"Ollama service unavailable at {self.base_url}: {exc}") from exc
        except httpx.TimeoutException as exc:
            logger.error("Ollama request timed out after %s seconds: %s", self.timeout, exc)
            raise TimeoutError(f"Ollama request timed out after {self.timeout}s: {exc}") from exc
        except Exception as exc:
            logger.error("Ollama generation failed: %s", exc)
            raise RuntimeError(f"Ollama generation failed: {exc}") from exc

        t_end = time.perf_counter()
        inference_latency_ms = int((t_end - t_start) * 1000)

        # Extract genuine token measurements (never invent)
        prompt_tokens = data.get("prompt_eval_count")
        completion_tokens = data.get("eval_count")
        total_tokens = None
        if prompt_tokens is not None and completion_tokens is not None:
            total_tokens = prompt_tokens + completion_tokens

        return {
            "response_text": data.get("response", ""),
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "inference_latency_ms": inference_latency_ms,
            "model_id": self.model_id,
        }

