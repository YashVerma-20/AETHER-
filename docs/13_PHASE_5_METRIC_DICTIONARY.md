# AETHER — Phase 5 Metric Dictionary (Final Accepted Audit)

**Document Reference:** `docs/13_PHASE_5_METRIC_DICTIONARY.md`  
**Phase:** Phase 5 — Evaluation and Metrics Engine  
**Project:** AETHER (Adaptive Multi Agent Intelligence: A Performance-Aware Framework for Dynamic Agent Collaboration and Evaluation)  
**Parent Document:** `docs/05_RESEARCH_DESIGN.md`  
**Related Documents:** `docs/12_PHASE_5_EVALUATION_SPECIFICATION.md`, `docs/14_PHASE_5_EVALUATION_RUBRIC.md`  
**Status:** Final Frozen Planning Specification (Awaiting Independent Authorization — Zero Code Implementation)

---

## 1. Overview and Standardization

This dictionary provides rigorous mathematical definitions, operational constraints, missing-data rules, worked numerical examples, and automated testing strategies for all evaluation metrics across the AETHER framework.

---

## 2. Category A: Operational Reliability and Task Success

### Metric M-01: Pipeline Completion Status ($R_{\text{pipeline}}$)
- **Definition:** Binary indicator of whether the multi-agent execution pipeline reached a terminal state without unhandled exceptions, process crashes, or timeout terminations.
- **Formula:**
  $$R_{\text{pipeline}} = \mathbb{I}(\text{status} = \text{"COMPLETED"})$$
- **Variable Definitions:**
  - $\text{status} \in \{\text{"PENDING"}, \text{"RUNNING"}, \text{"COMPLETED"}, \text{"FAILED"}, \text{"TIMED_OUT"}\}$: Execution status string in `experimental_runs.status`.
- **Unit:** Dimensionless binary scalar $\{0, 1\}$.
- **Valid Range:** $0$ (Failed/Timed Out) or $1$ (Completed).
- **Optimization Direction:** Higher is better ($\uparrow$).
- **Missing Data Handling:** If status is null or run was aborted before logging, $R_{\text{pipeline}} = 0$.
- **Aggregation Level:** Run-level binary; aggregated at task level as percentage completion rate:
  $$\bar{R}_{\text{task}} = \frac{1}{R} \sum_{r=1}^{R} R_{\text{pipeline}, r} \times 100\%$$
- **Worked Numerical Example:**
  - Run 1 completes (`COMPLETED`): $R_{\text{pipeline}, 1} = 1$.
  - Run 2 times out (`TIMED_OUT`): $R_{\text{pipeline}, 2} = 0$.
  - Run 3 completes (`COMPLETED`): $R_{\text{pipeline}, 3} = 1$.
  - $\bar{R}_{\text{task}} = \frac{1 + 0 + 1}{3} \times 100\% = 66.67\%$.
- **Automated Test Strategy:** Inject mock pipeline exceptions and timeouts into the runner to assert $0$ output.

---

### Metric M-02: Deterministic Constraint Compliance Score ($C_{\text{rules}}$)
- **Definition:** Proportion of explicit, programmatic constraints (formatting, length limits, structural sections, AST syntax) satisfied by the target output.
- **Formula:**
  $$C_{\text{rules}} = \begin{cases} 
  1.0 & \text{if } N_{\text{rules}} = 0 \\
  \frac{1}{N_{\text{rules}}} \sum_{k=1}^{N_{\text{rules}}} c_k & \text{if } N_{\text{rules}} > 0 
  \end{cases}$$
- **Variable Definitions:**
  - $N_{\text{rules}} \in \mathbb{N}_0$: Total number of deterministic rules configured in `tasks.deterministic_constraints`.
  - $c_k \in \{0, 1\}$: Binary compliance flag for rule $k$, where $1$ indicates compliance and $0$ indicates violation.
- **Unit:** Dimensionless continuous scalar $[0.0, 1.0]$.
- **Valid Range:** $[0.00, 1.00]$.
- **Optimization Direction:** Higher is better ($\uparrow$).
- **Missing Data Handling:** If execution produced no output (empty string or failed run), $C_{\text{rules}} = 0.0$.
- **Aggregation Level:** Run-level continuous; aggregated at task-condition level as arithmetic mean $\bar{C}_{\text{rules}}$ and standard deviation $s_{C}$.
- **Worked Numerical Example:**
  - Task defines 4 constraints: (1) max 3 sentences, (2) valid JSON, (3) contains `### Analysis` section, (4) no mention of forbidden term "TensorFlow".
  - Output satisfies constraints (1), (3), and (4), but produces invalid JSON syntax (fails 2).
  - $N_{\text{rules}} = 4$, $\sum c_k = 1 + 0 + 1 + 1 = 3$.
  - $C_{\text{rules}} = \frac{3}{4} = 0.75$.
- **Automated Test Strategy:** Test against synthetic outputs designed to fail individual rules (e.g., regex word caps, unescaped JSON).

---

### Metric M-03: Overall Operational Task Success ($S_{\text{task}}$)
- **Definition:** Operational composite gate indicating whether an experimental execution achieved minimum real-world deployment viability, requiring pipeline stability, constraint compliance, and acceptable output quality.
- **Formula:**
  $$S_{\text{task}} = R_{\text{pipeline}} \times \mathbb{I}(C_{\text{rules}} \ge \tau_{\text{rules}}) \times \mathbb{I}(Q_{\text{out}} \ge \tau_{\text{qual}})$$
- **Variable Definitions:**
  - $R_{\text{pipeline}} \in \{0, 1\}$: Pipeline completion status (Metric M-01).
  - $C_{\text{rules}} \in [0.0, 1.0]$: Deterministic constraint score (Metric M-02).
  - $Q_{\text{out}} \in [0.0, 1.0]$: Subjective composite quality score (Metric M-04).
  - $\tau_{\text{rules}} = 0.85$ (Provisional threshold pending calibration validation).
  - $\tau_{\text{qual}} = 0.70$ (Provisional threshold pending calibration validation; corresponds to rubric Anchor 0.75).
- **Unit:** Dimensionless binary scalar $\{0, 1\}$.
- **Valid Range:** $0$ (Unsuccessful) or $1$ (Successful).
- **Optimization Direction:** Higher is better ($\uparrow$).
- **Missing Data Handling:** Any failed or un-evaluated run yields $S_{\text{task}} = 0$.
- **Aggregation Level:** Run-level binary; aggregated at task level as percentage Task Success Rate:
  $$\text{TSR} = \frac{1}{R} \sum_{r=1}^{R} S_{\text{task}, r} \times 100\%$$
- **Worked Numerical Example:**
  - Run 1: $R_{\text{pipeline}} = 1, C_{\text{rules}} = 1.00, Q_{\text{out}} = 0.82 \implies S_{\text{task}} = 1 \times 1 \times 1 = 1$.
  - Run 2: $R_{\text{pipeline}} = 1, C_{\text{rules}} = 0.75, Q_{\text{out}} = 0.85 \implies S_{\text{task}} = 1 \times 0 \times 1 = 0$ (Failed $\tau_{\text{rules}}=0.85$).
  - Run 3: $R_{\text{pipeline}} = 1, C_{\text{rules}} = 1.00, Q_{\text{out}} = 0.65 \implies S_{\text{task}} = 1 \times 1 \times 0 = 0$ (Failed $\tau_{\text{qual}}=0.70$).
  - $\text{TSR} = \frac{1 + 0 + 0}{3} \times 100\% = 33.33\%$.
- **Automated Test Strategy:** Parametric unit tests verifying truth table across all permutations of $(R, C, Q)$.

---

## 3. Category B: Output Quality Metrics

### Metric M-04: Composite Output Quality Score ($Q_{\text{out}}$)
- **Definition:** Multi-dimensional weighted scalar assessing factual accuracy, completeness, coherence, and relevance based on explicit rubric scoring anchors.
- **Formula:**
  $$Q_{\text{out}} = w_1 \cdot Q_{\text{correctness}} + w_2 \cdot Q_{\text{completeness}} + w_3 \cdot Q_{\text{coherence}} + w_4 \cdot Q_{\text{relevance}}$$
  where $w_1 = 0.35, w_2 = 0.25, w_3 = 0.20, w_4 = 0.20$ (weights sum to $1.00$, preserving `docs/05_RESEARCH_DESIGN.md`).
- **Variable Definitions:**
  - $Q_{\text{correctness}}, Q_{\text{completeness}}, Q_{\text{coherence}}, Q_{\text{relevance}} \in \{0.00, 0.25, 0.50, 0.75, 1.00\}$: Rubric anchor ratings.
- **Unit:** Dimensionless continuous scalar $[0.00, 1.00]$.
- **Valid Range:** $[0.00, 1.00]$.
- **Optimization Direction:** Higher is better ($\uparrow$).
- **Missing Data Handling:** If a run crashes or yields empty output, $Q_{\text{out}} = \text{null}$ (conditional quality is computed only over completed runs; operational success handles failures).
- **Aggregation Level:** Run-level score; aggregated at task level as task mean $\bar{Q}_{\text{out}}$ and standard deviation $s_{Q}$.
- **Worked Numerical Example:**
  - Evaluator ratings: Correctness = $0.75$, Completeness = $1.00$, Coherence = $0.75$, Relevance = $1.00$.
  - $Q_{\text{out}} = (0.35 \times 0.75) + (0.25 \times 1.00) + (0.20 \times 0.75) + (0.20 \times 1.00)$
  - $Q_{\text{out}} = 0.2625 + 0.2500 + 0.1500 + 0.2000 = 0.8625$.
- **Automated Test Strategy:** Mathematical verification against pre-computed synthetic anchor combinations.

---

## 4. Category C: Computational Efficiency and Resource Consumption

### Metric M-05: Wall-Clock Latency ($T_{\text{wall}}$)
- **Definition:** Total elapsed physical execution time from pipeline initialization to final output persistence.
- **Formula:**
  $$T_{\text{wall}} = t_{\text{completed}} - t_{\text{started}}$$
- **Variable Definitions:**
  - $t_{\text{started}}, t_{\text{completed}}$: High-resolution monotonic timestamps recorded via Python `time.perf_counter_ns()`.
- **Unit:** Milliseconds (ms) or Seconds (s).
- **Valid Range:** $T_{\text{wall}} > 0$.
- **Optimization Direction:** Lower is better ($\downarrow$).
- **Missing Data Handling:** For failed runs before pipeline start, $T_{\text{wall}}$ is null. For timed-out runs, $T_{\text{wall}} = T_{\text{timeout\_cap}} = 180,000\text{ ms}$.
- **Aggregation Level:** Run-level; reported as task mean $\bar{T}_{\text{wall}}$, standard deviation $s_T$, and median/IQR.
- **Worked Numerical Example:**
  - $t_{\text{started}} = 100.250\text{s}$, $t_{\text{completed}} = 189.570\text{s}$.
  - $T_{\text{wall}} = 189.570 - 100.250 = 89.320\text{s}$ ($89,320\text{ ms}$).
- **Automated Test Strategy:** Mock timers verifying accurate conversion between nanoseconds, milliseconds, and seconds.

---

### Metric M-06: Token Consumption ($C_{\text{token}}$)
- **Definition:** Total cumulative count of prompt evaluation and completion tokens processed by the local Ollama instance across all nodes in the execution run.
- **Formula:**
  $$C_{\text{token}} = \sum_{j=1}^{K} (p_j + c_j)$$
- **Variable Definitions:**
  - $K$: Number of agent execution records in the run.
  - $p_j \in \mathbb{N}_0$: `prompt_eval_count` reported by Ollama for invocation $j$.
  - $c_j \in \mathbb{N}_0$: `eval_count` reported by Ollama for invocation $j$.
- **Unit:** Integer token count.
- **Valid Range:** $C_{\text{token}} \ge 0$.
- **Optimization Direction:** Lower is better ($\downarrow$).
- **Missing Data Handling:** If Ollama metadata is missing, logged as null and excluded from sum with an `INCOMPLETE_TELEMETRY` flag.
- **Aggregation Level:** Run-level sum; reported as task-level mean $\bar{C}_{\text{token}}$.
- **Worked Numerical Example:**
  - Researcher: $p_1 = 350, c_1 = 210 \implies 560$ tokens.
  - Analyst: $p_2 = 620, c_2 = 180 \implies 800$ tokens.
  - Writer: $p_3 = 850, c_3 = 240 \implies 1,090$ tokens.
  - Reviewer: $p_4 = 1,120, c_4 = 110 \implies 1,230$ tokens.
  - $C_{\text{token}} = 560 + 800 + 1,090 + 1,230 = 3,680$ tokens.
- **Automated Test Strategy:** Unit test parsing mocked Ollama HTTP response bodies containing token metadata.

---

## 5. Category D: Multi-Objective Trade-Off and Teaming Dynamics

### Metric M-07: Tri-Objective Pareto Dominance and Normalized Efficiency Index

#### M-07a: Tri-Objective Pareto Dominance ($\succ$)
- **Definition:** Exact mathematical relation establishing whether an experimental condition achieves superior quality, lower latency, and lower token consumption relative to a competing condition on a given task unit.
- **Formula:**
  Let $\mathbf{u}_{X, i} = (\bar{Q}_{X, i}, \bar{T}_{X, i}, \bar{C}_{X, i})$ represent the vector of task-level means for Condition $X$ on task unit $i$.
  Condition $X$ Pareto-dominates Condition $Y$ on task $i$ ($X \succ_i Y$) iff both conditions have valid completed executions, and:
  $$(\bar{Q}_{X, i} \ge \bar{Q}_{Y, i} \land \bar{T}_{X, i} \le \bar{T}_{Y, i} \land \bar{C}_{X, i} \le \bar{C}_{Y, i}) \land (\bar{Q}_{X, i} > \bar{Q}_{Y, i} \lor \bar{T}_{X, i} < \bar{T}_{Y, i} \lor \bar{C}_{X, i} < \bar{C}_{Y, i})$$
- **Variable Definitions:**
  - $\bar{Q} \in [0.0, 1.0]$: Task-level mean composite output quality (Maximize).
  - $\bar{T} \in \mathbb{R}^+$: Task-level mean wall-clock latency in ms (Minimize).
  - $\bar{C} \in \mathbb{N}$: Task-level mean token consumption (Minimize).
- **Unit:** Boolean relation $\{\text{True}, \text{False}\}$.
- **Valid Range:** $\text{True}$ (Dominates) or $\text{False}$ (Does not dominate).
- **Missing Data Handling (Operational Failures):**
  - If either condition has zero completed runs ($N_{\text{comp}} = 0$) on task $i$, continuous measurements cannot be computed.
  - The cell is **excluded** from ordinary continuous Pareto dominance comparisons and recorded as `UNAVAILABLE_DUE_TO_OPERATIONAL_FAILURE`. No artificial values ($Q=0, T=\infty$) are assigned.
- **Aggregation Level:** Evaluated across valid task pairs; reported as Dominance Rate alongside the count of unavailable comparisons:
  $$D_{X \succ Y} = \frac{1}{N_{\text{valid}}} \sum_{i=1}^{N_{\text{valid}}} \mathbb{I}(X \succ_i Y) \times 100\%$$
- **Worked Numerical Example:**
  - Task 1:
    - Group A: $\bar{Q}_A = 0.82, \bar{T}_A = 120\text{s}, \bar{C}_A = 3,500$ tokens.
    - Group B: $\bar{Q}_B = 0.82, \bar{T}_B = 65\text{s}, \bar{C}_B = 1,800$ tokens.
  - Evaluation:
    - $\bar{Q}_B \ge \bar{Q}_A$ ($0.82 \ge 0.82$ True),
    - $\bar{T}_B \le \bar{T}_A$ ($65 \le 120$ True),
    - $\bar{C}_B \le \bar{C}_A$ ($1,800 \le 3,500$ True),
    - Strict inequality holds for both latency and tokens.
  - Result: Group B strictly dominates Group A ($B \succ_1 A = \text{True}$).
- **Automated Test Strategy:** Parametric unit tests verifying 3D coordinate non-dominated sorting and edge-case equality.

#### M-07b: Baseline-Normalized Efficiency Index ($J_{\text{eff}}$)
- **Definition:** Synthetic efficiency index summarizing output quality relative to baseline-normalized latency using a frozen calibration reference.
- **Formula:**
  $$\hat{T}_{X, i} = \frac{\bar{T}_{X, i}}{T_{\text{ref}, i}}$$
  $$J_{\text{eff}, X, i} = \frac{\bar{Q}_{X, i}}{\hat{T}_{X, i}} = \bar{Q}_{X, i} \times \frac{T_{\text{ref}, i}}{\bar{T}_{X, i}}$$
- **Calibration Freezing Rules:**
  - For calibration tasks ($i \in \{1, \dots, 40\}$): $T_{\text{ref}, i} = \bar{T}_{\text{Group A}, \text{cal}, i}$ (the task-level mean latency of Group A on that task).
  - For held-out tasks ($i \in \{41, \dots, 60\}$): $T_{\text{ref}, i} = \bar{T}_{\text{Group A}, \text{cal}}(d_i, c_i)$ (the calibration domain-complexity cell mean).
  - The vector $T_{\text{ref}}$ is frozen prior to evaluating Groups B and C and applied identically to Groups A, B, and C.
- **Unit:** Dimensionless continuous scalar.
- **Valid Range:** $J_{\text{eff}} \in (0.0, 10.0]$ (capped at $10.0$ to prevent asymptotic distortion as $T \to 0$).
- **Optimization Direction:** Higher is better ($\uparrow$).
- **Worked Numerical Example:**
  - Frozen reference for Task 5: $T_{\text{ref}, 5} = 100\text{s}$.
  - Group A: $\bar{T}_A = 100\text{s}, \bar{Q}_A = 0.80 \implies \hat{T}_A = 1.0, J_{\text{eff}, A} = 0.80$.
  - Group B: $\bar{T}_B = 50\text{s}, \bar{Q}_B = 0.80 \implies \hat{T}_B = 0.50, J_{\text{eff}, B} = \frac{0.80}{0.50} = 1.60$.
  - Group C: $\bar{T}_C = 40\text{s}, \bar{Q}_C = 0.84 \implies \hat{T}_C = 0.40, J_{\text{eff}, C} = \frac{0.84}{0.40} = 2.10$.
- **Automated Test Strategy:** Verify that baseline Group A on calibration tasks yields mean $J_{\text{eff}} \equiv \bar{Q}_A$.

---

### Metric M-08: Agent Utilization Metrics

#### M-08a: Unique-Agent Utilization Ratio ($U_{\text{agents}}$)
- **Definition:** Proportion of distinct agent roles invoked during an execution relative to the nominal 4-role baseline topology.
- **Formula:**
  $$U_{\text{agents}} = \frac{|T_{\text{unique}}|}{4.0}$$
- **Variable Definitions:**
  - $|T_{\text{unique}}| \in \{1, 2, 3, 4\}$: Count of distinct agent roles selected from $\{\text{Researcher}, \text{Analyst}, \text{Writer}, \text{Reviewer}\}$.
- **Unit:** Dimensionless continuous scalar $[0.25, 1.00]$.
- **Valid Range:** $[0.25, 1.00]$.
- **Optimization Direction:** Lower is better for simple tasks without degrading quality; scales with complexity.
- **Aggregation Level:** Run-level; reported as task-level mean $\bar{U}_{\text{agents}}$.
- **Worked Numerical Example:**
  - Pipeline executes `Analyst -> Writer -> Reviewer`: $|T_{\text{unique}}| = 3 \implies U_{\text{agents}} = \frac{3}{4.0} = 0.75$.
- **Automated Test Strategy:** Unit tests verifying unique role counting over trace state records.

#### M-08b: Total Agent Invocation Count ($K_{\text{total}}$)
- **Definition:** Total cumulative number of agent execution calls executed during a run, including retries and repeated node visits.
- **Formula:**
  $$K_{\text{total}} = \sum_{j=1}^M \mathbb{I}(\text{node } j \text{ executed})$$
- **Unit:** Integer count.
- **Valid Range:** $K_{\text{total}} \ge 1$.
- **Optimization Direction:** Lower is better for identical quality output.
- **Aggregation Level:** Run-level integer; reported as task-level mean $\bar{K}_{\text{total}}$.
- **Worked Numerical Example:**
  - Linear run with 4 agents: $K_{\text{total}} = 4$.
  - Adaptive run with 2 agents: $K_{\text{total}} = 2$.
- **Automated Test Strategy:** Assert that $K_{\text{total}} \equiv \text{len}(\text{agent\_execution\_records})$.

---

## 6. Category E: Reviewer Defect Detection and Actionability

### Metric M-09: Reviewer Defect Detection, Precision, and Recall

#### M-09a: Reviewer Defect Detection Flag ($D_{\text{detected}}$) [DIAGNOSTIC TELEMETRY ONLY]
- **Definition:** Diagnostic binary indicator of whether the Reviewer agent emitted one or more defect findings.
- **Formula:**
  $$D_{\text{detected}} = \mathbb{I}(\text{len}(\text{review\_output.issues}) > 0)$$
- **Unit:** Binary $\{0, 1\}$.
- **Operational Classification:** Diagnostic telemetry only. Does not reflect verified defect validity or model accuracy.

#### M-09b: Defect Detection Precision ($P_{\text{reviewer}}$) [PENDING HUMAN VALIDATION]
- **Definition:** Proportion of Reviewer defect citations verified as legitimate against human ground-truth reference defects.
- **Formula:**
  $$P_{\text{reviewer}} = \begin{cases}
  \text{N/A} & \text{if } \text{TP} + \text{FP} = 0 \text{ (Reviewer cited zero defects)} \\
  \frac{\text{TP}}{\text{TP} + \text{FP}} & \text{if } \text{TP} + \text{FP} > 0
  \end{cases}$$
- **Unit:** Continuous scalar $[0.0, 1.0]$ or `N/A`.
- **Zero-Denominator Rule:** When the prediction set is empty ($\text{TP} + \text{FP} = 0$), $P_{\text{reviewer}} = \text{N/A}$. It is never assigned an artificial 1.0.
- **Sample Summary Protocol:** Across the 108 audit runs, precision is summarized as Macro-Average Precision over all runs where $P \ne \text{N/A}$, accompanied by the total count of empty prediction runs ($N_{\text{empty\_pred}}$) and aggregate raw counts ($\sum \text{TP}$, $\sum \text{FP}$).

#### M-09c: Defect Detection Recall ($R_{\text{reviewer}}$) [PENDING HUMAN VALIDATION]
- **Definition:** Proportion of verified reference defects in the output that were successfully identified and cited by the Reviewer.
- **Formula:**
  $$R_{\text{reviewer}} = \begin{cases}
  \text{N/A} & \text{if } \text{TP} + \text{FN} = 0 \text{ (Output is verified clean; reference defects = 0)} \\
  \frac{\text{TP}}{\text{TP} + \text{FN}} & \text{if } \text{TP} + \text{FN} > 0
  \end{cases}$$
- **Unit:** Continuous scalar $[0.0, 1.0]$ or `N/A`.
- **Zero-Denominator Rule:** When the reference defect set is empty ($\text{TP} + \text{FN} = 0$), $R_{\text{reviewer}} = \text{N/A}$. It is never assigned an artificial 1.0.
- **Sample Summary Protocol:** Across the audit sample, recall is summarized as Macro-Average Recall over runs where $R \ne \text{N/A}$, accompanied by the total count of clean reference runs ($N_{\text{clean\_ref}}$) and aggregate raw counts ($\sum \text{TP}$, $\sum \text{FN}$).

---

## 7. Category F: Explainability and Decision Traceability

### Metric M-10: Decision Traceability & Human Understandability

#### M-10a: Decision Record Completeness ($X_{\text{complete}}$)
- **Definition:** Proportion of adaptive runs that produce fully valid, parseable controller decision records with non-empty capability gap vectors and rule/case citations.
- **Formula:**
  $$X_{\text{complete}} = \frac{1}{N_{\text{runs}}} \sum_{r=1}^{N_{\text{runs}}} \mathbb{I}(\text{valid schema} \land \text{gap vector} \ne \emptyset \land \text{citations} \ne \emptyset) \times 100\%$$
- **Unit:** Percentage $[0.0\%, 100.0\%]$.
- **Target:** $100.0\%$.

#### M-10b: Human-Rated Understandability Score ($U_{\text{human}}$)
- **Definition:** Average score on a 1–5 Likert scale assessed by independent human reviewers evaluating whether the recorded justification clearly and logically explains the chosen topology.
- **Formula:**
  $$U_{\text{human}} = \frac{1}{n_{\text{audit}}} \sum_{m=1}^{n_{\text{audit}}} u_m, \quad u_m \in \{1.0, 2.0, 3.0, 4.0, 5.0\}$$
- **Unit:** Likert scalar $[1.0, 5.0]$.
- **Target:** $U_{\text{human}} \ge 4.0 / 5.0$.
