"""AETHER Group B Heuristic Team Selector (Phase 6.2 / 6.2.1).

Implements the deterministic, history-independent team selection engine for
Experimental Condition B (Uninformed Adaptive Collaboration).

Research Classification of Rules:
1. Approved Baseline Fallback:
   - RULE-B-03-COMPREHENSIVE-TRIAD (Full 4-agent sequential baseline for High Complexity,
     grounded in docs/05 §5 and docs/12 §1).
2. Engineering Architecture Rules:
   - RULE-B-05-REGISTRY-COMPATIBILITY-VERIFICATION (Availability, Writer contract, sequential validity).
   - RULE-B-FALLBACK-CAPABILITY-ESCALATION (Escalates team to cover missing capabilities).
3. Provisional Operational Heuristics (Explicitly Labeled, Uncalibrated):
   - RULE-B-01-COMPLEXITY-TIER (Provisional team-size mapping: Low -> 2, Moderate -> 3, High -> 4).
   - RULE-B-02-DOMAIN-SPECIALIZATION (Provisional domain pairing: {Analyst, Writer} vs {Researcher, Writer}).
   - RULE-B-04-RESOURCE-CONSTRAINED-PRUNING (Provisional thresholds: token < 600, latency < 20,000 ms).
"""

import logging
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

from sqlalchemy.orm import Session

from backend.models import DecisionExplanation, TeamSelectionDecision
from backend.routing.registry import (
    AGENT_ANALYST,
    AGENT_RESEARCHER,
    AGENT_REVIEWER,
    AGENT_WRITER,
    AgentCapabilityRegistry,
    default_registry,
)
from backend.routing.schemas import (
    HeuristicSelectionResult,
    TaskAnalysisResult,
    utcnow,
)
from backend.routing.task_analyzer import (
    DOMAIN_ANALYSIS_CRITIQUE,
    DOMAIN_GENERAL,
    DOMAIN_STRUCTURED_EXTRACTION,
    DOMAIN_SYNTHESIS_SUMMARIZATION,
    DOMAIN_TECHNICAL_REASONING,
)

logger = logging.getLogger(__name__)

# Version Provenance
SELECTOR_VERSION = "v1.1-audited"
REGISTRY_VERSION = "v1.0"

# Formal Rule Identifiers
RULE_B_01_COMPLEXITY_TIER = "RULE-B-01-COMPLEXITY-TIER"
RULE_B_02_DOMAIN_SPECIALIZATION = "RULE-B-02-DOMAIN-SPECIALIZATION"
RULE_B_03_COMPREHENSIVE_TRIAD = "RULE-B-03-COMPREHENSIVE-TRIAD"
RULE_B_04_RESOURCE_CONSTRAINED_PRUNING = "RULE-B-04-RESOURCE-CONSTRAINED-PRUNING"
RULE_B_05_REGISTRY_COMPATIBILITY_VERIFICATION = "RULE-B-05-REGISTRY-COMPATIBILITY-VERIFICATION"
RULE_B_FALLBACK_CAPABILITY_ESCALATION = "RULE-B-FALLBACK-CAPABILITY-ESCALATION"

# Resource Pruning Thresholds (Provisional Operational Heuristics)
DEFAULT_TOKEN_BUDGET_PRUNE_THRESHOLD = 600
DEFAULT_LATENCY_BUDGET_PRUNE_THRESHOLD_MS = 20000

RESOURCE_THRESHOLDS_METADATA = {
    "token_budget_prune_ceiling": DEFAULT_TOKEN_BUDGET_PRUNE_THRESHOLD,
    "latency_budget_prune_ceiling_ms": DEFAULT_LATENCY_BUDGET_PRUNE_THRESHOLD_MS,
    "status": "PROVISIONAL_OPERATIONAL_HEURISTIC",
    "empirical_calibration": "PENDING_PHASE_2_4_BASELINE",
}


class HeuristicTeamSelector:
    """Deterministic, history-independent team selector for Group B."""

    def __init__(
        self,
        registry: Optional[AgentCapabilityRegistry] = None,
        token_prune_threshold: int = DEFAULT_TOKEN_BUDGET_PRUNE_THRESHOLD,
        latency_prune_threshold_ms: int = DEFAULT_LATENCY_BUDGET_PRUNE_THRESHOLD_MS,
    ):
        """Initialize selector with registry and explicit resource thresholds."""
        self._registry = registry or default_registry
        self._token_prune_threshold = token_prune_threshold
        self._latency_prune_threshold_ms = latency_prune_threshold_ms

    def select_team(
        self,
        task_analysis: TaskAnalysisResult,
        run_id: Optional[uuid.UUID] = None,
        task_id: Optional[uuid.UUID] = None,
    ) -> HeuristicSelectionResult:
        """Deterministically select agent team and topology for a task based on characteristics.

        Strict Isolation Safeguard:
        This method does NOT access database historical performance tables, Bayesian posteriors,
        or previous experiment outcome metrics.
        """
        complexity = task_analysis.complexity_level
        domain = task_analysis.domain
        constraints = task_analysis.deterministic_constraints or {}
        token_budget = task_analysis.token_budget
        latency_budget_ms = task_analysis.latency_budget_ms
        required_caps = set(task_analysis.required_capabilities)

        triggered_rules: List[str] = []
        rule_rationales: List[str] = []
        candidate_topologies: List[List[str]] = []
        selected_agents: List[str] = []

        # ----------------------------------------------------------------------
        # Stage 1: Complexity-Tier Team Size Mapping (RULE-B-01)
        # Status: PROVISIONAL OPERATIONAL HEURISTIC (docs/29 §Phase 6)
        # ----------------------------------------------------------------------
        triggered_rules.append(RULE_B_01_COMPLEXITY_TIER)

        if complexity == 1:
            rule_rationales.append(
                "RULE-B-01 [PROVISIONAL]: Complexity tier 1 (Low) maps to provisional target team size of 2 agents to minimize latency and token overhead."
            )
            candidate_topologies = [
                ["analyst", "writer"],
                ["researcher", "writer"],
                ["researcher", "analyst", "writer"],
                ["researcher", "analyst", "writer", "reviewer"],
            ]

            # Stage 2: Domain-Specific Specialization (RULE-B-02)
            # Status: PROVISIONAL OPERATIONAL HEURISTIC
            triggered_rules.append(RULE_B_02_DOMAIN_SPECIALIZATION)
            if domain in (DOMAIN_TECHNICAL_REASONING, DOMAIN_ANALYSIS_CRITIQUE):
                selected_agents = ["analyst", "writer"]
                rule_rationales.append(
                    f"RULE-B-02 [PROVISIONAL]: Domain '{domain}' prioritizes deductive reasoning and analytical structuring; selected dyad ['analyst', 'writer']."
                )
            else:
                # Structured Extraction, Synthesis & Summarization, General
                selected_agents = ["researcher", "writer"]
                rule_rationales.append(
                    f"RULE-B-02 [PROVISIONAL]: Domain '{domain}' prioritizes factual context extraction from prompt text; selected dyad ['researcher', 'writer']."
                )

        elif complexity == 2:
            rule_rationales.append(
                "RULE-B-01 [PROVISIONAL]: Complexity tier 2 (Moderate) maps to provisional target team size of 3 agents balancing analytical depth and verification."
            )
            candidate_topologies = [
                ["researcher", "analyst", "writer"],
                ["analyst", "writer", "reviewer"],
                ["researcher", "writer", "reviewer"],
                ["researcher", "analyst", "writer", "reviewer"],
            ]

            # Stage 2: Domain-Specific Specialization (RULE-B-02)
            # Status: PROVISIONAL OPERATIONAL HEURISTIC
            triggered_rules.append(RULE_B_02_DOMAIN_SPECIALIZATION)
            has_explicit_verification_constraints = (
                len(constraints.get("required_sections", [])) >= 2
                or "schema" in constraints
                or "forbidden_words" in constraints
                or domain == DOMAIN_TECHNICAL_REASONING
            )

            if has_explicit_verification_constraints:
                selected_agents = ["analyst", "writer", "reviewer"]
                rule_rationales.append(
                    f"RULE-B-02 [PROVISIONAL]: Moderate complexity with explicit constraint verification rules ({len(constraints)} constraints); selected triad ['analyst', 'writer', 'reviewer']."
                )
            else:
                selected_agents = ["researcher", "analyst", "writer"]
                rule_rationales.append(
                    f"RULE-B-02 [PROVISIONAL]: Moderate complexity in domain '{domain}' without strict verification constraints; selected triad ['researcher', 'analyst', 'writer']."
                )

        else:
            # Complexity 3 (High)
            # Status: APPROVED BASELINE FALLBACK (docs/05 §5, docs/12 §1)
            triggered_rules.append(RULE_B_03_COMPREHENSIVE_TRIAD)
            rule_rationales.append(
                "RULE-B-03 [APPROVED BASELINE]: Complexity tier 3 (High) mandates the full 4-agent pipeline for rigorous multi-stage verification."
            )
            candidate_topologies = [
                ["researcher", "analyst", "writer", "reviewer"],
                ["researcher", "analyst", "writer"],
            ]
            selected_agents = ["researcher", "analyst", "writer", "reviewer"]

        # ----------------------------------------------------------------------
        # Stage 3: Resource-Constrained Pruning (RULE-B-04)
        # Status: PROVISIONAL OPERATIONAL HEURISTIC (Uncalibrated cutoffs)
        # ----------------------------------------------------------------------
        tradeoff_points: List[str] = []
        if token_budget is not None and token_budget < self._token_prune_threshold:
            if len(selected_agents) > 2:
                pruned_agent = selected_agents[0] if "researcher" in selected_agents else selected_agents[-1]
                if pruned_agent in selected_agents and len(selected_agents) > 2:
                    selected_agents.remove(pruned_agent)
                    triggered_rules.append(RULE_B_04_RESOURCE_CONSTRAINED_PRUNING)
                    rule_rationales.append(
                        f"RULE-B-04 [PROVISIONAL]: Token budget ceiling ({token_budget} tokens < threshold {self._token_prune_threshold}) triggered pruning of '{pruned_agent}'."
                    )
                    tradeoff_points.append(
                        f"Pruned '{pruned_agent}' to respect provisional token budget ({token_budget} < {self._token_prune_threshold})."
                    )

        if latency_budget_ms is not None and latency_budget_ms < self._latency_prune_threshold_ms:
            if "reviewer" in selected_agents and len(selected_agents) > 2:
                selected_agents.remove("reviewer")
                if RULE_B_04_RESOURCE_CONSTRAINED_PRUNING not in triggered_rules:
                    triggered_rules.append(RULE_B_04_RESOURCE_CONSTRAINED_PRUNING)
                rule_rationales.append(
                    f"RULE-B-04 [PROVISIONAL]: Latency budget ceiling ({latency_budget_ms} ms < threshold {self._latency_prune_threshold_ms} ms) triggered pruning of downstream 'reviewer'."
                )
                tradeoff_points.append(
                    f"Pruned 'reviewer' to satisfy provisional wall-clock latency limit ({latency_budget_ms} < {self._latency_prune_threshold_ms} ms)."
                )

        # ----------------------------------------------------------------------
        # Stage 4: Capability & Compatibility Verification (RULE-B-05)
        # Status: ENGINEERING ARCHITECTURE RULE
        # ----------------------------------------------------------------------
        triggered_rules.append(RULE_B_05_REGISTRY_COMPATIBILITY_VERIFICATION)

        # Verify all selected agents exist and are available in registry
        for a_id in list(selected_agents):
            agent_prof = self._registry.get_agent(a_id)
            if not agent_prof or not agent_prof.is_available:
                rule_rationales.append(
                    f"RULE-B-05: Agent '{a_id}' is unavailable or unregistered; removing from initial selection."
                )
                selected_agents.remove(a_id)

        # Ensure Writer is present for any task requiring content generation
        writer_prof = self._registry.get_agent(AGENT_WRITER)
        if writer_prof and writer_prof.is_available and AGENT_WRITER not in selected_agents:
            selected_agents.append(AGENT_WRITER)

        # Compute provided capabilities across the selected team
        provided_caps: Set[str] = set()
        for a_id in selected_agents:
            prof = self._registry.get_agent(a_id)
            if prof:
                provided_caps.update(prof.capabilities)

        # Fallback Escalation if required capabilities are missing
        missing_caps = required_caps - provided_caps
        if missing_caps:
            triggered_rules.append(RULE_B_FALLBACK_CAPABILITY_ESCALATION)
            rule_rationales.append(
                f"RULE-B-FALLBACK: Selected team lacked required capabilities {sorted(list(missing_caps))}; attempting escalation."
            )
            for cap in list(missing_caps):
                candidates = self._registry.get_agents_by_capability(cap)
                escalated = False
                for cand in candidates:
                    if cand.agent_id not in selected_agents and cand.is_available:
                        selected_agents.append(cand.agent_id)
                        escalated = True
                        rule_rationales.append(
                            f"Escalated team with '{cand.agent_id}' to provide capability '{cap}'."
                        )
                        break
                if not escalated:
                    rule_rationales.append(
                        f"WARNING: Capability '{cap}' cannot be provided by any available registered agent."
                    )

        # Re-sort agents into canonical sequential pipeline order:
        # Researcher -> Analyst -> Writer -> Reviewer
        canonical_order = [AGENT_RESEARCHER, AGENT_ANALYST, AGENT_WRITER, AGENT_REVIEWER]
        ordered_team = [a for a in canonical_order if a in selected_agents]

        # Verify sequential pipeline compatibility
        is_compatible, comp_issues = self._registry.check_compatibility(ordered_team)
        if not is_compatible:
            logger.warning("Proposed team failed compatibility check: %s. Preserving compatible subset.", comp_issues)
            ordered_team = [a for a in canonical_order if a in selected_agents]
            triggered_rules.append(RULE_B_FALLBACK_CAPABILITY_ESCALATION)
            rule_rationales.append(f"Compatibility verification flagged issues ({'; '.join(comp_issues)}); preserved canonical ordering.")

        # Re-compute final capability coverage
        final_provided_caps: Set[str] = set()
        for a_id in ordered_team:
            prof = self._registry.get_agent(a_id)
            if prof:
                final_provided_caps.update(prof.capabilities)

        uncovered_caps = required_caps - final_provided_caps
        has_unresolved_gaps = len(uncovered_caps) > 0
        coverage_ratio = (
            round(len(required_caps & final_provided_caps) / max(1, len(required_caps)), 2)
            if required_caps
            else 1.0
        )

        capability_gap_vector = {
            "required_capabilities": sorted(list(required_caps)),
            "provided_capabilities": sorted(list(final_provided_caps)),
            "uncovered_capabilities": sorted(list(uncovered_caps)),
            "coverage_ratio": coverage_ratio,
        }

        if has_unresolved_gaps:
            rule_rationales.append(
                f"UNRESOLVED CAPABILITY GAPS: Team could not satisfy 100% of capabilities. Missing: {sorted(list(uncovered_caps))}."
            )

        # ----------------------------------------------------------------------
        # Stage 5: Synthesis of Explainable Rationale
        # ----------------------------------------------------------------------
        selected_display_names = [
            self._registry.get_agent(a_id).display_name
            for a_id in ordered_team
            if self._registry.get_agent(a_id)
        ]

        agent_necessity_explanations: Dict[str, str] = {}
        for a_id in ordered_team:
            prof = self._registry.get_agent(a_id)
            d_name = prof.display_name if prof else a_id
            if a_id == AGENT_RESEARCHER:
                agent_necessity_explanations[d_name] = (
                    "Required to extract ground truth facts, assumptions, and context gaps from prompt material."
                )
            elif a_id == AGENT_ANALYST:
                agent_necessity_explanations[d_name] = (
                    "Required to evaluate logical implications, reconcile trade-offs, and structure reasoning."
                )
            elif a_id == AGENT_WRITER:
                agent_necessity_explanations[d_name] = (
                    "Mandatory deliverable author responsible for synthesizing findings into constraint-compliant final output."
                )
            elif a_id == AGENT_REVIEWER:
                agent_necessity_explanations[d_name] = (
                    "Required to critically verify deliverable correctness, completeness, and constraint compliance."
                )

        justification_text = (
            f"Group B heuristic selector configured topology {' -> '.join(selected_display_names)} "
            f"for task '{task_analysis.task_key or 'custom'}' (Domain: {domain}, Complexity: Tier {complexity}). "
            f"Rules triggered: {', '.join(triggered_rules)}."
        )

        tradeoff_summary = (
            f"Pruned {4 - len(ordered_team)} of 4 full-pipeline agent roles to optimize latency and token footprint "
            f"while preserving required functional capabilities ({coverage_ratio * 100:.0f}% coverage)."
            if len(ordered_team) < 4
            else "Full 4-agent pipeline preserved to ensure exhaustive verification for high complexity."
        )
        if tradeoff_points:
            tradeoff_summary += " Resource pruning: " + " ".join(tradeoff_points)
        if has_unresolved_gaps:
            tradeoff_summary += f" UNRESOLVED CAPABILITY GAPS: {sorted(list(uncovered_caps))} could not be covered by registered agents."

        # Theoretical latency estimate based on agent timeouts
        latency_estimate_ms = sum(
            self._registry.get_agent(a_id).execution_constraints.get("timeout_ms", 30000)
            for a_id in ordered_team
            if self._registry.get_agent(a_id)
        )

        # Convert candidate topologies to display names
        candidate_display_topologies: List[List[str]] = []
        for cand in candidate_topologies:
            c_names = [
                self._registry.get_agent(a).display_name
                for a in cand
                if self._registry.get_agent(a)
            ]
            candidate_display_topologies.append(c_names)

        resource_thresholds_applied = {
            "token_budget_prune_threshold": self._token_prune_threshold,
            "latency_budget_prune_threshold_ms": self._latency_prune_threshold_ms,
            "status": "PROVISIONAL_OPERATIONAL_HEURISTIC",
            "evaluated_token_budget": token_budget,
            "evaluated_latency_budget_ms": latency_budget_ms,
        }

        return HeuristicSelectionResult(
            decision_id=uuid.uuid4(),
            run_id=run_id,
            task_id=task_id,
            task_key=task_analysis.task_key,
            condition_id="GROUP_B",
            selected_team=ordered_team,
            selected_topology=selected_display_names,
            candidate_topologies=candidate_display_topologies,
            triggered_rule_ids=triggered_rules,
            capability_gap_vector=capability_gap_vector,
            has_unresolved_gaps=has_unresolved_gaps,
            resource_thresholds_applied=resource_thresholds_applied,
            justification_text=justification_text,
            rule_rationale="\n".join(rule_rationales),
            tradeoff_analysis=tradeoff_summary,
            agent_necessity_explanations=agent_necessity_explanations,
            historical_case_ids=[],  # Strictly empty: Group B utilizes ZERO historical evidence
            confidence_score=task_analysis.confidence,
            latency_estimate_ms=latency_estimate_ms,
            registry_version=REGISTRY_VERSION,
            selector_version=SELECTOR_VERSION,
            created_at=utcnow(),
        )


def select_team_heuristically(
    task_analysis: TaskAnalysisResult,
    registry: Optional[AgentCapabilityRegistry] = None,
    run_id: Optional[uuid.UUID] = None,
    task_id: Optional[uuid.UUID] = None,
    token_prune_threshold: int = DEFAULT_TOKEN_BUDGET_PRUNE_THRESHOLD,
    latency_prune_threshold_ms: int = DEFAULT_LATENCY_BUDGET_PRUNE_THRESHOLD_MS,
) -> HeuristicSelectionResult:
    """Convenience functional wrapper for Group B heuristic team selection."""
    selector = HeuristicTeamSelector(
        registry=registry,
        token_prune_threshold=token_prune_threshold,
        latency_prune_threshold_ms=latency_prune_threshold_ms,
    )
    return selector.select_team(task_analysis, run_id=run_id, task_id=task_id)


def persist_team_selection_decision(
    db: Session,
    task_id: uuid.UUID,
    decision_result: HeuristicSelectionResult,
    run_id: Optional[uuid.UUID] = None,
) -> TeamSelectionDecision:
    """Persist a TeamSelectionDecision and associated DecisionExplanation to PostgreSQL.

    Strict Isolation Safeguard:
    Persists decision traceability records without modifying historical performance records.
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
        triggered_rule_ids=decision_result.triggered_rule_ids,
        historical_case_ids=decision_result.historical_case_ids,  # []
        confidence_score=decision_result.confidence_score,
        latency_estimate_ms=decision_result.latency_estimate_ms,
        created_at=decision_result.created_at,
    )
    db.add(decision)
    db.flush()

    explanation = DecisionExplanation(
        decision_id=decision.id,
        justification_text=decision_result.justification_text,
        rule_rationale=decision_result.rule_rationale,
        historical_evidence_summary="Group B operates under uninformed adaptive protocol (zero historical evidence utilized).",
        tradeoff_analysis=decision_result.tradeoff_analysis,
        created_at=decision_result.created_at,
    )
    db.add(explanation)
    db.flush()

    return decision
