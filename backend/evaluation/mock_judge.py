"""Deterministic Mock LLM Judge for Evaluation Testing.

Simulates an LLM-as-judge evaluator returning deterministic structured responses
for unit testing without invoking Ollama or external models.
"""

import json
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class MockJudgeResponse(BaseModel):
    """Raw structured output emitted by MockLLMJudge."""

    raw_response: str = Field(..., description="Raw string content formatted as model output")
    parsed_scores: Dict[str, Optional[float]] = Field(
        default_factory=dict, description="Parsed dimension scores"
    )
    model_name: str = "qwen2.5:7b-instruct-q4_K_M"
    model_prompt_version: str = "v1.0"
    is_malformed: bool = False
    is_failure: bool = False
    error_message: Optional[str] = None


class MockLLMJudge:
    """Deterministic mock judge for unit testing evaluator pipelines."""

    def __init__(
        self,
        default_scores: Optional[Dict[str, Optional[float]]] = None,
        preset_responses: Optional[Dict[str, Dict[str, Any]]] = None,
        simulate_failure: bool = False,
        simulate_malformed: bool = False,
        missing_dimension: Optional[str] = None,
    ):
        """Initialize mock judge with controlled behavior.

        Args:
            default_scores: Fallback anchor ratings to emit.
            preset_responses: Mapping of task_key -> specific score dicts.
            simulate_failure: If True, simulates connection/runtime exception.
            simulate_malformed: If True, emits unparseable JSON string.
            missing_dimension: Name of single dimension to omit (e.g. 'relevance').
        """
        self.default_scores = default_scores or {
            "correctness": 0.75,
            "completeness": 0.75,
            "coherence": 0.75,
            "relevance": 0.75,
        }
        self.preset_responses = preset_responses or {}
        self.simulate_failure = simulate_failure
        self.simulate_malformed = simulate_malformed
        self.missing_dimension = missing_dimension
        self.call_history: List[Dict[str, Any]] = []

    def evaluate(
        self,
        target_output: str,
        task_prompt: str,
        task_key: Optional[str] = None,
        ground_truth: Optional[str] = None,
    ) -> MockJudgeResponse:
        """Produce a deterministic judge response.

        Args:
            target_output: The text being evaluated.
            task_prompt: Original task instruction.
            task_key: Optional task identifier for preset lookup.
            ground_truth: Optional reference solution.

        Returns:
            MockJudgeResponse.
        """
        self.call_history.append(
            {
                "target_output": target_output,
                "task_prompt": task_prompt,
                "task_key": task_key,
                "ground_truth": ground_truth,
            }
        )

        if self.simulate_failure:
            return MockJudgeResponse(
                raw_response="",
                parsed_scores={},
                is_failure=True,
                error_message="Simulated LLM Judge connection timeout / inference failure",
            )

        if self.simulate_malformed:
            return MockJudgeResponse(
                raw_response="Here is my evaluation: {invalid_json: true, missing_quotes}",
                parsed_scores={},
                is_malformed=True,
                error_message="Failed to parse valid JSON from judge response",
            )

        # Look up preset scores by task_key if available
        scores = self.preset_responses.get(task_key, dict(self.default_scores))

        # Apply missing dimension rule if requested
        if self.missing_dimension and self.missing_dimension in scores:
            scores = dict(scores)
            scores[self.missing_dimension] = None

        payload = {
            "justification": "Output evaluated according to frozen discrete anchors.",
            "scores": {k: v for k, v in scores.items() if v is not None},
        }
        raw_json = json.dumps(payload, indent=2)

        return MockJudgeResponse(
            raw_response=raw_json,
            parsed_scores=scores,
            is_malformed=False,
            is_failure=False,
        )

