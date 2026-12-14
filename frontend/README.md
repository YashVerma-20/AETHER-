# AETHER frontend

Research workstation UI for **AETHER — Adaptive Evaluation and Teaming through Historical Evidence and Reasoning**.

> **Verification status: UNVERIFIED.**
> This project was written without network access. Dependencies were never installed,
> and `npm run typecheck`, `npm run lint` and `npm run build` have **never been run**.
> There is no `package-lock.json`; it will be created by your first `npm install`.
> Expect a small number of type or lint errors on the first run. See ANTIGRAVITY_HANDOFF.md.

## Stack
React 18.3 · Vite 5 · TypeScript 5.6 (strict) · Tailwind CSS 3.4 · Framer Motion 11 · Recharts 2.13 · TanStack Query 5 · Zustand 4 · Lucide React · React Router 6. Exact versions are pinned in `package.json`.

## Getting started
```bash
cp .env.example .env          # set VITE_API_BASE_URL to your FastAPI backend
npm install                   # creates package-lock.json
npm run dev                   # http://localhost:5173
```
Other scripts: `npm run typecheck`, `npm run lint`, `npm run build`, `npm run preview`.

The backend must allow CORS from the dev origin (for FastAPI: `CORSMiddleware` with `http://localhost:5173`).

## Data honesty
- Only three endpoints are confirmed: `GET /health`, `GET /health/database`, `POST /api/tasks/execute`.
- All other screens need endpoints that do not exist yet (listed in `src/api/endpoints.ts`).
- With `VITE_USE_DEMO_DATA=true`, those screens show placeholder data from `src/mocks/demoData.ts`. Every such panel carries a **Demo data** badge, and every demo ID starts with `DEMO-`.
- With `VITE_USE_DEMO_DATA=false`, they show an "endpoint unavailable" state instead.
- Health checks are never mocked. Missing measurements render as "Not measured", never zero.
- Execution is synchronous today, so no live agent progress is simulated.

## Routes
| Section | Page | Route |
|---|---|---|
| Overview | Dashboard | `/dashboard` |
| Execution | Task studio | `/tasks/studio` |
| | Task catalog | `/tasks/catalog` |
| | Execution monitor | `/execution/:runId?` |
| | Collaboration topology | `/topology/:runId?` |
| Intelligence | Adaptive intelligence | `/adaptive` |
| | Historical performance | `/history` |
| Evaluation | Evaluation center | `/evaluation/:runId?` |
| | Execution reports | `/reports/:runId?` |
| System | System diagnostics | `/system` |

## Structure
```
src/
  animations/   motion tokens and variants
  api/          fetch client, endpoint registry
  assets/       brand mark
  components/   ui/ (design system), charts/, agents/, report/
  config/       environment
  hooks/        TanStack Query hooks
  layouts/      app shell, sidebar, top bar, navigation
  mocks/        DEMO data (isolated)
  pages/        the ten views + 404
  services/     data source selection, payload normalisation
  store/        Zustand stores (UI, session runs, task draft)
  styles/       Tailwind layers and CSS tokens
  types/        domain model
  utils/        formatting, export, statistics
docs/           design system, animation, API, handoff guides
```

## Documentation
- [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md)
- [docs/ANIMATION_GUIDE.md](docs/ANIMATION_GUIDE.md)
- [docs/API_INTEGRATION_GUIDE.md](docs/API_INTEGRATION_GUIDE.md)
- [docs/ANTIGRAVITY_HANDOFF.md](docs/ANTIGRAVITY_HANDOFF.md)
