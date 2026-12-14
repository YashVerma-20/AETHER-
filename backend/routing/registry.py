"""AETHER Agent Capability Registry (Phase 6.1).

Centrally maintains explicit, typed capability profiles for the 4 core agents:
1. Researcher
2. Analyst
3. Writer
4. Reviewer

Research Safeguards:
- No arbitrary performance scores, historical success rates, or empirical
  outcome data are stored in this registry.
- Agent capability profiles reflect purely operational architectures,
  input/output contracts, and verified baseline execution properties.
"""

from typing import Dict, List, Optional, Set, Tuple
from backend.routing.schemas import AgentCapabilityProfile

# Canonical Stable Identifiers
AGENT_RESEARCHER = "researcher"
AGENT_ANALYST = "analyst"
AGENT_WRITER = "writer"
AGENT_REVIEWER = "reviewer"

CANONICAL_AGENT_IDS = {
    AGENT_RESEARCHER,
    AGENT_ANALYST,
    AGENT_WRITER,
    AGENT_REVIEWER,
}

# Approved Benchmark Domains
BENCHMARK_DOMAINS = [
    "Technical Reasoning",
    "Synthesis & Summarization",
    "Structured Extraction",
    "Analysis & Critique",
]

# Baseline Evidence-Based Profiles
_DEFAULT_PROFILES: Dict[str, AgentCapabilityProfile] = {
    AGENT_RESEARCHER: AgentCapabilityProfile(
        agent_id=AGENT_RESEARCHER,
        display_name="Researcher",
        role_description="Extracts relevant facts, assumptions, and information gaps directly from task context without hallucination.",
        supported_domains=list(BENCHMARK_DOMAINS) + ["General"],
        supported_complexities=[1, 2, 3],
        input_requirements=[
            "task_prompt",
            "task_category",
            "complexity_level",
            "deterministic_constraints",
        ],
        output_contract={
            "type": "object",
            "properties": {
                "facts": {"type": "array", "items": {"type": "string"}},
                "assumptions": {"type": "array", "items": {"type": "string"}},
                "information_gaps": {"type": "array", "items": {"type": "string"}},
                "research_summary": {"type": "string"},
            },
            "required": ["facts", "assumptions", "information_gaps", "research_summary"],
        },
        capabilities=[
            "fact_extraction",
            "assumption_identification",
            "information_gap_detection",
            "context_synthesis",
        ],
        token_weight=0.22,  # Empirical baseline evidence: ~20-25% of total generated tokens
        execution_constraints={
            "timeout_ms": 30000,
            "max_retries": 2,
            "temperature": 0.2,
        },
        compatible_agents=[AGENT_ANALYST, AGENT_WRITER],
        is_available=True,
    ),
    AGENT_ANALYST: AgentCapabilityProfile(
        agent_id=AGENT_ANALYST,
        display_name="Analyst",
        role_description="Evaluates technical implications, trade-offs, supported conclusions, and strategic recommendations.",
        supported_domains=list(BENCHMARK_DOMAINS) + ["General"],
        supported_complexities=[1, 2, 3],
        input_requirements=[
            "facts",
            "assumptions",
            "information_gaps",
            "research_summary",
            "task_prompt",
        ],
        output_contract={
            "type": "object",
            "properties": {
                "implications": {"type": "array", "items": {"type": "string"}},
                "tradeoffs": {"type": "array", "items": {"type": "string"}},
                "supported_conclusions": {"type": "array", "items": {"type": "string"}},
                "speculative_points": {"type": "array", "items": {"type": "string"}},
                "analytical_recommendation": {"type": "string"},
            },
            "required": [
                "implications",
                "tradeoffs",
                "supported_conclusions",
                "speculative_points",
                "analytical_recommendation",
            ],
        },
        capabilities=[
            "implication_analysis",
            "tradeoff_evaluation",
            "deductive_reasoning",
            "recommendation_generation",
        ],
        token_weight=0.28,  # Empirical baseline evidence: ~25-30% of total generated tokens
        execution_constraints={
            "timeout_ms": 30000,
            "max_retries": 2,
            "temperature": 0.2,
        },
        compatible_agents=[AGENT_RESEARCHER, AGENT_WRITER],
        is_available=True,
    ),
    AGENT_WRITER: AgentCapabilityProfile(
        agent_id=AGENT_WRITER,
        display_name="Writer",
        role_description="Synthesizes upstream findings into a coherent, structured, constraint-compliant final deliverable.",
        supported_domains=list(BENCHMARK_DOMAINS) + ["General"],
        supported_complexities=[1, 2, 3],
        input_requirements=[
            "facts",
            "analytical_recommendation",
            "task_prompt",
            "deterministic_constraints",
        ],
        output_contract={
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "content": {"type": "string"},
                "key_takeaways": {"type": "array", "items": {"type": "string"}},
                "format_applied": {"type": "string"},
            },
            "required": ["title", "content", "key_takeaways", "format_applied"],
        },
        capabilities=[
            "content_synthesis",
            "formatting",
            "constraint_compliance",
            "technical_writing",
        ],
        token_weight=0.35,  # Empirical baseline evidence: ~30-40% of total generated tokens
        execution_constraints={
            "timeout_ms": 45000,
            "max_retries": 2,
            "temperature": 0.2,
        },
        compatible_agents=[AGENT_RESEARCHER, AGENT_ANALYST, AGENT_REVIEWER],
        is_available=True,
    ),
    AGENT_REVIEWER: AgentCapabilityProfile(
        agent_id=AGENT_REVIEWER,
        display_name="Reviewer",
        role_description="Critically audits deliverable against constraints, correctness, completeness, and consistency to return explicit verdicts.",
        supported_domains=list(BENCHMARK_DOMAINS) + ["General"],
        supported_complexities=[1, 2, 3],
        input_requirements=[
            "writer_output",
            "task_prompt",
            "facts",
            "deterministic_constraints",
        ],
        output_contract={
            "type": "object",
            "properties": {
                "passed": {"type": "boolean"},
                "rubric_assessment": {
                    "type": "object",
                    "properties": {
                        "correctness_score": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                        "completeness_score": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                        "coherence_score": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                        "compliance_score": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                    },
                    "required": [
                        "correctness_score",
                        "completeness_score",
                        "coherence_score",
                        "compliance_score",
                    ],
                },
                "issues_detected": {"type": "array", "items": {"type": "string"}},
                "review_summary": {"type": "string"},
            },
            "required": ["passed", "rubric_assessment", "issues_detected", "review_summary"],
        },
        capabilities=[
            "rubric_evaluation",
            "constraint_verification",
            "defect_detection",
            "quality_assessment",
        ],
        token_weight=0.15,  # Empirical baseline evidence: ~15-20% of total generated tokens
        execution_constraints={
            "timeout_ms": 30000,
            "max_retries": 2,
            "temperature": 0.2,
        },
        compatible_agents=[AGENT_WRITER],
        is_available=True,
    ),
}


class AgentCapabilityRegistry:
    """Centralized, typed registry for AETHER agent capabilities."""

    def __init__(self, profiles: Optional[Dict[str, AgentCapabilityProfile]] = None):
        """Initialize registry with given profiles or defaults."""
        self._profiles: Dict[str, AgentCapabilityProfile] = {}
        source = profiles or _DEFAULT_PROFILES
        for k, v in source.items():
            self._profiles[k.lower()] = v.model_copy(deep=True)

    def get_agent(self, agent_id: str) -> Optional[AgentCapabilityProfile]:
        """Look up agent profile by identifier (case-insensitive)."""
        if not agent_id:
            return None
        return self._profiles.get(agent_id.strip().lower())

    def get_all_agents(self) -> List[AgentCapabilityProfile]:
        """Return all registered agent profiles."""
        return list(self._profiles.values())

    def get_available_agents(self) -> List[AgentCapabilityProfile]:
        """Return all currently active and available agent profiles."""
        return [p for p in self._profiles.values() if p.is_available]

    def validate_capabilities(self, agent_id: str, required_capabilities: List[str]) -> bool:
        """Check whether the agent possesses all specified capabilities.

        Raises KeyError if agent is not registered.
        """
        agent = self.get_agent(agent_id)
        if not agent:
            raise KeyError(f"Agent '{agent_id}' is not registered in the capability registry.")
        agent_caps = set(agent.capabilities)
        return all(c in agent_caps for c in required_capabilities)

    def check_compatibility(self, agent_ids: List[str]) -> Tuple[bool, List[str]]:
        """Verify sequential or peer compatibility across a proposed agent team.

        Returns (is_compatible, list_of_incompatibilities).
        """
        incompatibilities: List[str] = []
        if len(agent_ids) <= 1:
            return True, []

        normalized = [a.strip().lower() for a in agent_ids]
        for i in range(len(normalized) - 1):
            curr_id = normalized[i]
            next_id = normalized[i + 1]

            curr_profile = self.get_agent(curr_id)
            if not curr_profile:
                incompatibilities.append(f"Unregistered agent '{curr_id}' in team specification.")
                continue

            next_profile = self.get_agent(next_id)
            if not next_profile:
                incompatibilities.append(f"Unregistered agent '{next_id}' in team specification.")
                continue

            # Check directional or peer compatibility
            if next_id not in [c.lower() for c in curr_profile.compatible_agents]:
                incompatibilities.append(
                    f"Agent '{curr_profile.display_name}' ({curr_id}) is not declared compatible with adjacent agent '{next_profile.display_name}' ({next_id})."
                )

        return (len(incompatibilities) == 0), incompatibilities

    def get_agents_for_domain(self, domain: str) -> List[AgentCapabilityProfile]:
        """Return all agents that declare support for the specified domain."""
        clean_domain = domain.strip().lower()
        results = []
        for p in self.get_available_agents():
            supported = [d.lower() for d in p.supported_domains]
            if clean_domain in supported or "general" in supported:
                results.append(p)
        return results

    def get_agents_for_complexity(self, complexity: int) -> List[AgentCapabilityProfile]:
        """Return all agents supporting the given complexity tier (1, 2, or 3)."""
        return [
            p for p in self.get_available_agents()
            if complexity in p.supported_complexities
        ]

    def get_agents_by_capability(self, capability: str) -> List[AgentCapabilityProfile]:
        """Return all agents that offer the requested capability."""
        clean_cap = capability.strip().lower()
        return [
            p for p in self.get_available_agents()
            if clean_cap in [c.lower() for c in p.capabilities]
        ]


# Singleton default registry
default_registry = AgentCapabilityRegistry()

