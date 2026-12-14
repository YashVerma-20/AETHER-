# AETHER

**Adaptive Evaluation and Teaming through Historical Evidence and Reasoning**

*Adaptive Multi-Agent Intelligence: A Performance-Aware Framework for Dynamic Agent Collaboration and Evaluation.*

AETHER is a local-first multi-agent orchestration, adaptive team selection, evaluation, and observability workstation built on **LangGraph**, **FastAPI**, **PostgreSQL**, **Ollama (`qwen2.5:7b`)**, and **React / Vite / TypeScript**.

![AETHER Final Answer Delivery](docs/screenshots/phase_8_4_1_03_final_answer_displayed.png)

---

## Core Architecture & Research Design

AETHER executes structured multi-agent workflows across four specialized agent roles (**Researcher → Analyst → Writer → Reviewer**) and compares team-selection policies under controlled conditions while supporting ad-hoc **CUSTOM** task execution:

| Condition | Selection Policy | Purpose |
|---|---|---|
| **Group A** | Fixed 4-agent baseline | Executes the fixed full pipeline (`Researcher → Analyst → Writer → Reviewer`) as the control baseline. |
| **Group B** | Deterministic heuristic selector | History-independent routing using task category, complexity, operational budgets, and deterministic constraints. |
| **Group C** | Bayesian adaptive selector | History-informed dynamic topology selection using Thompson Sampling, empirical Bayes shrinkage, Pareto utility normalization, and calibration/held-out isolation. |
| **CUSTOM** | Interactive Task Studio runs | Ad-hoc user prompts and demo tasks executed independently of controlled benchmark batches. |

### Key Capabilities
- **Dynamic LangGraph Orchestration**: Variable multi-agent topologies with schema-validated inter-agent handoffs (`backend/agents/communication.py`), bounded retry/failure classification (`backend/agents/recovery.py`), and per-field token completeness accounting (`COMPLETE`, `PARTIAL`, `UNMEASURED`).
- **Evaluation & Metrics Engine**: Deterministic constraint checking (`C_rules`), 4-dimensional rubric scoring (Correctness, Completeness, Coherence, Relevance), composite performance utility, and closed-loop prequential historical feedback integration with a strict 3-repetition barrier.
- **Real-Time SSE Execution Monitor**: Live Server-Sent Events streaming (`GET /api/executions/{run_id}/events`), active node tracking, progressive token/latency counters, collaboration handoff traces, and prominent **Final Answer** delivery backed by PostgreSQL persistence.
- **Zero Paid External APIs**: Runs 100% locally via Ollama (`qwen2.5:7b`, `Q4_K_M`, context window `4096`, temperature `0.2`).

---

## Technology Stack

### Backend
- **Framework**: FastAPI `0.162.0`, Uvicorn `0.54.0`, Pydantic `2.14.2`, Pydantic Settings `2.16.2`
- **Orchestration**: LangGraph `1.2.19`, LangChain Core `1.7.3`
- **Database & Migrations**: PostgreSQL 17 (dedicated local cluster on port `5433`), SQLAlchemy `2.1.6`, Alembic `1.20.1`, Psycopg `3.3.6`
- **Adaptive Routing & Scientific Computing**: NumPy `2.2.4`
- **Local LLM Inference**: Ollama (`qwen2.5:7b`) via `httpx`
- **Testing**: `pytest 9.2.0`, `pytest-asyncio 1.4.1`

### Frontend
- **Core**: React `18.3.1`, TypeScript `5.6.2`, Vite `5.4.8`
- **Styling & Animation**: Tailwind CSS `3.4.13`, Framer Motion `11.11.1`, Lucide React `0.453.0`
- **State, Data & Charts**: TanStack Query `5.59.0`, Zustand `4.5.5`, Recharts `2.13.0`, React Router `6.26.2`

---

## Repository Structure

```text
AETHER/
├── backend/
│   ├── agents/           # Baseline & dynamic LangGraph pipelines, prompts, handoffs, recovery, Ollama client
│   ├── alembic/          # Database schema migrations (revision c4d8f3b20004 head)
│   ├── evaluation/       # Constraints, rubric evaluation, aggregation, historical worker & feedback gates
│   ├── routes/           # FastAPI endpoints (tasks, benchmark, runs, events/SSE, batches, metrics, history, system, health)
│   ├── routing/          # Agent capability registry, task analyzer, Group B heuristic & Group C Bayesian selectors
│   ├── tests/            # Unit, persistence, routing, orchestration, SSE, and recovery test suites
│   ├── config.py         # Pydantic settings (.env)
│   ├── database.py       # SQLAlchemy engine & session management
│   ├── execution_registry.py # Thread-safe in-memory SSE event & live run snapshot registry
│   ├── main.py           # FastAPI application entrypoint
│   └── models.py         # ORM models
├── frontend/
│   ├── docs/             # Design system, animation, API integration, and handoff guides
│   └── src/              # 10-view React workstation (Dashboard, Task Studio, Catalog, Monitor, Topology, Adaptive, History, Evaluation, Reports, System)
├── metadata/             # 60-task benchmark catalog (benchmark_catalog_v1.0.json), quality audit & human review templates
├── scripts/              # Catalog builders/validators, DB credential utilities, and CDP browser verification scripts
├── docs/                 # Research specs, architectural audits, phase reports (00–75), screenshots, and logs
├── AGENTS.md             # Workspace instructions and research integrity constraints
├── INSTALLATION.md       # Python environment setup notes
├── alembic.ini           # Alembic configuration
└── requirements.txt      # Pinned Python dependencies
```

---

## Getting Started

### Prerequisites
- **Python 3.11+** (verified on Python `3.13.1`)
- **Node.js >= 18.18** and `npm`
- **PostgreSQL 17** configured for local cluster access on port `5433`
- **Ollama** installed locally with `qwen2.5:7b` pulled:
  ```powershell
  ollama pull qwen2.5:7b
  ```

### 1. Backend Setup
From the repository root:

```powershell
# Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install Python dependencies
python -m pip install -r requirements.txt

# Configure environment variables (edit DB credentials in .env)
Copy-Item .env.example .env
```

Ensure your local PostgreSQL 17 cluster is running on port `5433` with `aether_db` and `aether_test_db` created, then apply migrations:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Start the FastAPI backend server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend Setup
In a second terminal:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.

---

## Key API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Backend liveness probe |
| `GET` | `/health/database` | PostgreSQL connectivity and version check |
| `POST` | `/api/tasks/execute` | Submit sync or async (`async_mode: true`) task execution |
| `GET` | `/api/executions/{run_id}/events` | Subscribe to live SSE agent, handoff, and terminal events |
| `GET` | `/api/executions/{run_id}/status` | Snapshot of active in-memory or persisted execution status |
| `GET` | `/api/runs` & `/api/runs/{run_id}` | List or retrieve run details, traces, and final deliverable |
| `GET` | `/api/runs/{run_id}/traces` | Retrieve per-agent execution traces |
| `GET` | `/api/runs/{run_id}/evaluation` | Retrieve deterministic & rubric evaluation breakdown |
| `GET` | `/api/benchmark/catalog` & `/api/tasks` | Retrieve the 60-task benchmark catalog and task metadata |
| `GET` | `/api/batches` & `/api/batches/{batch_id}` | Inspect controlled experiment batches |
| `GET` | `/api/dashboard/summary` & `/api/metrics/conditions` | Aggregate telemetry and condition comparisons |
| `GET` | `/api/history/overview` & `/api/adaptive/overview` | Historical evidence and Group C posterior summaries |
| `GET` | `/api/system/models` & `/api/system/logs` | Local model availability and diagnostic logs |

---

## Frontend Views

| Section | View | Route |
|---|---|---|
| Overview | Dashboard | `/dashboard` |
| Execution | Task Studio | `/tasks/studio` |
| Execution | Task Catalog | `/tasks/catalog` |
| Execution | Execution Monitor | `/execution/:runId?` |
| Execution | Collaboration Topology | `/topology/:runId?` |
| Intelligence | Adaptive Intelligence | `/adaptive` |
| Intelligence | Historical Performance | `/history` |
| Evaluation | Evaluation Center | `/evaluation/:runId?` |
| Evaluation | Execution Reports | `/reports/:runId?` |
| System | System Diagnostics | `/system` |

![AETHER Dashboard](docs/screenshots/dashboard.png)

---

## Running Tests & Checks

### Backend Tests
```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/ -v
```

### Frontend Typecheck, Lint & Production Build
```powershell
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend run build
```

---

## Documentation & Project Governance

- Workspace constraints and non-negotiable research controls are defined in [`AGENTS.md`](AGENTS.md) and `.agents/rules/`.
- Detailed phase specifications, audits, and completion reports are indexed under [`docs/`](docs/) (`00_PROJECT_MASTER_REFERENCE.md` through `75_PHASE_8_4_1_3_EXECUTION_FAILURE_ROOT_CAUSE_AND_RECOVERY.md`).
- Current milestone status is tracked in [`docs/logs/PHASE_PROGRESS.md`](docs/logs/PHASE_PROGRESS.md) and [`docs/logs/CHANGELOG.md`](docs/logs/CHANGELOG.md).
