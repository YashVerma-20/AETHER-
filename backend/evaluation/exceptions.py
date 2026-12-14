"""AETHER Evaluation Service Exceptions.

Domain-specific exceptions for evaluation persistence, batch lifecycle,
and task-level aggregation.
"""


class EvaluationServiceError(Exception):
    """Base exception for all evaluation service errors."""


class ParentRunNotFoundError(EvaluationServiceError):
    """Raised when an experimental run referenced by ID does not exist."""


class InvalidEvaluatorTypeError(EvaluationServiceError):
    """Raised when an unsupported evaluator type is provided."""


class BatchClosedError(EvaluationServiceError):
    """Raised when attempting to add or modify records in a closed or finalizing batch."""


class BatchLifecycleError(EvaluationServiceError):
    """Raised on invalid batch lifecycle state transitions."""


class AccountingMismatchError(EvaluationServiceError):
    """Raised when 5-state execution accounting counts do not sum to scheduled count."""


class EvaluationSequenceCollisionError(EvaluationServiceError):
    """Raised when sequence allocation fails after retry exhaustion."""

