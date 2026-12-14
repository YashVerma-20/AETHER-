# Document 53: Phase 7.2 — Agent State Communication and Collaboration Layer

## 1. Executive Summary and Authorization

**Phase:** Phase 7.2  
**Topic:** Agent State Communication and Collaboration Layer  
**Date:** 2026-11-06  
**Status:** COMPLETE & VERIFIED  

This document formalizes the architecture, contract specifications, context construction mechanics, and verification results for the structured Agent Communication and Collaboration layer implemented on top of the accepted Phase 7.1 dynamic LangGraph orchestration framework.

### Core Principle
> **Agents should receive only relevant, validated information that is permitted by their role and the selected collaboration topology.**

AETHER explicitly decouples team selection (Phase 6) from workflow orchestration (Phase 7). To support variable collaboration topologies (such as 2-agent, 3-agent, and 4-agent teams) without assuming a monolithic 4-agent sequential pipeline, Phase 7.2 introduces structured, topology-aware communication handoffs, explicit context building rules, and comprehensive collaboration tracing.

---

## 2. Existing Communication Architecture vs Phase 7.2

Prior to Phase 7.2:
- Context passing between nodes in `DynamicWorkflow` was performed via ad-hoc string formatting inside each agent node method.
- Agents directly inspected shared state fields (`researcher_output`, `analyst_output`) without verifying whether those agents were actually members of the selected topology.
- There was no formal contract object representing the inter-agent information transfer, nor was there any telemetric trace recording whether handoffs were accepted, rejected, or excluded.

In Phase 7.2:
1. **Explicit Communication Contract (`AgentHandoffContract`):** Reusable Pydantic model encapsulating source, destination, execution order, validated content, schema validity, task/run identity, and warnings.
2. **Collaboration Telemetry (`CollaborationTrace`):** Formal trace model recording every handoff attempt, its resolution (`ACCEPTED`, `REJECTED`, `EXCLUDED`), exclusion reasons, and monotonic sequence order.
3. **Dedicated Context Builder (`ContextBuilder`):** Independent, deterministic context builder in `backend/agents/communication.py` that constructs prompt contexts tailored strictly to the selected topology.
4. **Information Isolation & Provenance:** Unselected agents' context is strictly marked `EXCLUDED`; raw fallback text is never promoted to validated content; schema validation is clearly distinguished from factual correctness.

---

## 3. Communication Contract Design (`AgentHandoffContract`)

The communication handoff contract is defined in [`backend/agents/schemas.py`](file:///d:/AETHER/backend/agents/schemas.py):

```python
class AgentHandoffContract(BaseModel):
    source_agent: str                      # Role of producing agent (Researcher, Analyst, Writer, Reviewer)
    destination_agent: str                 # Role of consuming agent
    source_execution_order: int            # 1-indexed execution order of producer
    source_output_type: str                # e.g., "ResearcherOutput", "AnalystOutput", "WriterOutput"
    validated_content: Optional[Dict[str, Any]] # Validated structured payload; None if invalid
    is_valid: bool                         # Whether source output passed schema validation
    timestamp: str                         # ISO 8601 UTC timestamp
    task_id: Optional[str] = None          # Authoritative task UUID
    run_id: Optional[str] = None           # Authoritative run UUID
    condition_id: Optional[str] = None     # Experimental condition (GROUP_A, GROUP_B, GROUP_C, CUSTOM)
    validation_warnings: List[str] = Field(default_factory=list)
    exclusion_reason: Optional[str] = None # Detailed diagnostic reason if rejected or excluded
```

### Invariants Enforced by Contract Validation:
1. **Known Agent Identifiers:** `source_agent` and `destination_agent` must be members of `VALID_AGENT_IDS` (`{"Researcher", "Analyst", "Writer", "Reviewer"}`).
2. **Self-Handoff Prohibited:** A handoff cannot have `source_agent == destination_agent`.
3. **No Raw Fallback Promotion:** If `is_valid` is `False`, `validated_content` MUST be `None`. Unvalidated raw fallback strings are strictly prevented from entering trusted structured context.
4. **Identity Binding:** `task_id`, `run_id`, and `condition_id` must match the execution context.

---

## 4. Topology-Aware Context Construction Rules

[`ContextBuilder`](file:///d:/AETHER/backend/agents/communication.py) builds the execution prompt for each agent node based on the selected topology and validated handoffs:

### 4.1 Researcher Node
- **Input:** Receives only original task prompt, category, and complexity level.
- **Handoffs:** Does not accept any predecessor handoffs (it is always the source or initial node).

### 4.2 Analyst Node
- **If Researcher was selected and valid (`ACCEPTED`):**
  - Formats verified research facts as sorted JSON.
  - Attaches explicit epistemic boundary: `"(Note: These facts have passed schema validation; factual truth is subject to domain evaluation.)"`
- **If Researcher was not selected (`EXCLUDED`):**
  - Explicitly states: `"(Researcher agent was not included in selected topology; analyzing task directly from prompt requirements.)"`
  - Zero fabricated facts or hallucinated citations.
- **If Researcher output was malformed (`REJECTED`):**
  - Explicitly states: `"(Upstream Researcher output was malformed: <reason>; no verified facts available)"`

### 4.3 Writer Node
- **Research Facts:** Includes schema-validated research facts if Researcher was selected and valid; explicitly marks unselected or malformed otherwise.
- **Analytical Trade-offs:** Includes schema-validated implications, tradeoffs, and recommendations if Analyst was selected and valid; explicitly marks unselected or malformed otherwise.
- **Deterministic Constraints:** Includes sorted JSON of task constraints.
- **Sole Deliverable Creator:** The Writer remains the sole final deliverable creator across all topologies.

### 4.4 Reviewer Node
- **Writer Deliverable Inspection:** Evaluates Writer's deliverable against original prompt and constraints.
- **Fail-Closed Guarantee:** If Writer handoff was rejected, missing, or malformed, Reviewer **cannot execute**. It raises `CommunicationError`, records the rejected handoff, and fails closed.

---

## 5. Collaboration Trace Structure (`CollaborationTrace`)

Every handoff attempt during execution generates a [`CollaborationTrace`](file:///d:/AETHER/backend/agents/schemas.py) appended to `DynamicPipelineState["handoff_traces"]`:

```python
class CollaborationTrace(BaseModel):
    handoff_order: int                     # Global monotonic sequence (1, 2, ...)
    source_agent: str                      # Producing agent
    destination_agent: str                 # Consuming agent
    output_type: str                       # e.g., "ResearcherOutput"
    status: str                            # "ACCEPTED", "REJECTED", or "EXCLUDED"
    is_valid: bool                         # Boolean validity
    exclusion_reason: Optional[str] = None # Diagnostic explanation
    validation_warnings: List[str]         # Warning details
    timestamp: str                         # UTC timestamp
```

### Trace Status Taxonomy:
- **`ACCEPTED`:** Source was selected, executed, valid, and successfully transferred to destination.
- **`REJECTED`:** Source output was malformed, missing, duplicated, ordering violated, or identity mismatched.
- **`EXCLUDED`:** Source or destination was intentionally not selected in `selected_topology`.

---

## 6. Supported Smaller Collaboration Topologies

The communication layer supports all topologies permitted by the existing selector and Writer Guarantee:
1. **`Researcher -> Writer`:** Analyst excluded; Writer receives research facts directly.
2. **`Analyst -> Writer`:** Researcher excluded; Analyst analyzes prompt directly; Writer receives analysis.
3. **`Researcher -> Analyst -> Writer`:** Reviewer excluded; Writer produces final deliverable.
4. **`Analyst -> Writer -> Reviewer`:** Researcher excluded; Analyst analyzes prompt directly; Reviewer inspects Writer output.
5. **`Researcher -> Writer -> Reviewer`:** Analyst excluded; Writer receives research facts directly; Reviewer inspects Writer output.
6. **`Researcher -> Analyst -> Writer -> Reviewer`:** Full 4-agent Group A baseline topology.

---

## 7. Experimental Isolation Across Groups A, B, and C

The collaboration layer logic is **completely identical** across experimental conditions:
- **Group A (Fixed Baseline):** Uses fixed 4-agent topology. Handoffs: R->A, R->W, A->W, W->Rv.
- **Group B (Heuristic Selection):** Uses statically selected topology (e.g., `["Analyst", "Writer"]`). Handoffs: A->W.
- **Group C (Adaptive Selection):** Uses dynamically adapted topology (e.g., `["Researcher", "Writer", "Reviewer"]`). Handoffs: R->W, W->Rv.

The collaboration layer does NOT:
- Read or modify historical performance records.
- Mutate routing decisions or candidate scores.
- Touch utility parameters or admission gates.
- Create cross-condition leakage.

---

## 8. Epistemic Distinction: Schema Validity vs Factual Correctness

AETHER strictly distinguishes **syntactic schema validation** from **empirical factual correctness**:
- Pydantic schema validation verifies that JSON keys exist and conform to declared types (`List[str]`, etc.).
- It does **not** prove that the statements extracted by the LLM are objectively true.
- Prompts constructed by `ContextBuilder` explicitly label content as `Schema-Validated` and attach the warning:
  `"(Note: These facts have passed schema validation; factual truth is subject to domain evaluation.)"`

---

## 9. Test Verification Suite (`TestAgentCommunicationAndCollaboration`)

The 25 focused tests in [`backend/tests/test_dynamic_orchestration.py`](file:///d:/AETHER/backend/tests/test_dynamic_orchestration.py) pass with 100% compliance:

| Test ID | Test Method | Scope & Verification | Result |
| :---: | :--- | :--- | :---: |
| 1 | `test_01_valid_researcher_to_analyst_handoff` | Valid Researcher-to-Analyst handoff with validated_content | **PASSED** |
| 2 | `test_02_valid_analyst_to_writer_handoff` | Valid Analyst-to-Writer handoff with analytical recommendations | **PASSED** |
| 3 | `test_03_valid_researcher_to_writer_handoff` | Direct Researcher-to-Writer handoff in skipping topologies | **PASSED** |
| 4 | `test_04_valid_writer_to_reviewer_handoff` | Complete deliverable handoff to Reviewer for inspection | **PASSED** |
| 5 | `test_05_researcher_absent_from_selected_topology` | Researcher absent: handoff EXCLUDED, Analyst prompt notes absence | **PASSED** |
| 6 | `test_06_analyst_absent_from_selected_topology` | Analyst absent: handoff EXCLUDED, Writer prompt notes absence | **PASSED** |
| 7 | `test_07_missing_predecessor_output` | Completed agent missing payload is REJECTED with clear reason | **PASSED** |
| 8 | `test_08_malformed_predecessor_output` | Malformed output has is_valid=False and validated_content=None | **PASSED** |
| 9 | `test_09_raw_fallback_exclusion_from_trusted_context` | Raw fallback is excluded from validated_content and prompt | **PASSED** |
| 10 | `test_10_invalid_source_agent_rejection` | Unknown source agent identifier is immediately REJECTED | **PASSED** |
| 11 | `test_11_invalid_destination_agent_rejection` | Unknown destination agent identifier is immediately REJECTED | **PASSED** |
| 12 | `test_12_task_identity_mismatch` | Mismatched task_id fails closed with REJECTED handoff | **PASSED** |
| 13 | `test_13_run_id_mismatch` | Mismatched run_id fails closed with REJECTED handoff | **PASSED** |
| 14 | `test_14_condition_attribution_mismatch` | Mismatched condition_id fails closed with REJECTED handoff | **PASSED** |
| 15 | `test_15_duplicate_handoff_prevention` | Repeated handoff between same pair is detected and REJECTED | **PASSED** |
| 16 | `test_16_handoff_ordering` | Backward / non-forward handoff violates ordering and is REJECTED | **PASSED** |
| 17 | `test_17_topology_aware_context_construction` | Topologies construct distinct prompts matching selected agents | **PASSED** |
| 18 | `test_18_deterministic_context_construction` | Identical inputs produce bit-for-bit identical prompt text | **PASSED** |
| 19 | `test_19_collaboration_trace_correctness` | Full workflow execution captures complete handoff traces | **PASSED** |
| 20 | `test_20_writer_final_deliverable_integrity` | Writer content is verified and promoted to final deliverable | **PASSED** |
| 21 | `test_21_reviewer_rejection_after_invalid_writer_output` | Malformed Writer output halts Reviewer and fails closed | **PASSED** |
| 22 | `test_22_no_information_leakage_across_executions` | Independent workflow executions maintain complete isolation | **PASSED** |
| 23 | `test_23_no_unselected_agent_information_leakage` | Pre-populated unselected agent outputs are strictly excluded | **PASSED** |
| 24 | `test_24_group_a_b_c_collaboration_layer_consistency` | All three conditions execute via identical collaboration logic | **PASSED** |
| 25 | `test_25_existing_evaluation_pipeline_compatibility` | Dynamic output integrates with constraints, rubric, synthesizer | **PASSED** |

---

## 10. Regression Verification Summary

- **Dynamic Orchestration Suite:** 72 passed, 0 failed in 0.41s (`backend/tests/test_dynamic_orchestration.py`).
- **Full Backend Regression Suite:** 379 passed, 0 failed in 5.44s across all test modules.
- **Database Safety Guard:** Zero connections to `aether_db`; `metadata/scheduled_manifest_v1.0.json` strictly absent (`False`).
- **Git State:** Clean, `git diff --cached` is 0.

---

## 11. Known Limitations & Next Milestones

1. **Sequential Execution Only:** In this milestone, execution remains strictly linear and sequential. Parallel execution (e.g., concurrent Researcher and Analyst execution) is deferred to future milestones.
2. **No Dynamic Mid-Execution Replacement:** Team selection occurs strictly pre-execution (Phase 6). If an agent fails mid-execution, the pipeline fails closed without dynamic agent replacement or retries.
3. **Next Milestone (Phase 7.3):** Feedback loop and multi-agent coordination telemetry persistence.

