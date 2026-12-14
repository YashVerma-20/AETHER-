# Handoff: integrating into the AETHER repository

## What you are receiving
A complete but **unverified** frontend: ten pages, the design system, Framer Motion animations, an API layer with isolated demo data, and docs. It was written without network access:
- no `npm install` was run, so **no package-lock.json** exists;
- **typecheck, lint and build have never been run**;
- the backend was **never inspected**; request/response mappings are educated guesses.

Do not report this as working until the steps below pass.

## Project safety (from the AETHER brief)
Do not modify frozen research documents 12–18, Phase 5/6 methodology, benchmark definitions or historical feedback rules. Do not create an execution manifest, run controlled experiments, seed or migrate the database, expose credentials, commit/push, or modify backend business logic without explicit approval.

## Steps
1. **Place the project.** Copy the folder into the repo as `frontend/` (or the agreed path). Preserve existing modified and untracked files; no destructive Git commands.
2. **Install.** `cd frontend && npm install`. If a pinned version fails to resolve, bump to the nearest compatible patch and record it.
3. **Typecheck.** `npm run typecheck`. Likely hotspots, because they depend on library typings:
   - Recharts prop typings: `LabelList formatter`, `Tooltip labelFormatter`, `Scatter shape` (in `components/charts/`).
   - Framer Motion prop spreads in `Button.tsx` and `Surface.tsx` (`HTMLMotionProps`).
   - Discriminated-union narrowing on `useMutation` results in `TaskStudioPage.tsx`.
4. **Lint.** `npm run lint`. Expect possible `react-refresh/only-export-components` warnings; these are warnings, not errors.
5. **Build.** `npm run build`, then `npm run preview` and open every route.
6. **Inspect the backend.** Read the FastAPI routes, Pydantic schemas, SQLAlchemy models and a real `POST /api/tasks/execute` response.
   - Fix the request body in `services/aether.ts → execute()`.
   - Replace the tolerant mapping in `services/normalize.ts` with exact field mappings.
7. **CORS.** Configure FastAPI CORS for the dev origin, or add a Vite proxy.
8. **Endpoints.** For each required endpoint in `src/api/endpoints.ts`, either confirm it exists (set `exists: true`) or document it as a backend dependency. Do not create backend endpoints without approval.
9. **Demo data.** Run once with `VITE_USE_DEMO_DATA=false` to confirm every unavailable screen shows the "endpoint unavailable" state, not fake data.

## Verification checklist
- [ ] `npm install` succeeds; lockfile created
- [ ] `npm run typecheck` passes
- [ ] `npm run lint` passes (no errors)
- [ ] `npm run build` succeeds
- [ ] All ten routes render, including `:runId` variants and the 404
- [ ] Sidebar collapse, collapsed tooltips, mobile nav, drawers, modal, tabs and filters work
- [ ] Reduced-motion setting removes pulses and slides
- [ ] Health checks reflect the real backend (stop the backend: the badge changes to offline)
- [ ] A real execution maps correctly, or shows raw JSON if not
- [ ] No demo value appears without a Demo badge; no `DEMO-` ID appears with demo mode off
- [ ] Held-out data is never shown as contributing to learning
- [ ] Layout checked at 375, 768, 1024 and 1440 px

## Known limitations
- Markdown rendering is a small built-in renderer (headings, lists, bold, inline and fenced code, quotes), not full CommonMark.
- No streaming; the monitor shows recorded state only.
- Session runs live in memory (Zustand) and disappear on reload until `GET /api/runs` exists.
- The catalog's held-out restriction is informational; enforcement must stay in the backend.
- No automated tests are included.
