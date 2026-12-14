"""AETHER Group C Historical Evidence Retrieval and Selector Foundation (Phase 6.3B.1).

Implements the evidence retrieval, admission-gate verification, calibration snapshot
isolation, hierarchical lookup, and fallback delegation foundation for Experimental
Condition C (AETHER: History-Informed Adaptive Selection).

Governing Specifications:
- docs/36_PHASE_6_GROUP_C_ADAPTIVE_SELECTOR_DESIGN.md
- docs/37_PHASE_6_BAYESIAN_METHODOLOGY_VALIDATION.md
- docs/38_PHASE_6_CALIBRATION_PROTOCOL_AND_BAYESIAN_CORRECTIONS.md
- docs/39_PHASE_6_STATISTICAL_PARAMETERIZATION_AND_FALLBACK_AUDIT.md
- docs/40_PHASE_6_POSTERIOR_UNCERTAINTY_AND_FALLBACK_SEMANTICS.md

Research Invariants & Safeguards:
1. Seven Mandatory Admission Gates strictly enforced; non-Group-C or held-out runs rejected.
2. Chronological prequential protocol for calibration (no intra-task replicate feedback; no future-task leakage).
3. Frozen S40 snapshot for held-out evaluation (zero held-out database mutation).
4. Cold-start rule: ColdStart = (N_tasks < 3) OR (N_runs < 5). Fallback strictly delegates to Group B.
5. Infeasible task handling: If Group B also fails, returns status="INFEASIBLE_TASK" with has_unresolved_gaps=True.
"""

import binascii
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import logging
import math
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Set, Tuple, Union
import uuid

import numpy as np

from sqlalchemy.orm import Session

from backend.evaluation.historical_worker import (
    TIMEOUT_CEILING_MS,
    extract_run_latency,
    extract_run_tokens,
    resolve_topology_signature,
)
from backend.evaluation.metrics import calculate_token_consumption

from backend.models import (
    DecisionExplanation,
    EvaluationResult,
    ExperimentalRun,
    HistoricalPerformanceRecord,
    Task,
    TeamSelectionDecision,
)
from backend.routing.heuristic_selector import (
    HeuristicTeamSelector,
)
from backend.routing.registry import (
    AGENT_ANALYST,
    AGENT_RESEARCHER,
    AGENT_REVIEWER,
    AGENT_WRITER,
    AgentCapabilityRegistry,
    default_registry,
)
from backend.routing.schemas import (
    AdaptiveSelectionResult,
    EvidenceSnapshotModel,
    HeuristicSelectionResult,
    HistoricalTopologyAggregate,
    TaskAnalysisResult,
    utcnow,
)

logger = logging.getLogger(__name__)

# Version & Architectural Metadata
SELECTOR_VERSION: str = "GroupC-PFCU-v1.0"
CONDITION_ID_GROUP_C: str = "GROUP_C"
CONDITION_ID_GROUP_B: str = "GROUP_B"
CONDITION_ID_GROUP_A: str = "GROUP_A"

# Provisional Operational Parameters (Documents 37–40)
PROVISIONAL_COLD_START_MIN_TASKS: int = 3
PROVISIONAL_COLD_START_MIN_RUNS: int = 5
PROVISIONAL_TOKEN_CV_PRIOR: float = 0.20
PROVISIONAL_VARIANCE_FLOOR: float = 0.10

# PFCU Utility Parameters (Documents 36 §4.2, 39 §6, 40 §1.1)
PROVISIONAL_WEIGHT_QUALITY: float = 0.40
PROVISIONAL_WEIGHT_SUCCESS: float = 0.30
PROVISIONAL_WEIGHT_LATENCY: float = 0.15
PROVISIONAL_WEIGHT_TOKENS: float = 0.15
PROVISIONAL_LATENCY_NORM_MS: float = 45000.0
PROVISIONAL_TOKEN_NORM: float = 2500.0
TIE_BREAK_EPSILON: float = 1e-6

# Prior Hyperparameters for Unobserved Arms (Documents 36 §4.2, 37 §4.1, 38 §4.1)
PRIOR_TASK_SUCCESS_ALPHA: float = 1.0
PRIOR_TASK_SUCCESS_BETA: float = 1.0
PRIOR_QUALITY_ALPHA: float = 2.0
PRIOR_QUALITY_BETA: float = 2.0
PRIOR_UNOBSERVED_LATENCY_MS: float = 30000.0
PRIOR_UNOBSERVED_TOKENS: float = 1500.0


def derive_selection_seed(
    task_id: Union[uuid.UUID, str, int],
    condition_id: str = CONDITION_ID_GROUP_C,
    run_number: int = 1,
) -> int:
    """Derive deterministic integer seed using CRC32 per Document 39 §7."""
    if isinstance(task_id, uuid.UUID):
        t_bytes = task_id.bytes
    elif isinstance(task_id, int):
        t_bytes = task_id.to_bytes(8, byteorder="big", signed=True)
    else:
        try:
            t_bytes = uuid.UUID(str(task_id)).bytes
        except (ValueError, TypeError):
            t_bytes = str(task_id).encode("utf-8")

    c_bytes = str(condition_id).encode("utf-8")
    r_bytes = int(run_number).to_bytes(4, byteorder="big", signed=True)

    data = t_bytes + c_bytes + r_bytes
    crc = binascii.crc32(data)
    return int(crc % (2**31 - 1))


def sample_task_success_posterior(
    success_rate: Optional[float],
    sample_count: int,
    rng: np.random.Generator,
    prior_alpha: float = PRIOR_TASK_SUCCESS_ALPHA,
    prior_beta: float = PRIOR_TASK_SUCCESS_BETA,
) -> float:
    """Sample task success probability from Beta-Binomial posterior per Document 36/38."""
    if success_rate is None or sample_count <= 0:
        return float(rng.beta(prior_alpha, prior_beta))

    successes = round((success_rate / 100.0) * sample_count)
    failures = max(0, sample_count - successes)
    alpha = prior_alpha + successes
    beta = prior_beta + failures
    return float(rng.beta(alpha, beta))


def sample_quality_posterior(
    mean_quality: Optional[float],
    sample_count: int,
    rng: np.random.Generator,
    prior_alpha: float = PRIOR_QUALITY_ALPHA,
    prior_beta: float = PRIOR_QUALITY_BETA,
) -> float:
    """Sample quality from quasi-Bayesian fractional pseudo-count Beta per Document 37/38."""
    if mean_quality is None or sample_count <= 0:
        return float(rng.beta(prior_alpha, prior_beta))

    alpha = prior_alpha + sample_count * mean_quality
    beta = prior_beta + sample_count * (1.0 - mean_quality)
    return float(rng.beta(alpha, beta))


def sample_cost_posterior_mean(
    mean: Optional[float],
    std: Optional[float],
    sample_count: int,
    rng: np.random.Generator,
    default_mean: float,
    cv_prior: float = PROVISIONAL_TOKEN_CV_PRIOR,
    variance_floor: float = PROVISIONAL_VARIANCE_FLOOR,
) -> float:
    """Sample population mean cost parameter under plug-in Normal approximation per Document 39/40.

    Governing Specifications:
      - Document 39 §2.1–§2.3 (Exact Log-Normal moment matching).
      - Document 40 §2.1–§2.3 (Approach A: Plug-in Normal mean sampling without variance uncertainty).

    Mathematical Formulation:
      Given empirical or default arithmetic aggregates (mean, std, n):
      1. Calculate exact (mu_ln, sigma_ln) via calculate_lognormal_moments.
      2. Draw population mean: mu_tilde ~ Normal(mu_ln, sigma_ln / sqrt(n)).
      3. Draw arithmetic expected cost: sample_val = exp(mu_tilde + sigma_ln^2 / 2).
      Note: No artificial upper truncation ceiling is applied per Document 40 §2.3.
    """
    if mean is None or mean <= 0.0 or sample_count <= 0:
        effective_mean = default_mean
        effective_count = 1
        effective_std = None
    else:
        effective_mean = mean
        effective_count = sample_count
        effective_std = std

    mu_ln, sigma_ln = calculate_lognormal_moments(
        mean=effective_mean,
        std=effective_std,
        sample_count=effective_count,
        cv_prior=cv_prior,
        variance_floor=variance_floor,
    )

    se_mu = sigma_ln / math.sqrt(effective_count)
    mu_tilde = float(rng.normal(loc=mu_ln, scale=se_mu))

    sample_val = math.exp(mu_tilde + (sigma_ln * sigma_ln) / 2.0)
    return max(0.0, sample_val)


def dominates(
    v_a: Tuple[float, float, float, float],
    v_b: Tuple[float, float, float, float],
) -> bool:
    """Check if candidate vector A strictly Pareto dominates candidate vector B.

    Objective directions:
      - Maximize Quality Q (index 0)
      - Maximize Success S (index 1)
      - Minimize Latency T (index 2)
      - Minimize Tokens C (index 3)

    Strict Pareto dominance requires:
      Q_a >= Q_b, S_a >= S_b, T_a <= T_b, C_a <= C_b
      AND (Q_a > Q_b or S_a > S_b or T_a < T_b or C_a < C_b).
    """
    q_a, s_a, t_a, c_a = v_a
    q_b, s_b, t_b, c_b = v_b

    weak = (q_a >= q_b) and (s_a >= s_b) and (t_a <= t_b) and (c_a <= c_b)
    strict = (q_a > q_b) or (s_a > s_b) or (t_a < t_b) or (c_a < c_b)
    return weak and strict


def filter_pareto_non_dominated(
    samples_by_signature: Dict[str, Tuple[float, float, float, float]],
) -> List[str]:
    """Filter candidate topologies to the non-dominated Pareto frontier per Document 36/39."""
    signatures = list(samples_by_signature.keys())
    non_dominated: List[str] = []

    for sig_a in signatures:
        v_a = samples_by_signature[sig_a]
        is_dominated = False
        for sig_b in signatures:
            if sig_a == sig_b:
                continue
            v_b = samples_by_signature[sig_b]
            if dominates(v_b, v_a):
                is_dominated = True
                break
        if not is_dominated:
            non_dominated.append(sig_a)

    return non_dominated


def calculate_constrained_utility(
    q: float,
    s: float,
    t: float,
    c: float,
    w_q: float = PROVISIONAL_WEIGHT_QUALITY,
    w_s: float = PROVISIONAL_WEIGHT_SUCCESS,
    w_t: float = PROVISIONAL_WEIGHT_LATENCY,
    w_c: float = PROVISIONAL_WEIGHT_TOKENS,
    t_norm: float = PROVISIONAL_LATENCY_NORM_MS,
    c_norm: float = PROVISIONAL_TOKEN_NORM,
) -> float:
    """Compute penalized scalar utility per Document 36 §4.2, Document 39 §6, Document 40 §1.1.

    Formula:
      U = w_q * Q + w_s * S - w_t * (T / T_norm) - w_c * (C / C_norm)
    """
    return (w_q * q) + (w_s * s) - (w_t * (t / t_norm)) - (w_c * (c / c_norm))


def select_best_with_tie_break(
    candidate_signatures: List[str],
    utilities: Dict[str, float],
    samples: Dict[str, Tuple[float, float, float, float]],
    epsilon: float = TIE_BREAK_EPSILON,
) -> str:
    """Stage 5: Select the candidate with highest utility, breaking ties deterministically per Document 39 §6.

    Order of evaluation:
      1. Maximum Utility U (within epsilon tolerance 1e-6)
      2. Higher Quality Q
      3. Lower Latency T
      4. Lower Tokens C
      5. Lexicographical ordering of signature string
    """
    if not candidate_signatures:
        raise ValueError("Cannot break ties on empty candidate set.")

    best_sig = candidate_signatures[0]
    best_u = utilities[best_sig]

    for sig in candidate_signatures[1:]:
        u = utilities[sig]
        if u > best_u + epsilon:
            best_sig = sig
            best_u = u
        elif abs(u - best_u) <= epsilon:
            q_curr, s_curr, t_curr, c_curr = samples[sig]
            q_best, s_best, t_best, c_best = samples[best_sig]

            if q_curr > q_best + epsilon:
                best_sig = sig
                best_u = u
            elif abs(q_curr - q_best) <= epsilon:
                if t_curr < t_best - epsilon:
                    best_sig = sig
                    best_u = u
                elif abs(t_curr - t_best) <= epsilon:
                    if c_curr < c_best - epsilon:
                        best_sig = sig
                        best_u = u
                    elif abs(c_curr - c_best) <= epsilon:
                        if sig < best_sig:
                            best_sig = sig
                            best_u = u

    return best_sig


def calculate_lognormal_moments(
    mean: float,
    std: Optional[float] = None,
    sample_count: int = 1,
    cv_prior: float = PROVISIONAL_TOKEN_CV_PRIOR,
    variance_floor: float = PROVISIONAL_VARIANCE_FLOOR,
) -> Tuple[float, float]:
    """Calculate mathematically exact Log-Normal parameters (mu_ln, sigma_ln) from arithmetic aggregates.

    Governing Specifications:
      - Document 39 §2.1–§2.3 (Log-Normal Parameterization and Operational Edge Cases)
      - Document 40 §2.1 (Posterior Sampling of Population Mean)

    Mathematical Transformation (Moment Matching):
      Given arithmetic mean E[X] = x_bar > 0 and arithmetic standard deviation s >= 0:
      1. If s is None (e.g. token cost where std_tokens is absent from schema) or sample_count <= 1:
         cv = cv_prior (Provisional operational prior CV_tokens = 0.20).
         sigma_ln = sqrt(ln(1 + cv^2)).
      2. If s is provided and sample_count > 1:
         cv = s / x_bar
         sigma_ln = sqrt(ln(1 + cv^2)).
      3. Enforce the provisional variance floor on the log-space scale parameter:
         sigma_ln_eff = max(sigma_ln, variance_floor)  (where sigma_floor = 0.10).
      4. Solve for the log-space location parameter:
         mu_ln = ln(x_bar) - (sigma_ln_eff^2) / 2.

    Invariants:
      - Preserves population arithmetic mean: E[X] = exp(mu_ln + sigma_ln_eff^2 / 2) == x_bar.
      - Population median (geometric mean): GM[X] = exp(mu_ln) < x_bar.
      - Variance floor is applied strictly to log-space scale parameter sigma_ln,
        never confused with arithmetic standard deviation s or coefficient of variation CV.
      - cv_prior = 0.20 and variance_floor = 0.10 are provisional operational parameters,
        never presented as empirically calibrated.
    """
    if mean <= 0.0 or math.isnan(mean) or math.isinf(mean):
        raise ValueError(f"Arithmetic mean must be finite and strictly positive, got {mean}.")

    # Resolve coefficient of variation and log-space standard deviation
    if std is None or sample_count <= 1 or std < 0.0:
        cv = cv_prior
        sigma_ln = math.sqrt(math.log(1.0 + cv * cv))
    else:
        cv = std / mean
        sigma_ln = math.sqrt(math.log(1.0 + cv * cv))

    # Apply provisional variance floor to log-space standard deviation sigma_ln
    sigma_ln_eff = max(sigma_ln, variance_floor)

    # Solve for mu_ln preserving the arithmetic mean
    mu_ln = math.log(mean) - (sigma_ln_eff * sigma_ln_eff) / 2.0

    return mu_ln, sigma_ln_eff

# Hierarchical Shrinkage Weights
SHRINKAGE_EXACT_CELL: float = 1.00
SHRINKAGE_DOMAIN_TOPOLOGY: float = 0.50
SHRINKAGE_GLOBAL_TOPOLOGY: float = 0.20

# Lookup Hierarchy Level Identifiers
LOOKUP_EXACT_CELL: str = "EXACT_CELL"
LOOKUP_DOMAIN_TOPOLOGY: str = "DOMAIN_TOPOLOGY"
LOOKUP_GLOBAL_TOPOLOGY: str = "GLOBAL_TOPOLOGY"
LOOKUP_GROUP_B_FALLBACK: str = "GROUP_B_FALLBACK"

# Fallback Classification
FALLBACK_TYPE_COLD_START: str = "COLD_START_DELEGATION"
FALLBACK_TYPE_CAPABILITY_EXHAUSTION: str = "CAPABILITY_EXHAUSTION_DELEGATION"

# Status Classifications
STATUS_SUCCESS: str = "SUCCESS"
STATUS_FALLBACK_APPLIED: str = "FALLBACK_APPLIED"
STATUS_INFEASIBLE_TASK: str = "INFEASIBLE_TASK"


# ==============================================================================
# 0. Benchmark Catalog Chronology & Contamination Safeguards
# ==============================================================================

class ContaminatedSnapshotError(ValueError):
    """Raised when an EvidenceSnapshot violates prequential chronology or contains contaminated data."""
    pass


_CATALOG_INDEX_CACHE: Optional[Dict[str, Dict[str, Any]]] = None


def get_benchmark_catalog_mapping() -> Dict[str, Dict[str, Any]]:
    """Load and cache canonical task index and protocol split mapping from benchmark catalog.

    Returns mapping keyed by:
      - task_id (UUID string)
      - task_key (e.g., 'AETHER-TASK-001')
      - task_index (stringified int, e.g., '1')
    """
    global _CATALOG_INDEX_CACHE
    if _CATALOG_INDEX_CACHE is not None:
        return _CATALOG_INDEX_CACHE

    mapping: Dict[str, Dict[str, Any]] = {}
    catalog_path = (
        Path(__file__).resolve().parent.parent.parent
        / "metadata"
        / "benchmark_catalog_v1.0.json"
    )
    if catalog_path.exists():
        try:
            with open(catalog_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                tasks = data.get("tasks", [])
                for t in tasks:
                    entry = {
                        "task_index": int(t["task_index"]),
                        "protocol_split": str(t["protocol_split"]).strip().upper(),
                        "task_key": str(t["task_key"]),
                        "task_id": str(t["task_id"]),
                    }
                    mapping[str(t["task_id"])] = entry
                    mapping[str(t["task_key"])] = entry
                    mapping[str(t["task_index"])] = entry
        except Exception as e:
            logger.warning("Failed to load benchmark catalog from %s: %s", catalog_path, e)

    _CATALOG_INDEX_CACHE = mapping
    return mapping


def resolve_task_chronology_index(
    task: Union[Task, str, uuid.UUID, int],
    db: Optional[Session] = None,
) -> Tuple[int, str]:
    """Resolve a task identifier to its canonical (task_index, protocol_split).

    Chronological Invariants:
      - task_index 1..40: protocol_split == 'CALIBRATION'
      - task_index 41..60: protocol_split == 'HELD_OUT'

    Resolution precedence:
      1. Integer index directly (1..40 -> CALIBRATION, 41..60 -> HELD_OUT).
      2. Benchmark catalog lookup (by task_id UUID string or task_key).
      3. Task instance attributes (task.task_key or task.protocol_split).
      4. Database lookup if db session is provided.
      5. Regex extraction from task_key: r"AETHER-TASK-(\\d+)".

    Returns:
      Tuple[int, str]: (task_index, protocol_split)
    """
    # 1. Integer index directly
    if isinstance(task, int):
        split = "CALIBRATION" if 1 <= task <= 40 else "HELD_OUT"
        return task, split

    mapping = get_benchmark_catalog_mapping()

    # 2. Task instance
    if isinstance(task, Task):
        tid_str = str(task.id)
        if tid_str in mapping:
            return mapping[tid_str]["task_index"], mapping[tid_str]["protocol_split"]
        if task.task_key and task.task_key in mapping:
            return mapping[task.task_key]["task_index"], mapping[task.task_key]["protocol_split"]
        if task.task_key:
            m = re.search(r"AETHER-TASK-(\d+)", task.task_key, re.IGNORECASE)
            if m:
                idx = int(m.group(1))
                split = task.protocol_split or ("CALIBRATION" if idx <= 40 else "HELD_OUT")
                return idx, split
        if task.protocol_split:
            # Fallback heuristic if key has no digits
            idx = 1 if task.protocol_split == "CALIBRATION" else 41
            return idx, task.protocol_split
        raise ValueError(f"Unable to resolve chronological task index for Task: {task.task_key or task.id}")

    # 3. String or UUID identifier
    task_str = str(task).strip()
    if task_str in mapping:
        return mapping[task_str]["task_index"], mapping[task_str]["protocol_split"]

    # Try numeric conversion (e.g., '1' or '45')
    if task_str.isdigit():
        idx = int(task_str)
        return idx, ("CALIBRATION" if 1 <= idx <= 40 else "HELD_OUT")

    # Regex on task_key format
    m = re.search(r"AETHER-TASK-(\d+)", task_str, re.IGNORECASE)
    if m:
        idx = int(m.group(1))
        return idx, ("CALIBRATION" if idx <= 40 else "HELD_OUT")

    # DB lookup if session provided
    if db is not None:
        try:
            task_uuid = None
            try:
                task_uuid = uuid.UUID(task_str)
            except (ValueError, AttributeError):
                task_uuid = None

            if task_uuid is not None:
                db_task = (
                    db.query(Task)
                    .filter((Task.task_key == task_str) | (Task.id == task_uuid))
                    .first()
                )
            else:
                db_task = db.query(Task).filter(Task.task_key == task_str).first()

            if db_task:
                return resolve_task_chronology_index(db_task, db=db)
        except Exception:
            pass

    raise ValueError(f"Unrecognized task identifier '{task_str}'; cannot establish benchmark chronology.")


def validate_snapshot_chronology(
    snapshot: "EvidenceSnapshot",
    target_task: Union[Task, str, uuid.UUID, int],
    db: Optional[Session] = None,
) -> bool:
    """Validate that snapshot complies strictly with chronological prequential isolation for target_task.

    Rules:
      1. Immutability verification:
         - Snapshot's content fingerprint must match its stored digest. Any post-creation mutation is rejected.
      2. Content Contamination Checks:
         - Held-out contamination: Outcomes from any held-out task (index 41..60) must NOT be present.
         - Current task outcomes: Outcomes from task k must NOT be present in snapshot.
         - Future calibration tasks: Outcomes from tasks > k must NOT be present.
         - Declared watermark ceiling: Contributing tasks must not exceed declared watermark.
      3. Calibration Task k (k in 1..40):
         - Required watermark: Exactly k - 1 (S(k-1)).
         - A watermark > k - 1 is rejected (future leakage).
         - A watermark < k - 1 is rejected (stale/incomplete watermark).
         - If k == 1: Must receive an empty snapshot S0 with watermark 0 (0 distinct contributing tasks).
      4. Held-Out Task k (k in 41..60):
         - Required watermark: Exactly 40 (frozen S40 snapshot).
         - A watermark < 40 is rejected (incomplete evidence).
         - A watermark > 40 is rejected (held-out contamination).
         - Snapshot must have is_frozen=True.
         - All contributing tasks must be calibration tasks (1 <= task_index <= 40).

    Raises:
      ContaminatedSnapshotError: If any condition is violated.
    """
    # Step 1: Verify Immutability
    snapshot.verify_immutability()

    target_index, target_split = resolve_task_chronology_index(target_task, db=db)

    # Step 2: Calibration Task 1 empty snapshot invariant
    if target_split == "CALIBRATION" and target_index == 1:
        if snapshot.watermark != 0:
            raise ContaminatedSnapshotError(
                f"Calibration Task 1 (index {target_index}) must receive an empty snapshot S0 with watermark 0, "
                f"but received watermark {snapshot.watermark}."
            )
        for rec in snapshot.records:
            if rec.distinct_task_ids or rec.sample_count > 0:
                raise ContaminatedSnapshotError(
                    f"Calibration Task 1 (index {target_index}) must receive an empty snapshot S0, "
                    f"but received snapshot '{snapshot.snapshot_id}' with {len(snapshot.records)} record(s)."
                )
        return True

    # Step 3: Inspect Content Elements (Immediate Contamination Detection)
    for rec in snapshot.records:
        for contributor_id in rec.distinct_task_ids:
            try:
                c_index, c_split = resolve_task_chronology_index(contributor_id, db=db)
            except ValueError:
                raise ContaminatedSnapshotError(
                    f"Snapshot '{snapshot.snapshot_id}' contains unresolvable task contributor '{contributor_id}'."
                )

            # Check: Held-out contamination
            if c_split == "HELD_OUT" or c_index > 40:
                raise ContaminatedSnapshotError(
                    f"Snapshot '{snapshot.snapshot_id}' is contaminated with held-out task outcome "
                    f"'{contributor_id}' (index {c_index}). Held-out outcomes must never update historical evidence."
                )

            if target_split == "CALIBRATION":
                # Check: Current task outcome
                if c_index == target_index:
                    raise ContaminatedSnapshotError(
                        f"Prequential isolation violation in snapshot '{snapshot.snapshot_id}': "
                        f"contains outcomes from current task '{contributor_id}' (index {target_index}). "
                        f"Replicates must use pre-task snapshot S({target_index-1}) excluding current task."
                    )
                # Check: Future calibration task outcome
                if c_index > target_index:
                    raise ContaminatedSnapshotError(
                        f"Chronological prequential violation in snapshot '{snapshot.snapshot_id}': "
                        f"contains outcomes from future calibration task '{contributor_id}' (index {c_index} > current {target_index})."
                    )
                # Check: Consistency with declared watermark
                if c_index > snapshot.watermark:
                    raise ContaminatedSnapshotError(
                        f"Snapshot '{snapshot.snapshot_id}' contains task '{contributor_id}' (index {c_index}) "
                        f"exceeding declared snapshot watermark {snapshot.watermark}."
                    )

    # Step 3: Watermark Verification
    if target_split == "CALIBRATION":
        required_watermark = target_index - 1
        if snapshot.watermark > required_watermark:
            raise ContaminatedSnapshotError(
                f"Snapshot watermark {snapshot.watermark} exceeds maximum permitted watermark {required_watermark} "
                f"for calibration task '{target_task}' (index {target_index}). Future leakage detected."
            )
        if snapshot.watermark < required_watermark:
            raise ContaminatedSnapshotError(
                f"Snapshot watermark {snapshot.watermark} is stale or incomplete for calibration task "
                f"'{target_task}' (index {target_index}). Required watermark is exactly {required_watermark} (S{required_watermark})."
            )

    elif target_split == "HELD_OUT":
        if snapshot.watermark < 40:
            raise ContaminatedSnapshotError(
                f"Held-out task '{target_task}' (index {target_index}) requires frozen S40 snapshot with "
                f"watermark 40, but received watermark {snapshot.watermark} (incomplete evidence)."
            )
        if snapshot.watermark > 40:
            raise ContaminatedSnapshotError(
                f"Held-out task '{target_task}' (index {target_index}) received snapshot with "
                f"watermark {snapshot.watermark} > 40 (held-out contamination)."
            )
        if not snapshot.is_frozen:
            raise ContaminatedSnapshotError(
                f"Held-out task '{target_task}' (index {target_index}) requires a frozen S40 snapshot, "
                f"but received is_frozen=False."
            )

    return True


# ==============================================================================
# 1. Cold-Start Logic & Threshold Checks
# ==============================================================================

def is_cold_start(distinct_tasks: int, run_count: int) -> bool:
    """Evaluate the compound cold-start condition.

    Rule: ColdStart = (N_tasks < 3) OR (N_runs < 5).
    Whenever ColdStart is True, Group B heuristic fallback must be triggered.
    """
    return (distinct_tasks < PROVISIONAL_COLD_START_MIN_TASKS) or (
        run_count < PROVISIONAL_COLD_START_MIN_RUNS
    )


def is_bayesian_active(distinct_tasks: int, run_count: int) -> bool:
    """Determine whether Bayesian selection is active for an evidence cell.

    Rule: BayesianActive = (N_tasks >= 3) AND (N_runs >= 5).
    """
    return (distinct_tasks >= PROVISIONAL_COLD_START_MIN_TASKS) and (
        run_count >= PROVISIONAL_COLD_START_MIN_RUNS
    )


# ==============================================================================
# 2. Admission Gate Verification (Seven Mandatory Gates)
# ==============================================================================

@dataclass
class AdmissionGateResult:
    """Result of evaluating an experimental run against the Seven Admission Gates."""

    is_admissible: bool
    failed_gate: Optional[str] = None
    reason: Optional[str] = None
    gate_details: Dict[str, Any] = field(default_factory=dict)


def validate_run_admission(
    run: ExperimentalRun,
    task: Optional[Task],
    eval_result: Optional[EvaluationResult],
    decision: Optional[TeamSelectionDecision],
    existing_source_ids: Optional[Set[str]] = None,
) -> AdmissionGateResult:
    """Validate a candidate experimental run against the Seven Mandatory Historical Admission Gates.

    Strict Invariants:
      Gate 1: Condition == 'GROUP_C' strictly (Group A, B, and CUSTOM rejected).
      Gate 2: Protocol Split == 'CALIBRATION' strictly (HELD_OUT permanently barred).
      Gate 3: Evaluator Type == 'AUTOMATED' strictly.
      Gate 4: Evaluator Completion Status (status == 'SUCCESS'; task_success in {True, False}).
      Gate 5: Valid Telemetry (wall_clock_ms > 0, total_tokens >= 0, 0.0 <= quality <= 1.0).
      Gate 6: Authoritative Source References (valid task and non-empty decision topology).
      Gate 7: Duplicate Prevention (run_id not previously incorporated).
    """
    details: Dict[str, Any] = {"run_id": str(run.id) if run else None}

    # Gate 1: Experimental Condition
    details["condition_id"] = run.condition_id if run else None
    if not run or run.condition_id != CONDITION_ID_GROUP_C:
        return AdmissionGateResult(
            is_admissible=False,
            failed_gate="GATE_1_CONDITION",
            reason=f"Condition '{run.condition_id if run else None}' is ineligible; only 'GROUP_C' runs may update or provide historical memory.",
            gate_details=details,
        )

    # Gate 6 (Part A): Valid Task Reference
    if task is None:
        return AdmissionGateResult(
            is_admissible=False,
            failed_gate="GATE_6_SOURCE_REFERENCES",
            reason="Referenced task record does not exist or was not supplied.",
            gate_details=details,
        )

    # Gate 2: Dataset Split
    details["protocol_split"] = task.protocol_split
    if task.protocol_split != "CALIBRATION":
        return AdmissionGateResult(
            is_admissible=False,
            failed_gate="GATE_2_SPLIT",
            reason=f"Dataset split '{task.protocol_split}' is ineligible; only 'CALIBRATION' tasks may contribute historical evidence.",
            gate_details=details,
        )

    # Operational Run Completion Check
    details["run_status"] = run.status
    if run.status != "COMPLETED":
        return AdmissionGateResult(
            is_admissible=False,
            failed_gate="GATE_4_EXECUTION_SUCCESS",
            reason=f"Run status '{run.status}' is not 'COMPLETED'. Only completed runs are admissible.",
            gate_details=details,
        )

    # Gate 3: Evaluator Provenance
    if eval_result is None or eval_result.evaluator_type != "AUTOMATED":
        ev_type = eval_result.evaluator_type if eval_result else None
        return AdmissionGateResult(
            is_admissible=False,
            failed_gate="GATE_3_EVALUATOR_TYPE",
            reason=f"Evaluator type '{ev_type}' is ineligible; only 'AUTOMATED' evaluation results are admissible.",
            gate_details=details,
        )

    # Gate 4: Evaluator Completion Status
    details["eval_status"] = eval_result.status
    details["task_success"] = eval_result.task_success
    if eval_result.status != "SUCCESS":
        return AdmissionGateResult(
            is_admissible=False,
            failed_gate="GATE_4_EXECUTION_SUCCESS",
            reason=f"Evaluator status '{eval_result.status}' is not 'SUCCESS'.",
            gate_details=details,
        )
    if eval_result.task_success is None:
        return AdmissionGateResult(
            is_admissible=False,
            failed_gate="GATE_4_EXECUTION_SUCCESS",
            reason="Evaluation outcome is indeterminate; task_success flag is null.",
            gate_details=details,
        )

    # Gate 5: Complete Telemetry (Harmonized with Historical Worker Gate 5)
    # Extracts wall-clock latency with strict 180,000 ms ceiling cap (TIMEOUT_CEILING_MS)
    wall_clock_ms = extract_run_latency(run) if run else None

    # Total tokens from AgentExecutionRecord or telemetry_snapshot; requires non-null, non-negative value
    total_tokens = None
    if run and hasattr(run, "agent_executions") and run.agent_executions:
        try:
            toks, _, _, incomplete = calculate_token_consumption(run.agent_executions)
            if not incomplete:
                total_tokens = int(toks)
        except ValueError:
            total_tokens = None
    if total_tokens is None and eval_result and eval_result.telemetry_snapshot:
        raw_toks = eval_result.telemetry_snapshot.get("total_tokens")
        if raw_toks is not None and not isinstance(raw_toks, bool):
            try:
                total_tokens = int(raw_toks)
            except (ValueError, TypeError):
                total_tokens = None
    if total_tokens is None and hasattr(eval_result, "total_tokens"):
        raw_toks = getattr(eval_result, "total_tokens", None)
        if raw_toks is not None and not isinstance(raw_toks, bool):
            try:
                total_tokens = int(raw_toks)
            except (ValueError, TypeError):
                total_tokens = None
    if total_tokens is None and hasattr(run, "total_tokens"):
        raw_toks = getattr(run, "total_tokens", None)
        if raw_toks is not None and not isinstance(raw_toks, bool):
            try:
                total_tokens = int(raw_toks)
            except (ValueError, TypeError):
                total_tokens = None

    quality = eval_result.rubric_quality_score if eval_result else None
    details["wall_clock_ms"] = wall_clock_ms
    details["total_tokens"] = total_tokens
    details["quality"] = quality

    if wall_clock_ms is None or wall_clock_ms <= 0:
        return AdmissionGateResult(
            is_admissible=False,
            failed_gate="GATE_5_COMPLETE_TELEMETRY",
            reason=f"Incomplete telemetry: wall_clock_ms ({wall_clock_ms}) is missing or non-positive.",
            gate_details=details,
        )

    if total_tokens is not None and total_tokens < 0:
        return AdmissionGateResult(
            is_admissible=False,
            failed_gate="GATE_5_COMPLETE_TELEMETRY",
            reason=f"Invalid telemetry: total_tokens ({total_tokens}) cannot be negative.",
            gate_details=details,
        )

    if (
        quality is None
        or not (0.0 <= quality <= 1.0)
        or math.isnan(quality)
        or math.isinf(quality)
    ):
        return AdmissionGateResult(
            is_admissible=False,
            failed_gate="GATE_5_COMPLETE_TELEMETRY",
            reason=f"Incomplete telemetry: quality score ({quality}) is missing, non-finite, or outside [0.0, 1.0].",
            gate_details=details,
        )

    # Gate 6 (Part B): Authoritative Team Selection Topology
    if decision is None or not decision.selected_topology:
        return AdmissionGateResult(
            is_admissible=False,
            failed_gate="GATE_6_SOURCE_REFERENCES",
            reason="Missing authoritative TeamSelectionDecision or selected_topology is empty.",
            gate_details=details,
        )

    # Gate 7: Duplicate Prevention
    run_id_str = str(run.id)
    if existing_source_ids and run_id_str in existing_source_ids:
        return AdmissionGateResult(
            is_admissible=False,
            failed_gate="GATE_7_DUPLICATE_PREVENTION",
            reason=f"Run '{run_id_str}' has already been incorporated into this partition.",
            gate_details=details,
        )

    return AdmissionGateResult(
        is_admissible=True,
        gate_details=details,
    )


# ==============================================================================
# 3. Evidence Snapshot Management & Prequential Isolation
# ==============================================================================

class EvidenceSnapshot:
    """In-memory representation of an empirical historical evidence snapshot.

    Enforces Protocol 1 calibration isolation and chronological prequential scoping.
    Guarantees that replicates of task k see only evidence consolidated prior to task k,
    preventing intra-task replicate feedback and future-task leakage.
    Provides cryptographic content fingerprinting, immutability verification,
    and completeness verification against an authoritative evidence pool.
    """

    def __init__(
        self,
        snapshot_id: str,
        records: Optional[List[HistoricalTopologyAggregate]] = None,
        protocol_split: str = "CALIBRATION",
        watermark: Optional[int] = None,
        is_frozen: bool = False,
        excluded_task_ids: Optional[Set[str]] = None,
        fingerprint: Optional[str] = None,
        max_admissible_task_index: Optional[int] = None,
    ):
        self.snapshot_id = snapshot_id
        self.protocol_split = protocol_split.upper() if protocol_split else "CALIBRATION"

        # Watermark resolution
        if watermark is not None:
            self.watermark = watermark
        elif max_admissible_task_index is not None:
            self.watermark = max_admissible_task_index
        else:
            inferred_max = 0
            for r in (records or []):
                for tid in r.distinct_task_ids:
                    try:
                        c_idx, c_split = resolve_task_chronology_index(tid)
                        if c_split == "CALIBRATION" and c_idx > inferred_max:
                            inferred_max = min(c_idx, 40)
                        elif c_split == "HELD_OUT":
                            inferred_max = max(inferred_max, c_idx)
                    except ValueError:
                        pass
            self.watermark = inferred_max

        self.max_admissible_task_index = self.watermark
        self.is_frozen = is_frozen
        self.excluded_task_ids: Set[str] = set(excluded_task_ids or [])
        self._records: List[HistoricalTopologyAggregate] = list(records or [])

        # Traceable list of contributing run IDs
        all_runs: Set[str] = set()
        for r in self._records:
            all_runs.update(r.source_run_ids)
        self.source_run_ids: List[str] = sorted(all_runs)

        # Deterministic SHA-256 fingerprint
        self.fingerprint: str = fingerprint or self._compute_content_fingerprint()

    @property
    def records(self) -> List[HistoricalTopologyAggregate]:
        """Return the admitted records in this snapshot."""
        return list(self._records)

    def _compute_content_fingerprint(self) -> str:
        """Compute a deterministic SHA-256 fingerprint over canonical snapshot metadata and records."""
        hasher = hashlib.sha256()
        # Canonical header
        header = f"{self.snapshot_id}:{self.protocol_split}:{self.watermark}:{self.is_frozen}"
        hasher.update(header.encode("utf-8"))

        # Sort records canonically by (task_category, complexity_level, topology_signature)
        canonical_records = sorted(
            self._records,
            key=lambda r: (
                r.task_category,
                -1 if r.complexity_level is None else r.complexity_level,
                r.topology_signature,
            ),
        )
        for r in canonical_records:
            rec_canonical = (
                f"|rec|{r.task_category}|{r.complexity_level}|{r.topology_signature}|"
                f"{r.sample_count}|{r.distinct_tasks}|"
                f"{round(r.mean_quality_score, 6) if r.mean_quality_score is not None else 'None'}|"
                f"{round(r.std_quality_score, 6) if r.std_quality_score is not None else 'None'}|"
                f"{round(r.mean_wall_clock_ms, 3) if r.mean_wall_clock_ms is not None else 'None'}|"
                f"{round(r.std_wall_clock_ms, 3) if r.std_wall_clock_ms is not None else 'None'}|"
                f"{round(r.mean_tokens, 2) if r.mean_tokens is not None else 'None'}|"
                f"{round(r.success_rate, 4) if r.success_rate is not None else 'None'}|"
                f"{','.join(sorted(r.distinct_task_ids))}|"
                f"{','.join(sorted(r.source_run_ids))}"
            )
            hasher.update(rec_canonical.encode("utf-8"))

        return hasher.hexdigest()

    def verify_immutability(self) -> bool:
        """Verify that current snapshot contents match the stored content fingerprint.

        Raises:
            ContaminatedSnapshotError: If any snapshot mutation is detected.
        """
        current_fp = self._compute_content_fingerprint()
        if current_fp != self.fingerprint:
            raise ContaminatedSnapshotError(
                f"Snapshot mutation detected for snapshot '{self.snapshot_id}'. "
                f"Stored fingerprint '{self.fingerprint}' does not match recomputed '{current_fp}'."
            )
        return True

    def verify_completeness_against_pool(
        self,
        available_pool: Optional[Union[
            List[HistoricalPerformanceRecord],
            List[HistoricalTopologyAggregate],
            List[Dict[str, Any]],
        ]] = None,
        db: Optional[Session] = None,
        require_authoritative: bool = False,
    ) -> bool:
        """Verify that snapshot includes all eligible, gate-admitted historical records available up to watermark.

        Invariants:
          - Does not require every benchmark task index to have runs.
          - If the available evidence pool contains admitted records from task t with t <= watermark (and t not in excluded_task_ids),
            all those records/runs must be present in this snapshot.
          - If any admitted evidence up to watermark from the pool is omitted, raises ContaminatedSnapshotError.
          - When db session is provided, queries the authoritative database pool and verifies caller pool completeness.
          - An incomplete caller-supplied pool cannot establish authoritative completeness.
        """
        self.verify_immutability()
        snapshot_runs = set(self.source_run_ids)
        snapshot_tasks = {tid for r in self._records for tid in r.distinct_task_ids}

        # Step A: Resolve the effective pool to check against
        pool_to_verify: List[Any] = []
        if db is not None:
            # Query authoritative pool from PostgreSQL
            auth_pool = retrieve_authoritative_evidence_pool(db=db, max_watermark=self.watermark)
            # If caller supplied an available_pool alongside DB, verify caller pool is complete relative to DB
            if available_pool is not None:
                caller_runs: Set[str] = set()
                caller_tasks: Set[str] = set()
                for cp_item in available_pool:
                    if isinstance(cp_item, HistoricalPerformanceRecord):
                        c_runs = list(cp_item.source_run_ids or [])
                        caller_runs.update(c_runs)
                        if c_runs:
                            source_uuids = [uuid.UUID(s) for s in c_runs if s]
                            runs = db.query(ExperimentalRun.task_id).filter(ExperimentalRun.id.in_(source_uuids)).all()
                            caller_tasks.update([str(row[0]) for row in runs if row[0]])
                    elif isinstance(cp_item, HistoricalTopologyAggregate):
                        caller_runs.update(cp_item.source_run_ids)
                        caller_tasks.update(cp_item.distinct_task_ids)
                    elif isinstance(cp_item, dict):
                        caller_runs.update(cp_item.get("source_run_ids", []))
                        caller_tasks.update(cp_item.get("distinct_task_ids", []))

                auth_runs = {r for agg in auth_pool for r in agg.source_run_ids}
                auth_tasks = {t for agg in auth_pool for t in agg.distinct_task_ids}
                missing_runs_from_caller = [r for r in auth_runs if r not in caller_runs]
                missing_tasks_from_caller = [t for t in auth_tasks if t not in caller_tasks]
                if missing_runs_from_caller or missing_tasks_from_caller:
                    raise ContaminatedSnapshotError(
                        f"Caller-supplied pool is incomplete relative to authoritative database records "
                        f"(missing runs: {missing_runs_from_caller}, missing tasks: {missing_tasks_from_caller}); "
                        f"cannot establish authoritative completeness."
                    )
            pool_to_verify = auth_pool
        elif available_pool is not None:
            if require_authoritative:
                raise ContaminatedSnapshotError(
                    "Cannot establish authoritative completeness: no authoritative database session provided."
                )
            pool_to_verify = list(available_pool)
        elif require_authoritative:
            raise ContaminatedSnapshotError(
                "Cannot establish authoritative completeness: no authoritative database session or pool provided."
            )
        else:
            return True

        # Step B: Verify that snapshot contains all records in pool_to_verify up to watermark
        for item in pool_to_verify:
            item_runs: List[str] = []
            item_tasks: List[str] = []
            if isinstance(item, HistoricalPerformanceRecord):
                item_runs = list(item.source_run_ids or [])
                if db and item_runs:
                    source_uuids = [uuid.UUID(s) for s in item_runs if s]
                    runs = (
                        db.query(ExperimentalRun.task_id)
                        .filter(ExperimentalRun.id.in_(source_uuids))
                        .all()
                    )
                    item_tasks = [str(r[0]) for r in runs if r[0]]
            elif isinstance(item, HistoricalTopologyAggregate):
                item_runs = list(item.source_run_ids)
                item_tasks = list(item.distinct_task_ids)
            elif isinstance(item, dict):
                item_runs = list(item.get("source_run_ids", []))
                item_tasks = list(item.get("distinct_task_ids", []))

            for tid in item_tasks:
                if tid in self.excluded_task_ids:
                    continue
                try:
                    c_idx, c_split = resolve_task_chronology_index(tid, db=db)
                except ValueError:
                    continue

                if c_split == "CALIBRATION" and c_idx <= self.watermark:
                    if tid not in snapshot_tasks:
                        raise ContaminatedSnapshotError(
                            f"Completeness violation for snapshot '{self.snapshot_id}': "
                            f"Pool contains admitted task '{tid}' (index {c_idx} <= watermark {self.watermark}) "
                            f"which is omitted from snapshot."
                        )
                    if item_runs:
                        missing_runs = [r for r in item_runs if r not in snapshot_runs]
                        if missing_runs:
                            raise ContaminatedSnapshotError(
                                f"Completeness violation for snapshot '{self.snapshot_id}': "
                                f"Pool contains admitted evidence for calibration task '{tid}' (index {c_idx} <= watermark {self.watermark}) "
                                f"with run IDs {missing_runs} that are omitted from snapshot."
                            )
        return True

    def validate_for_task(
        self,
        current_task: Union[Task, str, uuid.UUID, int],
        db: Optional[Session] = None,
    ) -> bool:
        """Validate this snapshot against the target task under chronological prequential rules.

        Raises ContaminatedSnapshotError if contaminated or violating chronology.
        """
        return validate_snapshot_chronology(self, current_task, db=db)

    def for_task_repetition(
        self,
        current_task: Union[uuid.UUID, str, int, Task],
        db: Optional[Session] = None,
    ) -> "EvidenceSnapshot":
        """Create a filtered prequential snapshot for executing repetitions of current_task.

        Strict Chronological Rules:
          - Calibration task k (1..40):
            * All three repetitions r1, r2, r3 receive identical snapshot S(k-1).
            * Task 1 receives empty snapshot S0 with watermark 0.
            * Tasks >= k and held-out tasks (41..60) are strictly excluded.
            * Watermark is set to exactly k - 1.
          - Held-out task k (41..60):
            * Receives frozen S40 snapshot (calibration tasks 1..40 only).
            * Watermark is set to exactly 40 and is_frozen is set to True.
            * Held-out outcomes are strictly excluded.
            * All held-out tasks 41..60 share the exact same snapshot identity and content fingerprint.
        """
        try:
            target_index, target_split = resolve_task_chronology_index(current_task, db=db)
        except ValueError:
            target_index, target_split = None, "CALIBRATION"

        # Calibration Task 1 receives empty snapshot S0
        if target_split == "CALIBRATION" and target_index == 1:
            return EvidenceSnapshot(
                snapshot_id="S0_task_001_empty",
                records=[],
                protocol_split="CALIBRATION",
                watermark=0,
                is_frozen=False,
                excluded_task_ids=self.excluded_task_ids | {str(current_task)},
            )

        if target_split == "CALIBRATION" and target_index is not None:
            watermark = target_index - 1
            snap_id = f"S{watermark}_preq_task_{target_index:03d}"
            is_frozen = False
            excluded = self.excluded_task_ids | {str(current_task)}
        elif target_split == "HELD_OUT":
            watermark = 40
            snap_id = "S40_FROZEN_HELD_OUT"
            is_frozen = True
            # For held-out tasks, all calibration tasks 1..40 are preserved; do not inject
            # target-specific task IDs into excluded_task_ids so fingerprint is identical across all held-out tasks
            excluded = set()
        else:
            watermark = self.watermark
            snap_id = f"{self.snapshot_id}_preq_excl_{str(current_task)[:8]}"
            is_frozen = self.is_frozen
            excluded = self.excluded_task_ids | {str(current_task)}

        task_id_str = str(current_task)
        filtered_records: List[HistoricalTopologyAggregate] = []

        for rec in self._records:
            admissible_tasks: List[str] = []
            for tid in rec.distinct_task_ids:
                if target_split == "CALIBRATION" and tid == task_id_str:
                    continue

                if target_index is not None:
                    try:
                        c_idx, c_split = resolve_task_chronology_index(tid, db=db)
                        if target_split == "CALIBRATION":
                            if c_split == "CALIBRATION" and c_idx < target_index:
                                admissible_tasks.append(tid)
                        else:  # HELD_OUT
                            if c_split == "CALIBRATION" and c_idx <= 40:
                                admissible_tasks.append(tid)
                    except ValueError:
                        continue
                else:
                    admissible_tasks.append(tid)

            if not admissible_tasks:
                continue

            if len(admissible_tasks) == len(rec.distinct_task_ids):
                filtered_records.append(rec)
            else:
                cloned = rec.model_copy(
                    update={
                        "distinct_task_ids": admissible_tasks,
                        "distinct_tasks": len(set(admissible_tasks)),
                    }
                )
                filtered_records.append(cloned)

        return EvidenceSnapshot(
            snapshot_id=snap_id,
            records=filtered_records,
            protocol_split=target_split,
            watermark=watermark,
            is_frozen=is_frozen,
            excluded_task_ids=excluded,
        )

    def to_model(self) -> EvidenceSnapshotModel:
        """Convert this snapshot to a validated Pydantic EvidenceSnapshotModel."""
        return EvidenceSnapshotModel(
            snapshot_id=self.snapshot_id,
            protocol_origin="CALIBRATION",
            protocol_split=self.protocol_split,
            watermark=self.watermark,
            is_frozen=self.is_frozen,
            as_of_task_id=f"TASK_INDEX_{self.watermark}" if self.watermark > 0 else "S0_EMPTY",
            excluded_task_ids=sorted(list(self.excluded_task_ids)),
            source_run_ids=list(self.source_run_ids),
            fingerprint=self.fingerprint,
            records=list(self._records),
        )

    def find_evidence_hierarchical(
        self,
        domain: str,
        complexity_level: int,
        topology_signature: str,
    ) -> Tuple[Optional[HistoricalTopologyAggregate], str, float]:
        """Execute the 4-tier hierarchical evidence lookup for a candidate topology.

        Order of evaluation:
          1. Exact Cell (Domain + Complexity) -> Weight gamma = 1.00
          2. Domain Topology (Domain across all tiers) -> Weight gamma = 0.50
          3. Global Topology (Signature across all domains) -> Weight gamma = 0.20
          4. Group B Fallback (ColdStart = True) -> Weight gamma = 0.00

        Returns:
          Tuple[aggregate_record, lookup_level, shrinkage_weight]
        """
        # Tier 1: Exact Domain + Complexity
        for rec in self._records:
            if (
                rec.task_category == domain
                and rec.complexity_level == complexity_level
                and rec.topology_signature == topology_signature
            ):
                if is_bayesian_active(rec.distinct_tasks, rec.sample_count):
                    return rec, LOOKUP_EXACT_CELL, SHRINKAGE_EXACT_CELL

        # Tier 2: Domain-Level Topology
        for rec in self._records:
            if (
                rec.task_category == domain
                and rec.complexity_level is None
                and rec.topology_signature == topology_signature
            ):
                if is_bayesian_active(rec.distinct_tasks, rec.sample_count):
                    return rec, LOOKUP_DOMAIN_TOPOLOGY, SHRINKAGE_DOMAIN_TOPOLOGY

        # Tier 3: Global Topology Baseline
        for rec in self._records:
            if (
                rec.task_category == "GLOBAL"
                and rec.topology_signature == topology_signature
            ):
                if is_bayesian_active(rec.distinct_tasks, rec.sample_count):
                    return rec, LOOKUP_GLOBAL_TOPOLOGY, SHRINKAGE_GLOBAL_TOPOLOGY

        # Tier 4: Fallback
        return None, LOOKUP_GROUP_B_FALLBACK, 0.0


# ==============================================================================
# 3.1 Authoritative Evidence Pool & Mandatory Snapshot Integrity
# ==============================================================================

def retrieve_authoritative_evidence_pool(
    db: Session,
    max_watermark: Optional[int] = None,
) -> List[HistoricalTopologyAggregate]:
    """Retrieve the authoritative historical evidence pool from PostgreSQL.

    Strict Invariants (Seven Mandatory Gates & Aggregate Consistency):
      1. Protocol Origin: strictly 'CALIBRATION'.
      2. Authoritative Source-Run Admission (Seven Mandatory Gates):
         - Gate 1: Condition == 'GROUP_C' strictly (Group A/B permanently barred).
         - Gate 2: Calibration split strictly; task index <= 40. Held-out tasks permanently barred.
         - Gate 3: Evaluator Type == 'AUTOMATED' strictly.
         - Gate 4: Execution status 'COMPLETED' and Evaluator status 'SUCCESS';
                   both task_success=True and task_success=False admitted (no survivorship bias).
         - Gate 5: Complete Telemetry (0 < latency <= 180,000 ms, non-negative tokens, quality in [0, 1]).
         - Gate 6: Authoritative Source References (valid Task and non-empty Decision topology).
                   Topology attribution must match aggregate signature.
                   Cell attribution (category and complexity) must match aggregate.
         - Gate 7: Duplicate Prevention (run IDs must be unique within and across aggregates).
      3. Aggregate / Source-Run Consistency Verification:
         - sample_count == len(source_run_ids)
         - success_rate matches admitted runs within numerical tolerance (1e-3)
         - mean_quality_score matches admitted runs within numerical tolerance (1e-3)
         - mean_wall_clock_ms matches admitted runs within numerical tolerance (1e-1)
         - mean_tokens matches admitted runs within numerical tolerance (1e-1)
         - std_quality_score and std_wall_clock_ms verified for N >= 2 (0.0 for N=1)
      4. Schema Limitations:
         - Token standard deviation is not stored in HistoricalPerformanceRecord (provisional CV assumption).
         - Dispersion with N=1 is mathematically undefined and stored as 0.0.
    """
    if db is None:
        raise ValueError("Database session is required to retrieve the authoritative evidence pool.")

    db_records = (
        db.query(HistoricalPerformanceRecord)
        .filter(HistoricalPerformanceRecord.protocol_origin == "CALIBRATION")
        .all()
    )

    aggregates: List[HistoricalTopologyAggregate] = []
    seen_run_ids: Set[str] = set()

    for r in db_records:
        source_ids = list(r.source_run_ids or [])

        # Gate 7 (Part A): Duplicate run IDs within the aggregate's own source_run_ids
        if len(source_ids) != len(set(source_ids)):
            raise ContaminatedSnapshotError(
                f"Authoritative pool record '{r.id}' contains duplicate source_run_ids within aggregate (Gate 7 violation)."
            )

        # Consistency Check 1: sample_count vs source_run_ids count
        if r.sample_count != len(source_ids):
            raise ContaminatedSnapshotError(
                f"Aggregate sample_count mismatch for record '{r.id}': stored sample_count {r.sample_count} != {len(source_ids)} source runs."
            )

        if not source_ids:
            if max_watermark is None or max_watermark >= 0:
                aggregates.append(
                    HistoricalTopologyAggregate(
                        task_category=r.task_category,
                        complexity_level=r.complexity_level,
                        topology_signature=r.topology_signature,
                        protocol_origin="CALIBRATION",
                        source_run_ids=[],
                        distinct_task_ids=[],
                        sample_count=0,
                        distinct_tasks=0,
                        mean_quality_score=r.mean_quality_score,
                        std_quality_score=r.std_quality_score,
                        mean_wall_clock_ms=r.mean_wall_clock_ms,
                        std_wall_clock_ms=r.std_wall_clock_ms,
                        mean_tokens=r.mean_tokens,
                        success_rate=r.success_rate,
                        shrinkage_weight=1.0,
                        lookup_level=LOOKUP_EXACT_CELL,
                    )
                )
            continue

        # Parse and validate UUID format
        source_uuids: List[uuid.UUID] = []
        for s in source_ids:
            try:
                source_uuids.append(uuid.UUID(str(s)))
            except (ValueError, TypeError):
                raise ContaminatedSnapshotError(
                    f"Authoritative pool contains unresolvable non-UUID source_run_id '{s}'."
                )

        # Retrieve ExperimentalRuns from database
        runs = (
            db.query(ExperimentalRun)
            .filter(ExperimentalRun.id.in_(source_uuids))
            .all()
        )
        found_map = {str(run.id): run for run in runs}
        missing_ids = [s for s in source_ids if s not in found_map]
        if missing_ids:
            raise ContaminatedSnapshotError(
                f"Authoritative pool contains dangling source_run_ids {missing_ids} missing from experimental_runs (Gate 6 violation)."
            )

        admitted_runs_in_record: List[ExperimentalRun] = []
        evals_in_record: List[EvaluationResult] = []
        latencies_in_record: List[int] = []
        tokens_in_record: List[int] = []
        task_indices_in_record: Dict[str, int] = {}
        task_ids_in_record: List[str] = []

        for s in source_ids:
            run = found_map[s]

            # Gate 7 (Part B): Duplicate run ID across different aggregates
            if s in seen_run_ids:
                raise ContaminatedSnapshotError(
                    f"Authoritative pool contains duplicate source run '{s}' attributed to multiple records (Gate 7 violation)."
                )
            seen_run_ids.add(s)

            # Gate 6 (Part A): Task foreign key resolution
            task = run.task
            if task is None:
                task = db.query(Task).filter(Task.id == run.task_id).one_or_none()
            if task is None:
                raise ContaminatedSnapshotError(
                    f"Authoritative pool contains run '{s}' with missing or null Task record (Gate 6 violation)."
                )

            # Gate 6 (Part B): TeamSelectionDecision resolution
            decision = run.decision
            if decision is None:
                decision = (
                    db.query(TeamSelectionDecision)
                    .filter(TeamSelectionDecision.run_id == run.id)
                    .one_or_none()
                )
            if decision is None or not decision.selected_topology:
                raise ContaminatedSnapshotError(
                    f"Authoritative pool contains run '{s}' with missing or empty TeamSelectionDecision (Gate 6 violation)."
                )

            # Gate 3: AUTOMATED EvaluationResult resolution
            eval_result = (
                db.query(EvaluationResult)
                .filter(
                    EvaluationResult.run_id == run.id,
                    EvaluationResult.evaluator_type == "AUTOMATED",
                )
                .order_by(EvaluationResult.evaluation_sequence.desc())
                .first()
            )
            if eval_result is None:
                non_auto_eval = db.query(EvaluationResult).filter(EvaluationResult.run_id == run.id).first()
                if non_auto_eval:
                    raise ContaminatedSnapshotError(
                        f"Authoritative pool contains run '{s}' evaluated by non-AUTOMATED evaluator '{non_auto_eval.evaluator_type}' (Gate 3 violation)."
                    )
                raise ContaminatedSnapshotError(
                    f"Authoritative pool contains run '{s}' with missing AUTOMATED evaluation result (Gate 3 violation)."
                )

            # Validate against Seven Mandatory Historical Admission Gates
            admission = validate_run_admission(
                run=run,
                task=task,
                eval_result=eval_result,
                decision=decision,
            )
            if not admission.is_admissible:
                raise ContaminatedSnapshotError(
                    f"Authoritative pool contains inadmissible run '{s}': failed {admission.failed_gate} - {admission.reason}"
                )

            # Gate 2: Task chronology & dataset split check
            c_idx, c_split = resolve_task_chronology_index(task.id, db=db)
            if c_split != "CALIBRATION" or c_idx > 40:
                raise ContaminatedSnapshotError(
                    f"Authoritative calibration pool contains run '{s}' from held-out task '{task.id}' (split '{c_split}', index {c_idx}) (Gate 2 violation)."
                )
            task_indices_in_record[s] = c_idx

            # Gate 6 Topology attribution check
            run_topo = resolve_topology_signature(run, db=db)
            if run_topo != r.topology_signature:
                raise ContaminatedSnapshotError(
                    f"Authoritative pool contains run '{s}' whose decision topology '{run_topo}' does not match aggregate topology '{r.topology_signature}' (Gate 6 violation)."
                )

            # Cell attribution check (Task category and complexity)
            if r.task_category != "GLOBAL" and task.category != r.task_category:
                raise ContaminatedSnapshotError(
                    f"Authoritative pool contains run '{s}' whose task category '{task.category}' does not match aggregate category '{r.task_category}'."
                )
            if r.complexity_level is not None and task.complexity_level != r.complexity_level:
                raise ContaminatedSnapshotError(
                    f"Authoritative pool contains run '{s}' whose task complexity '{task.complexity_level}' does not match aggregate complexity '{r.complexity_level}'."
                )

            # Telemetry extraction
            lat = extract_run_latency(run)
            toks = extract_run_tokens(run, db=db)
            if toks is None and eval_result.telemetry_snapshot:
                raw_t = eval_result.telemetry_snapshot.get("total_tokens")
                if raw_t is not None and not isinstance(raw_t, bool):
                    try:
                        toks = int(raw_t)
                    except (ValueError, TypeError):
                        toks = None
            if toks is None and hasattr(eval_result, "total_tokens"):
                raw_t = getattr(eval_result, "total_tokens", None)
                if raw_t is not None and not isinstance(raw_t, bool):
                    try:
                        toks = int(raw_t)
                    except (ValueError, TypeError):
                        toks = None

            admitted_runs_in_record.append(run)
            evals_in_record.append(eval_result)
            latencies_in_record.append(lat)
            if toks is not None:
                tokens_in_record.append(toks)
            task_ids_in_record.append(str(task.id))

        # Consistency Verification on Complete Record
        n = len(admitted_runs_in_record)

        # 1. Success rate consistency
        num_success = sum(1 for e in evals_in_record if e.task_success is True)
        expected_sr = (num_success / n) * 100.0
        if r.success_rate is not None and abs(r.success_rate - expected_sr) > 1e-3:
            raise ContaminatedSnapshotError(
                f"Aggregate success_rate inconsistency for record '{r.id}': stored {r.success_rate:.4f}% != expected {expected_sr:.4f}%."
            )

        # 2. Quality score consistency
        expected_quality = sum(e.rubric_quality_score for e in evals_in_record) / n
        if r.mean_quality_score is not None and abs(r.mean_quality_score - expected_quality) > 1e-3:
            raise ContaminatedSnapshotError(
                f"Aggregate mean_quality_score inconsistency for record '{r.id}': stored {r.mean_quality_score:.4f} != expected {expected_quality:.4f}."
            )

        # 3. Latency consistency
        expected_latency = sum(latencies_in_record) / n
        if r.mean_wall_clock_ms is not None and abs(r.mean_wall_clock_ms - expected_latency) > 1e-1:
            raise ContaminatedSnapshotError(
                f"Aggregate mean_wall_clock_ms inconsistency for record '{r.id}': stored {r.mean_wall_clock_ms:.2f} != expected {expected_latency:.2f}."
            )

        # 4. Token consistency (where available)
        if tokens_in_record and r.mean_tokens is not None:
            expected_tokens = sum(tokens_in_record) / len(tokens_in_record)
            if abs(r.mean_tokens - expected_tokens) > 1e-1:
                raise ContaminatedSnapshotError(
                    f"Aggregate mean_tokens inconsistency for record '{r.id}': stored {r.mean_tokens:.2f} != expected {expected_tokens:.2f}."
                )
        elif not tokens_in_record and r.mean_tokens is not None:
            raise ContaminatedSnapshotError(
                f"Aggregate mean_tokens inconsistency for record '{r.id}': stored {r.mean_tokens:.2f} but no source runs had complete token measurements."
            )

        # 5. Quality & Latency Standard Deviation checks when N >= 2
        if n >= 2:
            var_q = sum((e.rubric_quality_score - expected_quality) ** 2 for e in evals_in_record) / (n - 1)
            expected_std_q = math.sqrt(max(0.0, var_q))
            if r.std_quality_score is not None and abs(r.std_quality_score - expected_std_q) > 1e-3:
                raise ContaminatedSnapshotError(
                    f"Aggregate std_quality_score inconsistency for record '{r.id}': stored {r.std_quality_score:.4f} != expected {expected_std_q:.4f}."
                )

            var_l = sum((lat - expected_latency) ** 2 for lat in latencies_in_record) / (n - 1)
            expected_std_l = math.sqrt(max(0.0, var_l))
            if r.std_wall_clock_ms is not None and abs(r.std_wall_clock_ms - expected_std_l) > 1e-1:
                raise ContaminatedSnapshotError(
                    f"Aggregate std_wall_clock_ms inconsistency for record '{r.id}': stored {r.std_wall_clock_ms:.2f} != expected {expected_std_l:.2f}."
                )
        elif n == 1:
            # When N=1, sample standard deviation is mathematically undefined (0/0) and stored as 0.0
            if r.std_quality_score is not None and abs(r.std_quality_score - 0.0) > 1e-3:
                raise ContaminatedSnapshotError(
                    f"Aggregate std_quality_score for N=1 record '{r.id}' must be 0.0, but found {r.std_quality_score}."
                )
            if r.std_wall_clock_ms is not None and abs(r.std_wall_clock_ms - 0.0) > 1e-1:
                raise ContaminatedSnapshotError(
                    f"Aggregate std_wall_clock_ms for N=1 record '{r.id}' must be 0.0, but found {r.std_wall_clock_ms}."
                )

        # Watermark Slicing for Output Aggregate
        if max_watermark is not None:
            # Filter runs strictly to those with task_index <= max_watermark
            filtered_indices = [
                i for i, s in enumerate(source_ids)
                if task_indices_in_record[s] <= max_watermark
            ]
            if not filtered_indices:
                continue

            eff_source_ids = [source_ids[i] for i in filtered_indices]
            eff_tasks = sorted(list({task_ids_in_record[i] for i in filtered_indices}))
            eff_evals = [evals_in_record[i] for i in filtered_indices]
            eff_latencies = [latencies_in_record[i] for i in filtered_indices]
            eff_tokens = [tokens_in_record[i] for i in filtered_indices] if len(tokens_in_record) == n else []

            eff_n = len(filtered_indices)
            eff_sr = (sum(1 for e in eff_evals if e.task_success is True) / eff_n) * 100.0
            eff_mq = sum(e.rubric_quality_score for e in eff_evals) / eff_n
            eff_ml = sum(eff_latencies) / eff_n
            eff_mt = (sum(eff_tokens) / eff_n) if eff_tokens else r.mean_tokens

            if eff_n >= 2:
                eff_std_q = math.sqrt(max(0.0, sum((e.rubric_quality_score - eff_mq) ** 2 for e in eff_evals) / (eff_n - 1)))
                eff_std_l = math.sqrt(max(0.0, sum((lat - eff_ml) ** 2 for lat in eff_latencies) / (eff_n - 1)))
            else:
                eff_std_q = 0.0
                eff_std_l = 0.0

            agg = HistoricalTopologyAggregate(
                task_category=r.task_category,
                complexity_level=r.complexity_level,
                topology_signature=r.topology_signature,
                protocol_origin="CALIBRATION",
                source_run_ids=eff_source_ids,
                distinct_task_ids=eff_tasks,
                sample_count=eff_n,
                distinct_tasks=len(eff_tasks),
                mean_quality_score=eff_mq,
                std_quality_score=eff_std_q,
                mean_wall_clock_ms=eff_ml,
                std_wall_clock_ms=eff_std_l,
                mean_tokens=eff_mt,
                success_rate=eff_sr,
                shrinkage_weight=1.0,
                lookup_level=LOOKUP_EXACT_CELL,
            )
            aggregates.append(agg)
        else:
            distinct_tasks_set = sorted(list(set(task_ids_in_record)))
            agg = HistoricalTopologyAggregate(
                task_category=r.task_category,
                complexity_level=r.complexity_level,
                topology_signature=r.topology_signature,
                protocol_origin="CALIBRATION",
                source_run_ids=source_ids,
                distinct_task_ids=distinct_tasks_set,
                sample_count=r.sample_count,
                distinct_tasks=len(distinct_tasks_set),
                mean_quality_score=r.mean_quality_score,
                std_quality_score=r.std_quality_score,
                mean_wall_clock_ms=r.mean_wall_clock_ms,
                std_wall_clock_ms=r.std_wall_clock_ms,
                mean_tokens=r.mean_tokens,
                success_rate=r.success_rate,
                shrinkage_weight=1.0,
                lookup_level=LOOKUP_EXACT_CELL,
            )
            aggregates.append(agg)

    return aggregates


def validate_snapshot_mandatory_integrity(
    snapshot: EvidenceSnapshot,
    target_task: Union[Task, str, uuid.UUID, int],
    db: Optional[Session] = None,
    authoritative_pool: Optional[List[HistoricalTopologyAggregate]] = None,
    require_authoritative_completeness: bool = False,
) -> bool:
    """Execute the Six Mandatory Snapshot Integrity and Completeness Guards before selection.

    Guards:
      1. Fingerprint verification: Recomputes SHA-256 digest over canonical metadata and records (Immutability).
      2. Chronology and prequential isolation: Rejects current task outcomes, future task outcomes, and held-out contamination.
      3. Declared split and watermark: Validates split matches target task split and watermark matches required cutoff.
      4. Authoritative completeness: Verifies snapshot against the authoritative evidence pool (from DB or pool).
      5. Frozen status for held-out execution: Enforces is_frozen=True for held-out tasks.
      6. Snapshot identity consistency: Enforces canonical snapshot identity ('S40_FROZEN_HELD_OUT' for held-out tasks).

    Raises:
      ContaminatedSnapshotError: If any integrity or completeness invariant is violated.
    """
    if snapshot is None:
        raise ValueError("Cannot validate integrity of None snapshot.")

    # Guard 1: Fingerprint Verification (Immutability)
    snapshot.verify_immutability()

    # Resolve target task chronology
    target_index, target_split = resolve_task_chronology_index(target_task, db=db)

    # Guard 2: Declared Split Validation
    if snapshot.protocol_split != target_split:
        raise ContaminatedSnapshotError(
            f"Protocol split mismatch: target task '{target_task}' is '{target_split}', "
            f"but snapshot declared '{snapshot.protocol_split}'."
        )

    # Guard 3: Chronology and Prequential Content Validation (inspects content elements first)
    validate_snapshot_chronology(snapshot, target_task, db=db)

    # Watermark Bound Validation
    if not isinstance(snapshot.watermark, int) or snapshot.watermark < 0 or snapshot.watermark > 40:
        raise ContaminatedSnapshotError(
            f"Invalid snapshot watermark {snapshot.watermark}; must be integer in range [0, 40]."
        )

    if target_split == "CALIBRATION":
        required_watermark = target_index - 1
        if snapshot.watermark > required_watermark:
            raise ContaminatedSnapshotError(
                f"Snapshot watermark {snapshot.watermark} exceeds maximum permitted watermark {required_watermark} "
                f"for calibration task '{target_task}' (index {target_index}). Future leakage detected."
            )
        if snapshot.watermark < required_watermark:
            raise ContaminatedSnapshotError(
                f"Snapshot watermark {snapshot.watermark} is stale or incomplete for calibration task "
                f"'{target_task}' (index {target_index}). Required watermark is exactly {required_watermark} (S{required_watermark})."
            )
        if snapshot.is_frozen:
            raise ContaminatedSnapshotError(
                f"Calibration task '{target_task}' cannot use a frozen snapshot; is_frozen must be False."
            )
    elif target_split == "HELD_OUT":
        if snapshot.watermark < 40:
            raise ContaminatedSnapshotError(
                f"Held-out task '{target_task}' (index {target_index}) requires frozen S40 snapshot with "
                f"watermark 40, but received watermark {snapshot.watermark} (incomplete evidence)."
            )
        if snapshot.watermark > 40:
            raise ContaminatedSnapshotError(
                f"Held-out task '{target_task}' (index {target_index}) received snapshot with "
                f"watermark {snapshot.watermark} > 40 (held-out contamination)."
            )

    # Guard 5 & 6: Frozen Status and Canonical Snapshot Identity for Held-Out Execution
    if target_split == "HELD_OUT":
        if not snapshot.is_frozen:
            raise ContaminatedSnapshotError(
                f"Held-out task '{target_task}' (index {target_index}) requires a frozen S40 snapshot, "
                f"but received is_frozen=False."
            )
        if snapshot.snapshot_id != "S40_FROZEN_HELD_OUT":
            raise ContaminatedSnapshotError(
                f"Held-out task '{target_task}' requires canonical frozen snapshot identity 'S40_FROZEN_HELD_OUT', "
                f"but received '{snapshot.snapshot_id}'."
            )

    # Guard 4: Completeness Verification against Authoritative Evidence Source
    if db is not None:
        snapshot.verify_completeness_against_pool(
            available_pool=authoritative_pool,
            db=db,
            require_authoritative=True,
        )
    elif authoritative_pool is not None:
        snapshot.verify_completeness_against_pool(
            available_pool=authoritative_pool,
            db=None,
            require_authoritative=require_authoritative_completeness,
        )
    elif require_authoritative_completeness:
        raise ContaminatedSnapshotError(
            "Cannot establish authoritative completeness: no database session or authoritative pool provided."
        )

    return True


# ==============================================================================
# 4. Group B Delegation and Infeasibility Handling
# ==============================================================================

def delegate_to_group_b(
    task_analysis: TaskAnalysisResult,
    fallback_type: str,
    fallback_reason: str,
    snapshot_id: Optional[str] = None,
    registry: Optional[AgentCapabilityRegistry] = None,
    task_id: Optional[uuid.UUID] = None,
    run_id: Optional[uuid.UUID] = None,
) -> AdaptiveSelectionResult:
    """Delegate team selection to the Group B Heuristic Selector.

    Strict Governance Rules:
    1. Condition assignment remains GROUP_C; decision provenance explicitly records delegation.
    2. The Group B recommendation is revalidated against task capabilities.
    3. If Group B cannot find a feasible team (has_unresolved_gaps=True), returns status="INFEASIBLE_TASK".
    4. Group A is NEVER silently substituted.
    """
    effective_registry = registry or default_registry
    selector_b = HeuristicTeamSelector(registry=effective_registry)
    group_b_result: HeuristicSelectionResult = selector_b.select_team(task_analysis)

    # Check whether Group B has unresolved capability gaps
    if group_b_result.has_unresolved_gaps:
        logger.warning(
            "Group B fallback failed to cover required capabilities for task %s. Gaps: %s",
            task_analysis.task_key,
            group_b_result.capability_gap_vector.get("uncovered_capabilities"),
        )
        return AdaptiveSelectionResult(
            decision_id=uuid.uuid4(),
            run_id=run_id,
            task_id=task_id,
            task_key=task_analysis.task_key,
            condition_id=CONDITION_ID_GROUP_C,
            status=STATUS_INFEASIBLE_TASK,
            selected_team=[],
            selected_topology=[],
            candidate_topologies=group_b_result.candidate_topologies,
            cold_start_fallback_triggered=(fallback_type == FALLBACK_TYPE_COLD_START),
            fallback_type=fallback_type,
            delegated_to_condition=CONDITION_ID_GROUP_B,
            capability_gap_vector=group_b_result.capability_gap_vector,
            has_unresolved_gaps=True,
            justification_text=(
                f"Task execution halted as INFEASIBLE_TASK: Group B heuristic selector fallback "
                f"was unable to satisfy required capabilities: "
                f"{group_b_result.capability_gap_vector.get('uncovered_capabilities')}."
            ),
            rule_rationale=(
                f"Group C fallback delegation to Group B invoked due to '{fallback_type}'. "
                f"Group B rule evaluation fired rules {group_b_result.triggered_rule_ids}, "
                f"but remaining capability gaps could not be resolved."
            ),
            tradeoff_analysis="No viable team combination satisfies required task constraints.",
            evidence_snapshot_id=snapshot_id,
            confidence_score=0.0,
            selector_version=SELECTOR_VERSION,
        )

    # Group B produced a valid feasible team
    return AdaptiveSelectionResult(
        decision_id=uuid.uuid4(),
        run_id=run_id,
        task_id=task_id,
        task_key=task_analysis.task_key,
        condition_id=CONDITION_ID_GROUP_C,
        status=STATUS_FALLBACK_APPLIED,
        selected_team=group_b_result.selected_team,
        selected_topology=group_b_result.selected_topology,
        candidate_topologies=group_b_result.candidate_topologies,
        cold_start_fallback_triggered=(fallback_type == FALLBACK_TYPE_COLD_START),
        fallback_type=fallback_type,
        delegated_to_condition=CONDITION_ID_GROUP_B,
        historical_case_ids=[],
        capability_gap_vector=group_b_result.capability_gap_vector,
        has_unresolved_gaps=False,
        justification_text=(
            f"Group C delegated selection to Group B ({fallback_type}): {fallback_reason}. "
            f"Selected topology: {' -> '.join(group_b_result.selected_topology)}."
        ),
        rule_rationale=(
            f"Group C evaluated fallback trigger '{fallback_type}' ({fallback_reason}). "
            f"Delegated to Group B heuristic engine, which fired rules: {group_b_result.triggered_rule_ids}."
        ),
        tradeoff_analysis=group_b_result.tradeoff_analysis,
        evidence_snapshot_id=snapshot_id,
        confidence_score=0.0,
        selector_version=SELECTOR_VERSION,
    )


# ==============================================================================
# 5. Group C Adaptive Selector Foundation Engine
# ==============================================================================

class GroupCAdaptiveSelector:
    """Foundational selector for Experimental Condition C (AETHER Adaptive Teaming).

    Manages evidence retrieval, admission gate enforcement, prequential snapshot
    scoping, hierarchical lookup, and capability-safe fallback delegation.
    """

    def __init__(
        self,
        registry: Optional[AgentCapabilityRegistry] = None,
        db_session: Optional[Session] = None,
    ):
        self.registry: AgentCapabilityRegistry = registry or default_registry
        self.db: Optional[Session] = db_session

    def generate_candidate_topologies(
        self,
        domain: str,
        complexity_level: int,
    ) -> List[Tuple[List[str], List[str], str]]:
        """Generate canonical candidate collaboration topologies from registry.

        Returns:
          List of tuples: (canonical_agent_ids, display_names, signature_string)
        """
        # Formulate canonical topologies supported by the four core agents
        raw_candidates = [
            ([AGENT_ANALYST, AGENT_WRITER], ["Analyst", "Writer"], "Analyst->Writer"),
            ([AGENT_RESEARCHER, AGENT_WRITER], ["Researcher", "Writer"], "Researcher->Writer"),
            (
                [AGENT_RESEARCHER, AGENT_ANALYST, AGENT_WRITER],
                ["Researcher", "Analyst", "Writer"],
                "Researcher->Analyst->Writer",
            ),
            (
                [AGENT_ANALYST, AGENT_WRITER, AGENT_REVIEWER],
                ["Analyst", "Writer", "Reviewer"],
                "Analyst->Writer->Reviewer",
            ),
            (
                [AGENT_RESEARCHER, AGENT_ANALYST, AGENT_WRITER, AGENT_REVIEWER],
                ["Researcher", "Analyst", "Writer", "Reviewer"],
                "Researcher->Analyst->Writer->Reviewer",
            ),
        ]

        # Filter against registry complexity compatibility
        valid_candidates = []
        for agent_ids, display_names, sig in raw_candidates:
            # All agents in topology must support complexity tier
            supports_tier = all(
                complexity_level in self.registry.get_agent(aid).supported_complexities
                for aid in agent_ids
            )
            if supports_tier:
                valid_candidates.append((agent_ids, display_names, sig))

        # Sort lexicographically by signature to prevent OS-dependent hash iteration differences
        return sorted(valid_candidates, key=lambda c: c[2])

    def filter_feasible_candidates(
        self,
        candidates: List[Tuple[List[str], List[str], str]],
        required_capabilities: List[str],
    ) -> List[Tuple[List[str], List[str], str]]:
        """Stage 1: Filter candidate topologies for functional capability coverage and Writer guarantee."""
        feasible = []
        writer_id = AGENT_WRITER

        for agent_ids, display_names, sig in candidates:
            # 1. Sequential Writer Guarantee: last or second-to-last node must be Writer
            if writer_id not in agent_ids:
                continue

            # 2. Check capability coverage
            team_capabilities: Set[str] = set()
            all_available = True
            for aid in agent_ids:
                prof = self.registry.get_agent(aid)
                if not prof or not prof.is_available:
                    all_available = False
                    break
                team_capabilities.update(prof.capabilities)

            if not all_available:
                continue

            missing = [cap for cap in required_capabilities if cap not in team_capabilities]
            if not missing:
                feasible.append((agent_ids, display_names, sig))

        return feasible

    def select_team(
        self,
        task_analysis: TaskAnalysisResult,
        condition_id: str = CONDITION_ID_GROUP_C,
        snapshot: Optional[EvidenceSnapshot] = None,
        current_task_id: Optional[Union[uuid.UUID, str]] = None,
        task_id: Optional[uuid.UUID] = None,
        run_id: Optional[uuid.UUID] = None,
        seed: Optional[int] = None,
        run_number: int = 1,
    ) -> AdaptiveSelectionResult:
        """Execute Group C foundational team selection.

        Enforces:
        1. Condition must strictly be GROUP_C (rejects Group A/B).
        2. Feasibility filtering on candidate topologies (Stage 1).
        3. If no candidate is feasible -> delegates to Group B with CAPABILITY_EXHAUSTION.
        4. Evaluates evidence snapshot under prequential isolation.
        5. If all candidates trigger cold start -> delegates to Group B with COLD_START.
        6. Captures structured explainability, evidence provenance, and audit trails.
        """
        # Safety Check: Group C selector must never run for other experimental conditions
        if condition_id != CONDITION_ID_GROUP_C:
            raise ValueError(
                f"CRITICAL SAFETY VIOLATION: GroupCAdaptiveSelector invoked with condition_id '{condition_id}'. "
                f"Only '{CONDITION_ID_GROUP_C}' is permitted."
            )

        # Stage 1: Generate & Filter Feasible Candidate Topologies
        all_candidates = self.generate_candidate_topologies(
            domain=task_analysis.domain,
            complexity_level=task_analysis.complexity_level,
        )
        feasible_candidates = self.filter_feasible_candidates(
            candidates=all_candidates,
            required_capabilities=task_analysis.required_capabilities,
        )

        # Edge Case: All candidates infeasible -> Delegate to Group B
        if not feasible_candidates:
            logger.info(
                "Zero candidate topologies satisfied capability constraints for task %s. Delegating to Group B.",
                task_analysis.task_key,
            )
            return delegate_to_group_b(
                task_analysis=task_analysis,
                fallback_type=FALLBACK_TYPE_CAPABILITY_EXHAUSTION,
                fallback_reason="All candidate topologies failed required capability constraints or Writer guarantee.",
                snapshot_id=snapshot.snapshot_id if snapshot else None,
                registry=self.registry,
                task_id=task_id,
                run_id=run_id,
            )

        # Stage 2: Scope Evidence Snapshot (Mandatory Integrity and Completeness Verification)
        target_task_ref = current_task_id or task_analysis.task_key or task_id
        if target_task_ref is None:
            raise ValueError(
                "Cannot execute Group C selection: target task identifier is missing; unable to establish prequential chronology."
            )

        effective_snapshot = snapshot
        if effective_snapshot is None:
            # If no snapshot supplied and DB available, retrieve calibration snapshot
            effective_snapshot = self.retrieve_calibration_snapshot(
                current_task_id=target_task_ref,
            )
            if target_task_ref and effective_snapshot:
                effective_snapshot = effective_snapshot.for_task_repetition(target_task_ref, db=self.db)

        # Enforce Mandatory Snapshot Integrity and Completeness Boundary
        validate_snapshot_mandatory_integrity(
            snapshot=effective_snapshot,
            target_task=target_task_ref,
            db=self.db,
        )

        snapshot_id = effective_snapshot.snapshot_id if effective_snapshot else "EMPTY_SNAPSHOT"

        # Stage 3: Hierarchical Evidence Retrieval for Feasible Candidates
        evidence_by_signature: Dict[str, Tuple[Optional[HistoricalTopologyAggregate], str, float]] = {}
        sample_counts_summary: Dict[str, Dict[str, int]] = {}
        cold_start_arms: List[str] = []
        active_arms: List[str] = []

        for agent_ids, display_names, sig in feasible_candidates:
            if effective_snapshot:
                ev_rec, level, weight = effective_snapshot.find_evidence_hierarchical(
                    domain=task_analysis.domain,
                    complexity_level=task_analysis.complexity_level,
                    topology_signature=sig,
                )
            else:
                ev_rec, level, weight = None, LOOKUP_GROUP_B_FALLBACK, 0.0

            evidence_by_signature[sig] = (ev_rec, level, weight)
            n_tasks = ev_rec.distinct_tasks if ev_rec else 0
            n_runs = ev_rec.sample_count if ev_rec else 0
            sample_counts_summary[sig] = {"n_tasks": n_tasks, "n_runs": n_runs}

            if is_cold_start(n_tasks, n_runs):
                cold_start_arms.append(sig)
            else:
                active_arms.append(sig)

        # Check if ALL feasible candidate topologies are in cold start
        if len(cold_start_arms) == len(feasible_candidates):
            logger.info(
                "All %d feasible candidates in cold-start state for task %s. Delegating to Group B.",
                len(feasible_candidates),
                task_analysis.task_key,
            )
            return delegate_to_group_b(
                task_analysis=task_analysis,
                fallback_type=FALLBACK_TYPE_COLD_START,
                fallback_reason=(
                    f"Eligible calibration evidence below threshold (N_tasks < {PROVISIONAL_COLD_START_MIN_TASKS} "
                    f"or N_runs < {PROVISIONAL_COLD_START_MIN_RUNS}) for all feasible candidate topologies."
                ),
                snapshot_id=snapshot_id,
                registry=self.registry,
                task_id=task_id,
                run_id=run_id,
            )

        # Stage 4: Multi-Objective Posterior Sampling & Pareto-Filtered Constrained Utility (PFCU)
        effective_seed = seed if seed is not None else derive_selection_seed(
            task_id=target_task_ref,
            condition_id=condition_id,
            run_number=run_number,
        )
        rng = np.random.default_rng(np.random.PCG64(effective_seed))

        # Sort candidate topologies lexicographically to ensure candidate-iteration order invariance
        canonical_candidates = sorted(feasible_candidates, key=lambda c: c[2])

        posterior_params_by_sig: Dict[str, Any] = {}
        samples_by_sig: Dict[str, Tuple[float, float, float, float]] = {}
        sampled_metrics_by_sig: Dict[str, Dict[str, float]] = {}
        utilities_by_sig: Dict[str, float] = {}

        for agent_ids, display_names, sig in canonical_candidates:
            ev_rec, level, weight = evidence_by_signature[sig]

            ev_s_rate = getattr(ev_rec, "success_rate", None) if getattr(ev_rec, "success_rate", None) is not None else getattr(ev_rec, "task_success_rate", None)
            ev_q_mean = getattr(ev_rec, "mean_quality_score", None)
            ev_t_mean = getattr(ev_rec, "mean_wall_clock_ms", None) if getattr(ev_rec, "mean_wall_clock_ms", None) is not None else getattr(ev_rec, "mean_latency_ms", None)
            ev_t_std = getattr(ev_rec, "std_wall_clock_ms", None) if getattr(ev_rec, "std_wall_clock_ms", None) is not None else getattr(ev_rec, "std_latency_ms", None)
            ev_c_mean = getattr(ev_rec, "mean_tokens", None) if getattr(ev_rec, "mean_tokens", None) is not None else getattr(ev_rec, "mean_token_cost", None)

            # Posterior sampling for Task Success Rate (Beta-Binomial)
            if ev_rec is not None and ev_rec.sample_count > 0 and ev_s_rate is not None:
                s_count = ev_rec.sample_count
                succ_k = round((ev_s_rate / 100.0) * s_count)
                fail_k = max(0, s_count - succ_k)
                alpha_s = PRIOR_TASK_SUCCESS_ALPHA + succ_k
                beta_s = PRIOR_TASK_SUCCESS_BETA + fail_k
                s_draw = sample_task_success_posterior(
                    success_rate=ev_s_rate,
                    sample_count=s_count,
                    rng=rng,
                    prior_alpha=PRIOR_TASK_SUCCESS_ALPHA,
                    prior_beta=PRIOR_TASK_SUCCESS_BETA,
                )
            else:
                alpha_s = PRIOR_TASK_SUCCESS_ALPHA
                beta_s = PRIOR_TASK_SUCCESS_BETA
                s_draw = sample_task_success_posterior(
                    success_rate=None,
                    sample_count=0,
                    rng=rng,
                    prior_alpha=PRIOR_TASK_SUCCESS_ALPHA,
                    prior_beta=PRIOR_TASK_SUCCESS_BETA,
                )

            # Posterior sampling for Quality Score (Fractional Pseudo-Count Beta)
            if ev_rec is not None and ev_rec.sample_count > 0 and ev_q_mean is not None:
                s_count = ev_rec.sample_count
                alpha_q = PRIOR_QUALITY_ALPHA + s_count * ev_q_mean
                beta_q = PRIOR_QUALITY_BETA + s_count * (1.0 - ev_q_mean)
                q_draw = sample_quality_posterior(
                    mean_quality=ev_q_mean,
                    sample_count=s_count,
                    rng=rng,
                    prior_alpha=PRIOR_QUALITY_ALPHA,
                    prior_beta=PRIOR_QUALITY_BETA,
                )
            else:
                alpha_q = PRIOR_QUALITY_ALPHA
                beta_q = PRIOR_QUALITY_BETA
                q_draw = sample_quality_posterior(
                    mean_quality=None,
                    sample_count=0,
                    rng=rng,
                    prior_alpha=PRIOR_QUALITY_ALPHA,
                    prior_beta=PRIOR_QUALITY_BETA,
                )

            # Posterior sampling for Latency (Log-Normal Moment-Matched Plug-in Normal Mean)
            if ev_rec is not None and ev_rec.sample_count > 0 and ev_t_mean is not None:
                mu_ln_t, sigma_ln_t = calculate_lognormal_moments(
                    mean=ev_t_mean,
                    std=ev_t_std,
                    sample_count=ev_rec.sample_count,
                    cv_prior=PROVISIONAL_TOKEN_CV_PRIOR,
                    variance_floor=PROVISIONAL_VARIANCE_FLOOR,
                )
                t_draw = sample_cost_posterior_mean(
                    mean=ev_t_mean,
                    std=ev_t_std,
                    sample_count=ev_rec.sample_count,
                    rng=rng,
                    default_mean=PRIOR_UNOBSERVED_LATENCY_MS,
                    cv_prior=PROVISIONAL_TOKEN_CV_PRIOR,
                    variance_floor=PROVISIONAL_VARIANCE_FLOOR,
                )
            else:
                mu_ln_t, sigma_ln_t = calculate_lognormal_moments(
                    mean=PRIOR_UNOBSERVED_LATENCY_MS,
                    std=None,
                    sample_count=1,
                    cv_prior=PROVISIONAL_TOKEN_CV_PRIOR,
                    variance_floor=PROVISIONAL_VARIANCE_FLOOR,
                )
                t_draw = sample_cost_posterior_mean(
                    mean=None,
                    std=None,
                    sample_count=0,
                    rng=rng,
                    default_mean=PRIOR_UNOBSERVED_LATENCY_MS,
                    cv_prior=PROVISIONAL_TOKEN_CV_PRIOR,
                    variance_floor=PROVISIONAL_VARIANCE_FLOOR,
                )

            # Posterior sampling for Token Cost (Log-Normal Moment-Matched Plug-in Normal Mean)
            if ev_rec is not None and ev_rec.sample_count > 0 and ev_c_mean is not None:
                mu_ln_c, sigma_ln_c = calculate_lognormal_moments(
                    mean=ev_c_mean,
                    std=None,
                    sample_count=ev_rec.sample_count,
                    cv_prior=PROVISIONAL_TOKEN_CV_PRIOR,
                    variance_floor=PROVISIONAL_VARIANCE_FLOOR,
                )
                c_draw = sample_cost_posterior_mean(
                    mean=ev_c_mean,
                    std=None,
                    sample_count=ev_rec.sample_count,
                    rng=rng,
                    default_mean=PRIOR_UNOBSERVED_TOKENS,
                    cv_prior=PROVISIONAL_TOKEN_CV_PRIOR,
                    variance_floor=PROVISIONAL_VARIANCE_FLOOR,
                )
            else:
                mu_ln_c, sigma_ln_c = calculate_lognormal_moments(
                    mean=PRIOR_UNOBSERVED_TOKENS,
                    std=None,
                    sample_count=1,
                    cv_prior=PROVISIONAL_TOKEN_CV_PRIOR,
                    variance_floor=PROVISIONAL_VARIANCE_FLOOR,
                )
                c_draw = sample_cost_posterior_mean(
                    mean=None,
                    std=None,
                    sample_count=0,
                    rng=rng,
                    default_mean=PRIOR_UNOBSERVED_TOKENS,
                    cv_prior=PROVISIONAL_TOKEN_CV_PRIOR,
                    variance_floor=PROVISIONAL_VARIANCE_FLOOR,
                )

            posterior_params_by_sig[sig] = {
                "task_success": {"alpha": alpha_s, "beta": beta_s},
                "quality": {"alpha": alpha_q, "beta": beta_q},
                "latency_ms": {
                    "mu_ln": mu_ln_t,
                    "sigma_ln": sigma_ln_t,
                    "sample_count": ev_rec.sample_count if ev_rec else 0,
                },
                "token_cost": {
                    "mu_ln": mu_ln_c,
                    "sigma_ln": sigma_ln_c,
                    "sample_count": ev_rec.sample_count if ev_rec else 0,
                },
                "lookup_level": level,
                "shrinkage_weight": weight,
            }

            samples_by_sig[sig] = (q_draw, s_draw, t_draw, c_draw)
            sampled_metrics_by_sig[sig] = {
                "quality": q_draw,
                "task_success": s_draw,
                "latency_ms": t_draw,
                "token_cost": c_draw,
            }
            utilities_by_sig[sig] = calculate_constrained_utility(
                q=q_draw,
                s=s_draw,
                t=t_draw,
                c=c_draw,
            )

        # Stage 5: Pareto Filtering (Dominance Pruning)
        frontier_signatures = filter_pareto_non_dominated(samples_by_sig)
        if not frontier_signatures:
            frontier_signatures = [c[2] for c in canonical_candidates]

        # Stage 6: Constrained Utility Selection & Deterministic Tie-Breaking
        winning_sig = select_best_with_tie_break(
            candidate_signatures=frontier_signatures,
            utilities=utilities_by_sig,
            samples=samples_by_sig,
            epsilon=TIE_BREAK_EPSILON,
        )

        winning_candidate = next(c for c in canonical_candidates if c[2] == winning_sig)
        winning_ev, winning_level, winning_weight = evidence_by_signature[winning_sig]
        winning_cases = (
            winning_ev.source_run_ids
            if (winning_ev and winning_ev.source_run_ids)
            else []
        )
        winning_sample = samples_by_sig[winning_sig]
        winning_u = utilities_by_sig[winning_sig]

        justification_text = (
            f"Selected topology '{winning_sig}' via PFCU maximization with utility {winning_u:.4f} "
            f"(Q={winning_sample[0]:.3f}, S={winning_sample[1]:.3f}, T={winning_sample[2]:.1f}ms, C={winning_sample[3]:.1f} tokens) "
            f"under evidence level '{winning_level}' (shrinkage: {winning_weight:.2f})."
        )
        rule_rationale = (
            f"Evaluated {len(canonical_candidates)} feasible candidates against evidence snapshot '{snapshot_id}'. "
            f"Pareto frontier retained {len(frontier_signatures)} non-dominated candidate(s): {frontier_signatures}. "
            f"Active arms: {active_arms}; Cold-start arms: {cold_start_arms}."
        )
        tradeoff_analysis = (
            f"Executed multi-objective Thompson sampling draw with seed {effective_seed} (PCG64). "
            f"Pareto dominance filtering pruned {len(canonical_candidates) - len(frontier_signatures)} dominated candidates. "
            f"Optimal trade-off achieved across Quality (w={PROVISIONAL_WEIGHT_QUALITY}), "
            f"Success (w={PROVISIONAL_WEIGHT_SUCCESS}), Latency (w={PROVISIONAL_WEIGHT_LATENCY}), and Tokens (w={PROVISIONAL_WEIGHT_TOKENS})."
        )

        return AdaptiveSelectionResult(
            decision_id=uuid.uuid4(),
            run_id=run_id,
            task_id=task_id,
            task_key=task_analysis.task_key,
            condition_id=CONDITION_ID_GROUP_C,
            status=STATUS_SUCCESS,
            selected_team=winning_candidate[0],
            selected_topology=winning_candidate[1],
            candidate_topologies=[c[1] for c in canonical_candidates],
            sample_counts_by_topology=sample_counts_summary,
            posterior_parameters=posterior_params_by_sig,
            sampled_metrics=sampled_metrics_by_sig,
            sampled_utilities=utilities_by_sig,
            cold_start_fallback_triggered=False,
            fallback_type=None,
            delegated_to_condition=None,
            historical_case_ids=winning_cases,
            capability_gap_vector={"required": task_analysis.required_capabilities, "uncovered": []},
            has_unresolved_gaps=False,
            justification_text=justification_text,
            rule_rationale=rule_rationale,
            tradeoff_analysis=tradeoff_analysis,
            evidence_snapshot_id=snapshot_id,
            confidence_score=task_analysis.confidence,
            random_seed_used=effective_seed,
            prng_algorithm="numpy.random.PCG64",
            selector_version=SELECTOR_VERSION,
        )

    def retrieve_calibration_snapshot(
        self,
        current_task_id: Optional[Union[uuid.UUID, str]] = None,
    ) -> EvidenceSnapshot:
        """Query HistoricalPerformanceRecord to construct an authorized calibration snapshot.

        Enforces:
        - Protocol origin == 'CALIBRATION' strictly.
        - Excludes any runs associated with current_task_id to guarantee prequential isolation.
        """
        if self.db is None:
            return EvidenceSnapshot(
                snapshot_id="EMPTY_SNAPSHOT",
                records=[],
                protocol_split="CALIBRATION",
                watermark=0,
            )

        aggregates = retrieve_authoritative_evidence_pool(self.db)

        # Determine watermark from records
        max_idx = 0
        for r in aggregates:
            for tid in r.distinct_task_ids:
                try:
                    c_idx, c_split = resolve_task_chronology_index(tid, db=self.db)
                    if c_split == "CALIBRATION" and c_idx > max_idx:
                        max_idx = min(c_idx, 40)
                except ValueError:
                    pass

        snapshot = EvidenceSnapshot(
            snapshot_id=f"CALIB_SNAPSHOT_{utcnow().strftime('%Y%m%d_%H%M%S')}",
            records=aggregates,
            protocol_split="CALIBRATION",
            watermark=max_idx,
            is_frozen=False,
        )

        if current_task_id:
            return snapshot.for_task_repetition(current_task_id, db=self.db)

        return snapshot


def select_team_adaptively(
    task_analysis: TaskAnalysisResult,
    condition_id: str = CONDITION_ID_GROUP_C,
    snapshot: Optional[EvidenceSnapshot] = None,
    current_task_id: Optional[Union[uuid.UUID, str]] = None,
    task_id: Optional[uuid.UUID] = None,
    run_id: Optional[uuid.UUID] = None,
    registry: Optional[AgentCapabilityRegistry] = None,
    db_session: Optional[Session] = None,
    seed: Optional[int] = None,
    run_number: int = 1,
) -> AdaptiveSelectionResult:
    """Convenience functional wrapper for Group C adaptive team selection.

    Enforces the exact same mandatory validation boundary as GroupCAdaptiveSelector.select_team.
    """
    selector = GroupCAdaptiveSelector(registry=registry, db_session=db_session)
    return selector.select_team(
        task_analysis=task_analysis,
        condition_id=condition_id,
        snapshot=snapshot,
        current_task_id=current_task_id,
        task_id=task_id,
        run_id=run_id,
        seed=seed,
        run_number=run_number,
    )


# ==============================================================================
# 6. Relational Persistence Integration
# ==============================================================================

def persist_adaptive_selection_decision(
    db: Session,
    task_id: uuid.UUID,
    decision_result: AdaptiveSelectionResult,
    run_id: Optional[uuid.UUID] = None,
) -> TeamSelectionDecision:
    """Persist an AdaptiveSelectionResult to team_selection_decisions and decision_explanations.

    Strict Invariants:
    - Never mutates historical_performance_records.
    - Preserves condition_id as 'GROUP_C'.
    - If run_id is missing, raises ValueError to avoid synthetic foreign key invention.
    """
    effective_run_id = run_id or decision_result.run_id
    if effective_run_id is None:
        raise ValueError(
            "Cannot persist TeamSelectionDecision without a valid run_id because "
            "the database schema enforces a non-nullable foreign key constraint on experimental_runs.id."
        )

    decision = TeamSelectionDecision(
        id=decision_result.decision_id,
        run_id=effective_run_id,
        task_id=task_id,
        condition_id=decision_result.condition_id,
        selected_topology=decision_result.selected_topology,
        candidate_topologies=decision_result.candidate_topologies,
        capability_gap_vector=decision_result.capability_gap_vector,
        triggered_rule_ids=(
            [f"FALLBACK-{decision_result.fallback_type}"]
            if decision_result.fallback_type
            else ["ADAPTIVE-EVIDENCE-FOUNDATION"]
        ),
        historical_case_ids=[uuid.UUID(s) for s in decision_result.historical_case_ids],
        confidence_score=decision_result.confidence_score,
        created_at=decision_result.created_at,
    )
    db.add(decision)
    db.flush()

    explanation = DecisionExplanation(
        id=uuid.uuid4(),
        decision_id=decision.id,
        justification_text=decision_result.justification_text,
        rule_rationale=decision_result.rule_rationale,
        historical_evidence_summary=(
            f"Snapshot: {decision_result.evidence_snapshot_id}; "
            f"Evaluated arms: {decision_result.sample_counts_by_topology}; "
            f"Fallback: {decision_result.fallback_type} (delegated to {decision_result.delegated_to_condition})"
        ),
        tradeoff_analysis=decision_result.tradeoff_analysis,
        created_at=decision_result.created_at,
    )
    db.add(explanation)
    db.flush()

    return decision
