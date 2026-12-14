# AETHER — Frontend System Requirements and Target Architecture

**Document Identifier:** `docs/62_FRONTEND_SYSTEM_REQUIREMENTS_AND_ARCHITECTURE.md`  
**Phase:** Phase 8 Planning & Discovery  
**Title:** Comprehensive Frontend System Requirements, Information Architecture, and UX Design Specification  
**Status:** PROPOSED / SPECIFICATION  
**Date:** 2026-11-06  
**Auditor / Agent:** Google Antigravity Agentic IDE  
**Target Stack:** React 18+, Vite, TypeScript, Tailwind CSS, Recharts, Lucide Icons, TanStack Query  

---

## 1. Executive Summary

This document specifies the comprehensive frontend requirements, page-by-page information architecture, user journeys, and target visualization contracts for the **AETHER** user interface:

$$\textbf{AETHER: Adaptive Evaluation and Teaming through Historical Evidence and Reasoning}$$
$$\text{Full Title: \textit{Adaptive Multi Agent Intelligence: A Performance-Aware Framework for Dynamic Agent Collaboration and Evaluation}}$$

The AETHER frontend is designed to serve a dual role:
1. **Interactive Research Laboratory:** Enabling researchers to inspect, configure, execute, and monitor multi-agent workflows under three rigorously controlled experimental conditions:
   - **Group A:** Fixed 4-agent sequential baseline (`Researcher -> Analyst -> Writer -> Reviewer`).
   - **Group B:** Deterministic rule-based heuristic team selection.
   - **Group C:** History-informed Bayesian adaptive team selection via Pareto-Filtered Constrained Utility (PFCU) Thompson sampling.
2. **Transparent Scientific Telemetry & Evaluation Dashboard:** Exposing granular, un-manipulated metrics ($M_{01}$ through $M_{09}$), 4D rubric scores, deterministic constraint verifications, inter-agent collaboration contracts, attempt-level retry traces, and prequential historical evidence snapshots.

### Core Architecture Highlights
- **Zero Frontend Code Currently Exists:** The repository audit confirms that no frontend directory, `package.json`, or UI components currently exist on disk.
- **Approved UI Stack:** React 18+, Vite, TypeScript, Tailwind CSS, Recharts, and TanStack Query, as approved in Document 03.
- **Backend CORS Readiness:** `backend/main.py` is pre-configured with CORS for `http://localhost:5173` and `http://127.0.0.1:5173`.
- **Primary Backend Integration Gap:** The backend currently exposes execution synchronously via `POST /api/tasks/execute` and health pings via `GET /health`, but lacks dedicated REST query endpoints for listing runs, tasks, decisions, evaluations, and historical aggregates. Phase 8 will introduce these read APIs alongside the frontend.

---

## 2. Existing Frontend Audit (Part 1)

A thorough repository-wide audit was conducted to inspect all web assets, frontend dependencies, entrypoints, and configurations.

### 2.1 Audit Findings

| Category | Repository Evidence | Assessment |
|:---|:---|:---|
| **Frontend Directory** | Absent (`D:\AETHER\frontend` does not exist) | Needs initialization |
| **Package Manifest** | Absent (`package.json` does not exist in root or subdirectories) | Needs initialization |
| **Framework & Language** | No React/Vue/Svelte or TypeScript configurations present | Target: React 18+ & TypeScript 5+ |
| **Build Tooling** | No Vite, Webpack, or Turbopack configuration | Target: Vite 5+ |
| **Styling System** | No CSS, Tailwind, or PostCSS configuration | Target: Tailwind CSS 3.4+ |
| **Component Libraries** | None present | Target: Headless UI / Radix primitives + Lucide Icons |
| **Visualization Libraries** | None present | Target: Recharts 2.x |
| **State Management** | None present | Target: TanStack Query (React Query) + Zustand |
| **Authentication** | None present | Single-user local research workstation (no auth required) |
| **Routing** | None present | Target: React Router v6 |

### 2.2 Recommendation
A clean, modular frontend application structure must be initialized in `frontend/` conforming to the approved stack:
```text
frontend/
├── index.html
├── package.json
├── tsconfig.json
├── vite.config.ts
├── tailwind.config.js
├── postcss.config.js
└── src/
    ├── api/            # Typed API client, endpoints, and TanStack queries
    ├── assets/         # Static assets, SVG logos, and fonts
    ├── components/     # Reusable atomic UI components (Button, Card, Badge, Modal, etc.)
    │   ├── common/     # Generic layout and feedback widgets
    │   ├── visualizers/# Domain-specific charts (DAG, Radar, Posterior, Pareto)
    │   └── forms/      # Task submission, filter, and configuration inputs
    ├── layouts/        # RootLayout, Sidebar, Navbar, and PageShell
    ├── pages/          # 10 dedicated view containers
    ├── types/          # TypeScript interfaces mirroring backend Pydantic schemas
    ├── utils/          # Formatting (latency ms, token counters, rubric anchors)
    └── App.tsx         # Route definitions and query client provider
```

---

## 3. Complete System Architecture & Dataflow Mapping (Part 2)

The AETHER system connects human research interaction, dynamic orchestration, local LLM inference, multi-dimensional evaluation, and closed-loop Bayesian historical learning:

```mermaid
flowchart TD
    subgraph UI ["Frontend User Interface (React / Vite)"]
        UI_Submit["Task Submission & Catalog Browser"]
        UI_Live["Live Execution & DAG Collaboration View"]
        UI_Eval["4D Rubric & Metrics Inspector"]
        UI_Adaptive["Adaptive Intelligence & PFCU Visualizer"]
        UI_History["Historical Analytics & Snapshot Progression"]
    end

    subgraph API ["Backend API Layer (FastAPI)"]
        R_Tasks["POST /api/tasks/execute"]
        R_Query["GET /api/tasks, /api/runs, /api/history (Phase 8)"]
        R_Health["GET /health, /health/database"]
    end

    subgraph Core ["Orchestration & Decision Core"]
        Analyzer["TaskAnalyzer (Domain, Complexity, Caps)"]
        Selector["Team Selector (Group A / B / C Engine)"]
        Snapshot["Prequential Snapshot Isolation (S_k-1, S_40)"]
        Workflow["DynamicWorkflow (LangGraph Dynamic StateGraph)"]
        Recovery["execute_agent_with_retry (Backoff, Max 3)"]
        Ollama["Local Ollama Client (Qwen2.5:7b Q4_K_M)"]
    end

    subgraph EvalStore ["Evaluation & Closed-Loop Persistence"]
        Evaluator["EvaluationEngine (Rubric 4D + M-02 Constraints)"]
        Synthesizer["Task Success Synthesizer (M-03)"]
        Barrier["ExecutionFeedbackIntegrator (3-Repetition Barrier)"]
        Postgres[(PostgreSQL 17 Database: aether_db)]
    end

    UI_Submit -->|HTTP POST| R_Tasks
    R_Tasks --> Analyzer
    Analyzer --> Selector
    Selector --> Snapshot
    Snapshot -.->|Read Calibration Pool| Postgres
    Selector --> Workflow
    Workflow --> Recovery
    Recovery <-->|Raw Generation / JSON| Ollama
    Workflow --> Evaluator
    Evaluator --> Synthesizer
    Synthesizer --> Barrier
    Barrier -->|Row Lock & Atomic Commit| Postgres
    Barrier -->|Structured Response| R_Tasks
    R_Tasks -->|Synchronous JSON| UI_Live
    UI_Live --> UI_Eval
    UI_Eval --> UI_Adaptive
    Postgres -.->|Read Queries| R_Query
    R_Query --> UI_History
```

### Nature of Data Delivery: Synchronous vs Live Streaming vs Asynchronous Query
1. **Synchronous Execution API (`POST /api/tasks/execute`):**
   - The user triggers execution. The frontend displays an optimistic progress state (with elapsed timer). The request resolves synchronously in 5–30 seconds, returning a full `TaskExecutionResponse` containing final output, agent summaries, rubric scores, and historical updates.
2. **Read Query APIs (Phase 8 Additions):**
   - Allows historical browsing of stored runs, tasks, evaluations, and performance aggregates from PostgreSQL without triggering LLM inference.
3. **Live Streaming / Real-Time Progress (Recommended Phase 8 Enhancement):**
   - The existing backend runs synchronously. To support live stage-by-stage node illumination without heavy WebSocket infrastructure, Phase 8 will implement a lightweight SSE (Server-Sent Events) endpoint or stage-level callback polling so the UI illuminates active agent nodes as they complete.

---

## 4. Page-by-Page Detailed Frontend Requirements (Part 3)

The AETHER frontend is organized into 10 structured pages:

```mermaid
graph LR
    Nav[AETHER Shell] --> P1[1. Dashboard]
    Nav --> P2[2. Task Studio]
    Nav --> P3[3. Orchestration & Topology]
    Nav --> P4[4. Execution Monitor]
    Nav --> P5[5. Agent Collaboration]
    Nav --> P6[6. Adaptive Intelligence]
    Nav --> P7[7. Evaluation & Rubric]
    Nav --> P8[8. Deliverables & Reports]
    Nav --> P9[9. Historical Analytics]
    Nav --> P10[10. System Status]
```

---

### Page 1: Main Dashboard (`/` or `/dashboard`)
- **Primary Objective:** Provide a high-level research executive summary of system operations, benchmark progress, cross-condition comparison, and telemetry health.
- **Required Sections & Metrics:**
  1. **System Health Status Banner:** Live PostgreSQL connection status, Ollama service availability, active model ID (`qwen2.5:7b`), and test-db isolation indicator.
  2. **Core Research KPI Cards:**
     - *Total Runs Executed:* Count of all `ExperimentalRun` records.
     - *Task Success Rate ($M_{03}$):* Global % of runs satisfying $\text{Quality} \ge 0.70 \land \text{Constraints} = \text{Passed}$.
     - *Mean Wall-Clock Latency ($M_{01}$):* Global average with standard deviation.
     - *Mean Total Tokens ($M_{06}$):* Global average (only complete measurements included; incomplete omitted).
     - *Agent Invocation Ratio ($M_{05}$):* Average agent nodes invoked per task.
  3. **Cross-Condition Comparative Performance Widget:**
     - Side-by-side comparative bars for Group A (Fixed), Group B (Heuristic), and Group C (Adaptive).
     - Metrics compared: Success Rate, Mean Quality, Mean Latency, and Mean Token Cost.
  4. **Recent Execution Activity Stream:** Chronological feed of the last 10 executions showing Task Key, Condition, Selected Topology, Status badge (`COMPLETED` / `FAILED`), Duration, and timestamp.
  5. **Quick-Run Launcher:** One-click shortcuts to execute benchmark calibration tasks or custom prompts.

---

### Page 2: Task Studio & Submission (`/tasks` or `/tasks/new`)
- **Primary Objective:** Enable researchers to browse registered benchmark tasks or construct custom task execution requests under strict experimental controls.
- **Required Sections & Features:**
  1. **Benchmark Catalog Browser (60 Tasks):**
     - Filterable by Protocol Split (`CALIBRATION` tasks 1–40 vs `HELD_OUT` tasks 41–60).
     - Filterable by Domain (Technical Reasoning, Structured Extraction, Synthesis/Summarization, Analysis/Critique).
     - Filterable by Complexity Tier (Level 1 Low, Level 2 Moderate, Level 3 High).
     - Task card view showing title, key, required output format, deterministic constraints, and human-expert review status badge (flagging the 11 tasks pending review).
     - "Load into Studio" action pre-populating the execution form.
  2. **Custom Task Construction Form:**
     - Title, Task Key (auto-generated if empty), Prompt Text (mandatory, min 15 chars).
     - Declared Domain Category & Complexity Tier selector.
     - Deterministic Constraints Builder (word count range, required sections, forbidden keywords).
     - Optional Latency Budget ($ms$) and Token Budget.
  3. **Experimental Condition & Execution Mode Configuration:**
     - Condition Selector: `GROUP_A`, `GROUP_B`, `GROUP_C`, or `CUSTOM`.
     - Execution Mode: `CONTROLLED` (strict benchmark compliance) vs `CUSTOM` (untrusted ad-hoc).
     - Repetition Number ($1, 2, 3$).
     - Research Integrity Guard: The UI explicitly disables calibration historical updates when running held-out tasks ($k \in [41, 60]$) or when running under `CUSTOM` mode.
  4. **Submit Action:** Triggers execution with interactive state transition to the Execution Monitor.

---

### Page 3: Agent Orchestration & Team Topology (`/orchestration`)
- **Primary Objective:** Visualize team composition, sequential execution ordering, agent necessity justifications, and capability matching.
- **Required Sections & Visualizations:**
  1. **Selected Topology Visualizer:**
     - Visual flow showing agent pills in order: e.g., `Researcher` $\longrightarrow$ `Analyst` $\longrightarrow$ `Writer` $\longrightarrow$ `Reviewer`.
     - Highlights pruned/omitted agents with dimmed badges to illustrate resource conservation.
     - Sequential Writer Guarantee badge: Confirms `Writer` is present as terminal or pen-ultimate node.
  2. **Condition-Specific Selection Explanation Card:**
     - *Group A:* "Fixed Baseline: Complete 4-agent canonical pipeline applied uniformly."
     - *Group B:* Rule Rationale list showing exact fired rules (e.g., `RULE-B-01-COMPLEXITY-TIER`, `RULE-B-02-DOMAIN-SPECIALIZATION`).
     - *Group C:* Bayesian explanation showing Thompson sampling draw summaries, Pareto filtering rationale, and cold-start delegation notice if applicable.
  3. **Capability Coverage Matrix:**
     - Grid showing required capabilities (e.g., `fact_extraction`, `deductive_reasoning`, `technical_writing`, `constraint_verification`) mapped against the selected agents.
     - Verifies 100% coverage of task constraints.

---

### Page 4: Live Execution Monitor (`/execution/:runId` or `/execution/live`)
- **Primary Objective:** Provide transparent, real-time tracking of workflow execution, active agent states, retry recovery, and telemetry capture.
- **Required Sections & States:**
  1. **Execution Header:** Task Key, Condition Badge, Run Number ($r \in \{1, 2, 3\}$), Execution Mode, and Live Stopwatch.
  2. **Active Pipeline Stepper:**
     - Step 1: Task Analysis (Done).
     - Step 2: Team Selection (Done).
     - Step 3: Dynamic Graph Invocation (Active/Done).
     - Step 4: Multi-Agent Collaboration (Progress bar per node).
     - Step 5: Multi-Dimensional Evaluation (Pending/Done).
     - Step 6: Feedback & Barrier Finalization (Pending/Done).
  3. **Node Telemetry Cards (Per Agent):**
     - Active agent badge with animated pulse indicator.
     - Attempt counter: displays `Attempt 1 of 3`. On transient failure, displays `Retrying (Attempt 2, Backoff 1.0s)...`.
     - Status: `PENDING`, `RUNNING`, `COMPLETED`, `FAILED`, or `SKIPPED`.
     - Per-agent latency ($ms$) and tokens consumed.
  4. **Console Log & State Inspector:** Collapsible real-time trace log showing handoffs, warnings, and error diagnostics.

---

### Page 5: Agent Collaboration & State Handoffs (`/collaboration/:runId`)
- **Primary Objective:** Render inter-agent communication, structured handoff contracts, and collaboration traces without exposing internal secrets or presenting validation as factual truth.
- **Required Sections & Visualizations:**
  1. **Interactive Collaboration DAG:**
     - Visual Directed Acyclic Graph rendering nodes (Researcher, Analyst, Writer, Reviewer) and directed edges.
     - Edge badges displaying handoff status: `ACCEPTED` (Green), `WARNED` (Amber), `EXCLUDED` (Red).
     - Edge labels displaying payload size in characters.
  2. **Handoff Contract Inspector:**
     - Clicking an edge opens a side-drawer showing the `AgentHandoffContract`.
     - Displays source agent, destination agent, handoff order, timestamp, and transferred payload preview.
  3. **Structured Agent Deliverable Tabs:**
     - *Researcher Tab:* Extracted facts array, assumptions, information gaps, research summary.
     - *Analyst Tab:* Derived implications, trade-offs, supported conclusions, analytical recommendation.
     - *Writer Tab:* Draft sections, format compliance, final deliverable.
     - *Reviewer Tab:* Boolean pass/fail, rubric assessment scores, issues detected list.
  4. **Attribution & Epistemic Disclaimer:**
     - Explicit disclaimer: *"Structured schema validation confirms syntactic compliance with Pydantic contracts; it does not constitute external factual verification."*

---

### Page 6: Adaptive Intelligence & Decision Analysis (`/adaptive`)
- **Primary Objective:** Showcase the core research contribution of AETHER: history-informed adaptive selection, Bayesian posterior distributions, Thompson sampling draws, and Pareto filtering.
- **Required Sections & Visualizations:**
  1. **Bayesian Posterior Distribution Charts:**
     - *Beta Posterior (Quality):* Visual curve of $\text{Beta}(\alpha_Q, \beta_Q)$ per candidate topology showing uncertainty narrowing with increased sample count ($N_{\text{runs}}$).
     - *LogNormal Posterior (Latency & Tokens):* Distribution curve of sampled mean costs.
  2. **Thompson Sampling Draw Comparison Table:**
     - Lists all evaluated candidate topologies (e.g., `Analyst->Writer`, `Researcher->Writer`, `Researcher->Analyst->Writer->Reviewer`).
     - Shows sampled metrics: $\tilde{Q}$ (Quality draw), $\tilde{T}$ (Latency draw), $\tilde{C}$ (Token cost draw), and $\tilde{S}$ (Task success draw).
     - Displays calculated Constrained Utility:
       $$J_{\text{PFCU}} = w_Q \tilde{Q} + w_S \tilde{S} - w_T \frac{\tilde{T}}{T_{\text{norm}}} - w_C \frac{\tilde{C}}{C_{\text{norm}}}$$
     - Highlights the winning candidate selected for execution.
  3. **Pareto Trade-Off Frontier Scatterplot:**
     - 2D chart plotting Sampled Quality ($Y$-axis) vs Sampled Token Cost ($X$-axis).
     - Renders Pareto frontier line showing non-dominated topologies.
  4. **Cold-Start & Prequential Provenance Card:**
     - Displays current calibration watermark cutoff ($S_k$).
     - Displays distinct tasks ($N_{\text{tasks}}$) and eligible runs ($N_{\text{runs}}$).
     - Shows Cold-Start status: Active ($N_{\text{tasks}} < 3 \lor N_{\text{runs}} < 5 \implies \text{Delegated to Group B}$) vs Bayesian Active.

---

### Page 7: Evaluation, Rubric & Constraints Inspector (`/evaluation/:runId`)
- **Primary Objective:** Provide complete, transparent inspection of the Phase 5 evaluation engine outcomes, discrete rubric anchors, deterministic constraints, and M-03 task success synthesis.
- **Required Sections & Visualizations:**
  1. **4D Qualitative Rubric Radar Chart:**
     - Polar radar chart plotting Correctness, Completeness, Coherence, and Relevance.
     - Strict discrete anchors labeled on axes: $\{0.00, 0.25, 0.50, 0.75, 1.00\}$.
     - Displays composite rubric quality score: $Q = 0.40 C_{\text{corr}} + 0.30 C_{\text{comp}} + 0.15 C_{\text{coh}} + 0.15 C_{\text{rel}}$.
  2. **Deterministic Constraint Verification Checklist (M-02):**
     - Table listing every evaluated constraint: Word Count (Min/Max vs Actual), Required Sections (Present/Missing), Forbidden Keywords (Clean/Violated).
     - Status badges: `PASSED` (1.0) or `FAILED` (0.0).
  3. **M-03 Operational Task Success Synthesis Card:**
     - Large visual pass/fail indicator.
     - Displays the synthesized boolean formula:
       $$\text{Task Success} \iff (\text{Pipeline Completed}) \land (Q \ge 0.70) \land (\text{All Constraints Passed})$$
     - Explicit diagnostic reason string (e.g., `ALL_CRITERIA_SATISFIED`, `QUALITY_BELOW_THRESHOLD`, `WORD_COUNT_OUT_OF_BOUNDS`).
  4. **Independent Telemetry & Metric Completeness Card:**
     - Latency ($M_{01}$): measured wall-clock milliseconds.
     - Tokens ($M_{06}$): Prompt tokens, completion tokens, total tokens.
     - Measurement completeness badge: `COMPLETE`, `PARTIAL`, or `UNMEASURED`.
     - Strict integrity note: Unmeasured tokens are never displayed as zero.

---

### Page 8: Deliverables & Execution Reports (`/reports/:runId`)
- **Primary Objective:** Deliver the complete post-execution report, final output document, execution audit trail, and export facilities.
- **Required Sections & Features:**
  1. **Final Output Viewer:**
     - Rich Markdown renderer formatting headings, code blocks, tables, and lists.
     - "Raw Markdown" toggle and "Copy to Clipboard" button.
  2. **Execution Timing Waterfall:**
     - Horizontal Gantt-style timeline displaying duration of each agent node.
  3. **Token Consumption Breakdown:**
     - Stacked bar chart showing prompt vs completion tokens per agent.
  4. **Audit Trail & Provenance Metadata:**
     - Task Key, Condition, Model ID (`qwen2.5:7b`), Quantization (`Q4_K_M`), Run Number, Evaluator Type (`AUTOMATED`), Repetition Barrier status (`PENDING_BARRIER` / `ACCEPTED`).
  5. **Export Facility:**
     - "Download Executive PDF / Markdown Report" button.
     - "Export Raw Audit JSON" button.

---

### Page 9: Historical Performance & Research Analytics (`/analytics`)
- **Primary Objective:** Visualize long-term prequential historical learning, calibration progression, held-out evaluation isolation, and cross-condition benchmark performance.
- **Required Sections & Visualizations:**
  1. **Prequential Snapshot Progression Timeline ($S_0 \to S_{40}$):**
     - Interactive timeline showing evidence accumulation across calibration tasks 1 through 40.
     - Shows how candidate win-rates and variance estimates evolved chronologically.
  2. **Held-Out S40 Isolation Guard:**
     - Prominent banner confirming tasks 41–60 observe frozen $S_{40}$ snapshot.
     - Confirms zero data leakage into historical memory.
  3. **Empirical Evidence Heatmap:**
     - 2D matrix of Domain (Rows) $\times$ Complexity (Columns).
     - Cells display sample count ($N_{\text{runs}}$) and mean quality score.
  4. **Three-Repetition Barrier Status Grid:**
     - Table tracking repetition completion ($r_1, r_2, r_3$) per calibration task.
     - Highlights finalized vs pending cells.

---

### Page 10: System Status, Diagnostics & Reliability (`/system`)
- **Primary Objective:** Provide infrastructure diagnostics, local LLM status, database health, and failure telemetry.
- **Required Sections & Diagnostics:**
  1. **Infrastructure Service Health Cards:**
     - FastAPI Backend: Status, Environment, Version (`GET /health`).
     - PostgreSQL Cluster: Connected, Port 5433, Version (`GET /health/database`).
     - Local Ollama Runner: Process status, endpoint (`http://127.0.0.1:11434`), loaded model tag (`qwen2.5:7b`).
  2. **Reliability & Failure Telemetry:**
     - Retry frequency and recovery success rate.
     - Incomplete token telemetry incidence counter.
     - Quarantine log: shows any runs rejected by Gate 7 or Repetition Overflow.
  3. **Configuration & Safety Boundary Summary:**
     - Read-only display of environment settings, test database isolation confirmation, and frozen document integrity.

---

## 5. User Journey & Navigation Architecture (Part 6)

The primary user workflow follows a clean 7-step interactive lifecycle:

```mermaid
sequenceDiagram
    autonumber
    actor Researcher as User / Researcher
    participant UI as Frontend (React UI)
    participant API as FastAPI Backend
    participant Core as Orchestration & LLM
    participant DB as PostgreSQL 17

    Researcher->>UI: 1. Opens Dashboard / Task Studio
    UI->>API: 2. Queries System Health & Task Catalog
    API-->>UI: Returns Catalog (60 tasks) & Health
    Researcher->>UI: 3. Selects Task & Condition (e.g., Task 004, Group C, Rep 1)
    Researcher->>UI: 4. Clicks "Execute Task"
    UI->>API: 5. POST /api/tasks/execute
    API->>Core: Invokes TaskAnalyzer, Selector & DynamicWorkflow
    Core->>Core: Executes Agents with Retry Recovery
    Core->>Core: Synthesizes M-03 & 4D Rubric
    Core->>DB: Persists Run, Records, and Barrier Feedback
    API-->>UI: 6. Returns Synchronous TaskExecutionResponse
    UI->>Researcher: 7. Transitions to Results & Evaluation Inspector
```

### Global Navigation Hierarchy
- **Top Navigation Bar:** AETHER Logo, Active Environment Badge (`DEVELOPMENT / ISOLATED`), Local Model Pill (`qwen2.5:7b @ Ollama`), Database Ping Indicator, and Quick "New Run" Button.
- **Sidebar Navigation:**
  - `Dashboard` (Icon: LayoutDashboard)
  - `Task Studio` (Icon: PlayCircle)
  - `Orchestration` (Icon: GitFork)
  - `Live Monitor` (Icon: Activity)
  - `Collaboration` (Icon: Network)
  - `Adaptive Intelligence` (Icon: BrainCircuit)
  - `Evaluation & Metrics` (Icon: ShieldCheck)
  - `Deliverables & Reports` (Icon: FileText)
  - `Historical Analytics` (Icon: LineChart)
  - `System Diagnostics` (Icon: Server)

---

## 6. Visualization & UX Design Specifications (Part 7)

Research transparency and empirical rigor take precedence over purely decorative UI elements:

| Visualization Component | Question Answered | Data Required | Recommended Technology | Empty / Error State Handling |
|:---|:---|:---|:---|:---|
| **Dynamic Topology Flow** | Which agents were selected and in what sequential order? | `selected_topology: List[str]` | SVG / Tailwind Node-Link Flexbox | Renders empty dashed boxes if topology is not yet resolved. |
| **Agent Collaboration DAG** | How did agents transfer state and were any handoffs excluded? | `collaboration_traces: List[CollaborationTrace]` | Custom SVG / React Flow | Shows single disconnected node if pipeline terminated early. |
| **4D Qualitative Rubric Radar** | How does deliverable quality distribute across correctness, completeness, coherence, and relevance? | `rubric_scores: Dict[str, float]` (anchored to 0.25 steps) | Recharts `RadarChart` | Renders zero-area polygon with warning if evaluation failed. |
| **Bayesian Posterior Density Curves** | What is the model's posterior belief and uncertainty regarding candidate quality? | $\alpha, \beta$ parameters from `posterior_parameters` | Recharts `AreaChart` (calculated density points) | Displays flat uniform prior curve if arm is unobserved ($N=0$). |
| **PFCU Thompson Draws Bar Chart** | Why was the winning topology selected over competing candidates? | `sampled_utilities: Dict[str, float]` | Recharts `BarChart` | Displays "Cold-Start Active: Delegated to Heuristic" callout. |
| **Execution Waterfall Gantt** | Where was latency concentrated across the pipeline? | `node_traces: List[NodeTrace]` (started_at, latency_ms) | Recharts Horizontal Stacked `BarChart` | Displays single elapsed bar if intermediate nodes failed. |
| **Token Measurement Waterfall** | How many prompt vs completion tokens were consumed, and were any missing? | `prompt_tokens`, `completion_tokens`, `status` | Recharts `BarChart` with status pattern fill | Displays diagonal hatching with "UNMEASURED" badge if tokens missing. |
| **Prequential Snapshot Timeline** | How did evidence accumulate from $S_0$ to $S_{40}$? | Historical snapshots list by task watermark index | Recharts `LineChart` + Step markers | Displays baseline horizontal line if no calibration tasks run. |

---

## 7. Next Steps & Phase 8 Alignment

1. **Review and approve Document 63:** [`docs/63_FRONTEND_BACKEND_API_AND_DATA_MAPPING.md`](file:///d:/AETHER/docs/63_FRONTEND_BACKEND_API_AND_DATA_MAPPING.md) detailing exact REST contracts and database entity mappings.
2. **Review and approve Document 64:** [`docs/64_PHASE_8_FRONTEND_IMPLEMENTATION_ROADMAP.md`](file:///d:/AETHER/docs/64_PHASE_8_FRONTEND_IMPLEMENTATION_ROADMAP.md) detailing the phased implementation milestones.
3. **Await explicit project-owner authorization** before initializing the frontend project or creating code.

