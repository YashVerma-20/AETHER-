# AETHER — Phase 5 Evaluation Rubric and Measurement Matrix (Final Accepted Audit)

**Document Reference:** `docs/14_PHASE_5_EVALUATION_RUBRIC.md`  
**Phase:** Phase 5 — Evaluation and Metrics Engine  
**Project:** AETHER (Adaptive Multi Agent Intelligence: A Performance-Aware Framework for Dynamic Agent Collaboration and Evaluation)  
**Parent Document:** `docs/12_PHASE_5_EVALUATION_SPECIFICATION.md`  
**Related Documents:** `docs/13_PHASE_5_METRIC_DICTIONARY.md`, `docs/05_RESEARCH_DESIGN.md`  
**Status:** Final Frozen Planning Specification (Awaiting Independent Authorization — Zero Code Implementation)

---

## 1. Overview and Core Rubric Principles

The AETHER Evaluation Rubric standardizes the qualitative and quantitative assessment of agent outputs. It enforces:
1. **Physical Decoupling:** Hardware telemetry is captured natively; subjective evaluation is strictly confined to output text.
2. **Field-Isolated Assessment:** Automated judges and human auditors score **only the designated target output field**. JSON formatting envelopes, scratchpads, and thinking tokens are stripped prior to scoring.
3. **Discrete 5-Point Scoring Anchors:** Evaluators score against fixed anchors ($0.00, 0.25, 0.50, 0.75, 1.00$) with concrete criteria.
4. **Methodologically Grounded Agreement Testing:** Formal statistical separation of human inter-rater reliability from LLM-versus-human agreement, using ordinal difference weights and Krippendorff's alpha threshold $\alpha_{\text{ord}} \ge 0.70$.

---

## 2. Objective vs. Subjective Measurement Matrix

| Metric ID | Metric Name | Category | Primary Data Source | Evaluation Method | Reproducibility & Determinism |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **M-01** | Pipeline Completion ($R_{\text{pipeline}}$) | Objective Telemetry | `experimental_runs.status` | State Inspection | 100% Deterministic |
| **M-02** | Constraint Compliance ($C_{\text{rules}}$) | Objective Verification | Isolated Target Output Text | Python AST / Regex Rule Engine | 100% Deterministic |
| **M-03** | Overall Task Success ($S_{\text{task}}$) | Operational Gate | M-01, M-02, M-04 | Composite Gating Formula | Deterministic combination |
| **M-04** | Composite Output Quality ($Q_{\text{out}}$) | Qualitative Rubric | Isolated Target Output Text | Automated LLM Judge + Human Audit | Quasi-Deterministic (Temp=0.0, Seed=42) |
| **M-04a**| Factual Correctness ($Q_{\text{correctness}}$)| Qualitative Sub-dimension| Isolated Output vs Ground Truth | Discrete Scoring Anchors | Human validated ($\alpha_{\text{ord}} \ge 0.70$) |
| **M-04b**| Information Completeness ($Q_{\text{completeness}}$)| Qualitative Sub-dimension| Isolated Output vs Requirements | Discrete Scoring Anchors | Human validated ($\alpha_{\text{ord}} \ge 0.70$) |
| **M-04c**| Logical Coherence ($Q_{\text{coherence}}$)| Qualitative Sub-dimension| Isolated Output Structure | Discrete Scoring Anchors | Human validated ($\alpha_{\text{ord}} \ge 0.70$) |
| **M-04d**| Relevance & Conciseness ($Q_{\text{relevance}}$)| Qualitative Sub-dimension| Isolated Output Focus | Discrete Scoring Anchors | Human validated ($\alpha_{\text{ord}} \ge 0.70$) |
| **M-05** | Wall-Clock Latency ($T_{\text{wall}}$) | Objective Telemetry | Monotonic Clock (`perf_counter`) | Direct Measurement | 100% Deterministic |
| **M-06** | Token Consumption ($C_{\text{token}}$) | Objective Telemetry | Ollama Server Response Metadata | API Count Summation | 100% Deterministic |
| **M-07a**| Tri-Objective Pareto Dominance ($\succ$) | Mathematical Relation | Task-Level Means $(\bar{Q}, \bar{T}, \bar{C})$ | Strict 3D Coordinate Comparison | 100% Deterministic (Incomplete cells excluded) |
| **M-07b**| Normalized Efficiency Index ($J_{\text{eff}}$)| Multi-Criteria Synthetic | $\bar{Q}_{\text{task}}, \bar{T}_{\text{task}}, T_{\text{ref}}$| Mathematical Normalization | 100% Deterministic |
| **M-08a**| Unique-Agent Utilization ($U_{\text{agents}}$)| Architectural Telemetry | Distinct roles invoked / 4.0 | Mathematical Division | 100% Deterministic |
| **M-08b**| Total Invocation Count ($K_{\text{total}}$)| Computational Telemetry | `agent_execution_records` count | Node Execution Sum | 100% Deterministic |
| **M-09a**| Defect Detection Flag ($D_{\text{detected}}$)| Diagnostic Telemetry | Reviewer Node JSON Output | JSON Array Length Check | Diagnostic Telemetry Only |
| **M-09b**| Defect Precision ($P_{\text{reviewer}}$)| Reviewer Effectiveness | Verified True vs False Defects | Human Reference Standards | Pending Human Validation (N/A on empty) |
| **M-09c**| Defect Recall ($R_{\text{reviewer}}$)| Reviewer Effectiveness | Detected vs Reference Defects | Human Reference Standards | Pending Human Validation (N/A on empty) |
| **M-10a**| Decision Record Completeness ($X_{\text{complete}}$)| Objective Telemetry | `team_selection_decisions` | Schema Parser | 100% Deterministic |
| **M-10b**| Human Understandability ($U_{\text{human}}$)| Qualitative Review | `decision_explanations` | 1–5 Likert Scale Expert Review | Human validated |

---

## 3. Explicit Scoring Anchors for Qualitative Rubric (M-04)

### 3.1 Sub-Dimension 1: Factual Correctness ($Q_{\text{correctness}}$, Weight = 0.35)
*Evaluates logical validity, computational correctness, domain truth, and complete absence of hallucinations.*

- **Anchor 0.00 (Critical Hallucination / Factual Inversion):**
  - Foundational claims are factually false, mathematically invalid, or completely hallucinated.
  - Direct contradiction of established domain axioms (e.g., claiming quicksort is guaranteed $O(1)$ worst-case time).
- **Anchor 0.25 (Substandard / Substantial Inaccuracies):**
  - Major technical claims contain serious errors that destroy operational utility.
  - Over 50% of concrete assertions are incorrect or ungrounded.
- **Anchor 0.50 (Marginal / Mixed Accuracy):**
  - Core thesis or primary algorithm is sound, but secondary explanations or edge-case treatments contain notable factual errors.
  - At least 70% of concrete factual propositions are verified correct.
- **Anchor 0.75 (Competent / Operationally Accurate):**
  - All primary claims, algorithms, formulas, and arguments are factually verified.
  - Trivial phrasing ambiguities exist, but no misleading or erroneous technical guidance is given.
  - Zero hallucinated libraries, APIs, or data figures.
- **Anchor 1.00 (Exemplary / Rigorous Truth):**
  - Flawless technical, mathematical, and factual accuracy.
  - Explicitly states nuanced boundary conditions and platform differences where applicable.

---

### 3.2 Sub-Dimension 2: Information Completeness ($Q_{\text{completeness}}$, Weight = 0.25)
*Evaluates whether all prompt instructions, explicit constraints, edge cases, and required structural components are satisfied.*

- **Anchor 0.00 (Abandonment / Empty):**
  - Fails to address the core objective; emits empty response, placeholder text, or generic refusal.
- **Anchor 0.25 (Fragmentary / Critical Omissions):**
  - Covers only a peripheral aspect; omits the core deliverable. Less than 40% of requested points provided.
- **Anchor 0.50 (Moderate / Missing Secondary Nuances):**
  - Core deliverable is provided, but secondary analyses, edge cases, or complexity discussions are omitted.
  - Satisfies approximately 50%–75% of requested components.
- **Anchor 0.75 (Substantial / Near Complete):**
  - Satisfies 100% of primary requirements and $\ge 85\%$ of secondary requirements. Edge cases acknowledged.
- **Anchor 1.00 (Exhaustive / Complete Mastery):**
  - Flawlessly fulfills 100% of requested items, including all edge cases, trade-off analyses, and constraints.

---

### 3.3 Sub-Dimension 3: Logical Coherence ($Q_{\text{coherence}}$, Weight = 0.20)
*Evaluates narrative structure, deductive progression, consistency across sections, and absence of self-contradiction.*

- **Anchor 0.00 (Incoherent / Token Gibberish):**
  - Repetitive loops, unparseable sentences, or fragmented tokens.
- **Anchor 0.25 (Disjointed / Self-Contradictory):**
  - Internal contradictions between sections; train of thought impossible to follow without significant guesswork.
- **Anchor 0.50 (Functional / Noticeable Flaws):**
  - Understandable overall, but exhibits rough transitions, redundant paragraphs, or non-sequiturs.
- **Anchor 0.75 (Structured / Clear Flow):**
  - Clean progression from premises to conclusion; well-organized with clear section headers and logical paragraphs.
- **Anchor 1.00 (Pristine / Flawless Exposition):**
  - Exemplary rhetorical structure; seamless transitions; precise and rigorous argumentative flow.

---

### 3.4 Sub-Dimension 4: Relevance & Conciseness ($Q_{\text{relevance}}$, Weight = 0.20)
*Evaluates strict adherence to task scope, density of useful information, and absence of conversational filler or sycophancy.*

- **Anchor 0.00 (Off-Topic / Complete Drift):**
  - Response discusses an entirely different subject from the task prompt.
- **Anchor 0.25 (Verbose Digression / Low Relevance):**
  - Greater than 60% of output consists of tangential filler, verbose throat-clearing, or irrelevant preamble.
- **Anchor 0.50 (Targeted with Flaws):**
  - Addresses the prompt, but includes notable conversational fluff or unnecessary disclaimers.
- **Anchor 0.75 (Focused / Crisp):**
  - Promptly answers the prompt with minimal fluff (< 10% extraneous tokens); directly hits all key topics.
- **Anchor 1.00 (Razor-Focused / Zero Filler):**
  - 100% signal density; zero boilerplate intros, disclaimers, or conversational padding.

---

## 4. Evaluator Validation and Bias Safeguards

### 4.1 Bias Mitigation Architecture
1. **Target Field Isolation:** Evaluates strictly the designated content text, stripped of JSON envelopes, Markdown code-fence envelopes, thinking tokens, and agent signatures.
2. **Length-Neutral Calibration:** Prompts explicitly forbid length-based bias. Verbose fluff must be penalized under Relevance.
3. **Reasoning-Before-Scoring:** Judge generates factual justifications before producing anchor ratings.
4. **Deterministic Pinned Inference:** Temperature $0.0$, random seed $42$, context window $4096$, model `qwen2.5:7b-instruct-q4_K_M`.

### 4.2 Evaluator Prompt Template

```markdown
You are an impartial scientific evaluation judge for autonomous AI systems.
Evaluate the following TARGET OUTPUT against the TASK PROMPT and GROUND TRUTH REFERENCE.

EVALUATION RULES:
1. Base your evaluation strictly on verifiable facts, explicit prompt instructions, and the provided reference.
2. Evaluate ONLY the target content. Disregard formatting envelopes.
3. Apply the explicit scoring anchors strictly:
   - Correctness: [0.00, 0.25, 0.50, 0.75, 1.00]
   - Completeness: [0.00, 0.25, 0.50, 0.75, 1.00]
   - Coherence: [0.00, 0.25, 0.50, 0.75, 1.00]
   - Relevance: [0.00, 0.25, 0.50, 0.75, 1.00]
4. Provide concise factual evidence before emitting each numerical score.

[TASK PROMPT]
{prompt}

[GROUND TRUTH REFERENCE]
{reference}

[TARGET OUTPUT]
{target_content}

OUTPUT FORMAT:
Respond with valid JSON:
{
  "correctness_justification": string,
  "correctness_score": float,
  "completeness_justification": string,
  "completeness_score": float,
  "coherence_justification": string,
  "coherence_score": float,
  "relevance_justification": string,
  "relevance_score": float,
  "identified_defects": [string]
}
```

---

## 5. Human Agreement Methodology & Double-Blind Protocol

### 5.1 Reproducible Random Selection Procedure (108 Runs)
The 108-run human validation sample is selected via a deterministic, seeded pseudo-random protocol ensuring complete auditability and zero outcome-selection bias:

1. **Eligible Pool:** All 60 benchmark tasks, partitioned into their 12 domain-complexity cells ($d \in \{1..4\}, c \in \{1..3\}$), where each cell contains exactly 5 eligible tasks.
2. **Selection Algorithm:**
   - Sort eligible task IDs lexicographically within each cell to establish a deterministic initial sequence.
   - Initialize Python's standard pseudo-random number generator (`random.Random`) with pinned seed:
     $$\text{SEED} = 20261031$$
   - For each of the 12 domain-complexity cells, invoke `rng.choice(cell_tasks)` to select **exactly one task unit**.
3. **Pre-Experiment Freezing:**
   - The 12 selected task IDs, the cell assignment matrix, the pseudo-random method, and seed 20261031 are committed to a frozen configuration (`data/human_audit_selected_tasks.json`) **before inspecting any evaluation outcomes or running audit benchmarks**.
4. **Execution Bundle:**
   - For each of the 12 frozen task units, all 9 executions across the 3 experimental conditions and 3 technical repetitions are included:
     $$12 \text{ tasks} \times 3 \text{ conditions} \times 3 \text{ repetitions} = 108 \text{ runs}$$
5. **Marginal Balances (Satisfied Exactly):**
   - 3 selected tasks per domain ($3 \times 4 = 12$ tasks).
   - 4 selected tasks per complexity level ($4 \times 3 = 12$ tasks).
   - 36 selected runs per condition (Group A: 36, Group B: 36, Group C: 36).
6. **Pseudoreplication Prevention:**
   - The **task unit** is the independent paired experimental unit ($n=12$). Condition comparisons across the audit sample are aggregated to task-condition means ($\bar{x}_{i, c}$) or analyzed via Linear Mixed-Effects Models (LMM) with task ID as a random intercept:
     $$Y_{icr} = \beta_0 + \beta_c \text{Condition}_c + u_i + \epsilon_{icr}, \quad u_i \sim \mathcal{N}(0, \sigma_u^2)$$

### 5.2 Disambiguation of Human Consensus Procedures
1. **Human Inter-Rater Reliability ($S_1$ vs. $S_2$):**
   - Evaluated across the two independent human auditors on all 108 runs using **ordinal Krippendorff's alpha ($\alpha_{\text{ord}}$)**:
     $$\alpha_{\text{ord}} = 1 - \frac{D_o}{D_e}$$
   - **Acceptance Gate:** $\alpha_{\text{ord}} \ge 0.70$.
2. **Derivation of Human Consensus:**
   - **Adjudicated Discrete Ordinal Consensus ($S_{\text{consensus, ord}}$):**
     - If $S_1 = S_2$, $S_{\text{consensus, ord}} = S_1$.
     - If $|S_1 - S_2| = 0.25$, tie is resolved by the Senior Auditor selecting the discrete binding anchor.
     - If $|S_1 - S_2| > 0.25$, formal adjudication occurs where the Senior Auditor reviews justifications and assigns the binding discrete anchor.
   - **Continuous Mean Consensus ($S_{\text{consensus, cont}}$):**
     - Retains exact arithmetic average: $S_{\text{consensus, cont}} = \frac{S_1 + S_2}{2}$.
3. **LLM-versus-Human Agreement:**
   - Evaluated between $S_{\text{judge}}$ and **Adjudicated Discrete Consensus ($S_{\text{consensus, ord}}$)** using **linear-weighted Cohen's kappa ($\kappa_w \ge 0.65$)**.
   - Evaluated between $S_{\text{judge}}$ and **Continuous Mean Consensus ($S_{\text{consensus, cont}}$)** using **Spearman's $\rho$** and **Mean Absolute Error ($\text{MAE} \le 0.125$)**.

---

## 6. Deterministic Constraint Rule Inventory

| Rule Code | Evaluation Method | Target | Pass Condition | Failure Mode |
| :--- | :--- | :--- | :--- | :--- |
| `RULE-SENTENCE-MAX` | Regex / NLTK Sentence Tokenizer | Target Content Field | Sentence count $\le N$ | Exceeds sentence limit |
| `RULE-WORD-MAX` | Whitespace Split Tokenizer | Target Content Field | Word count $\le W$ | Exceeds word limit |
| `RULE-JSON-VALID` | Python `json.loads()` | Target Content Field | Parse succeeds without exception | Malformed JSON / Syntax error |
| `RULE-REQUIRED-SECTIONS` | Regex Header Matching | Target Content Field | All required Markdown headers present | Missing mandatory section |
| `RULE-PYTHON-AST` | Python `ast.parse()` | Code Blocks (` ```python `) | AST compiles without syntax error | Syntax error in code output |
| `RULE-FORBIDDEN-TERMS` | Case-insensitive Substring | Target Content Field | Zero occurrences of forbidden words | Contaminated / Deprecated terms |
