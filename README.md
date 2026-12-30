# ClauseGuard AI

ClauseGuard AI is a contract-review workspace for comparing agreement language with a configurable playbook. It highlights evidence-backed deviations, explains uncertainty, and leaves every proposed edit for a human decision. It is an educational prototype, **not legal advice** and not a Zycus product.

## Problem and solution

Contract reviewers need to find deviations without losing the source language or the reason behind a decision. ClauseGuard extracts text, classifies clauses, looks up playbook rules, evaluates findings, validates evidence and numerical thresholds, and routes unclear results to human review.

## Track and target users

The project is based on the Track B requirements provided in the attached build prompt. It is intended for legal and procurement teams reviewing vendor agreements. The official private assignment folder and vendor contract were not present in the workspace; the available `sample-data/demo.txt` is used as the local example and is not represented as the official Track B sample.

## Features

- PDF, DOCX and UTF-8 TXT extraction, plus pasted text
- Multi-stage LangGraph analysis with separately recorded stage results
- Configurable playbook rules, deterministic numerical checks and evidence validation
- Confidence heuristic and human-review routing for uncertain findings
- Split contract/findings workspace, review decisions and reviewer comments
- Supabase Auth and user-scoped PostgREST access protected by RLS
- DOCX export based only on saved accepted decisions; separate review report
- Explicit local demo mode that performs deterministic checks only and is labeled as demo data

## Technology

- React, Vite, TypeScript, Tailwind CSS and shadcn-style UI primitives
- Lucide React, Recharts and Supabase JavaScript client
- Python, FastAPI, Pydantic, LangGraph and Google Gemini
- Supabase Auth and PostgreSQL; PyMuPDF and python-docx
- Pytest and pytest-asyncio

## Agent workflow

```mermaid
flowchart LR
  A[Document parser] --> B[Clause extraction agent]
  B --> C[Playbook lookup]
  C --> D[Compliance analysis agent]
  D --> E{Verified deviation?}
  E -->|Yes| F[Redline generation agent]
  E -->|No| G[Evidence and threshold validation]
  F --> G
  G --> H[Human review routing]
  H --> I[Reviewer decision]
  I --> J[Approved-only export]
```

Uploaded contract content is untrusted data, never workflow instructions. The confidence number is a heuristic, not a calibrated probability. Risk severity is separate. No suggestion is applied to an export until a reviewer accepts it.

## User workflow

1. Register or sign in with Supabase Auth.
2. Upload a document or paste text.
3. Review the extracted clauses, actual stage results and playbook findings.
4. Inspect the quoted evidence, rule, explanation and suggested replacement.
5. Accept, reject, edit, or escalate a finding; add a comment when requested.
6. Export a revised DOCX with accepted edits and a separate review report.

## Repository structure

```text
app.py                         FastAPI routes and persistence orchestration
backend/                       Auth, PostgREST, playbook schemas and LangGraph workflow
frontend/                      React + Vite + TypeScript client
supabase/migrations/           PostgreSQL schema, triggers and RLS policies
tests/                         Backend and analysis tests
sample-data/demo.txt           Existing local demo contract text
docs/                          Setup, architecture, API, testing and deployment guides
```

## Quick start

See [docs/SETUP.md](docs/SETUP.md) for Windows PowerShell and macOS/Linux instructions.

For a clearly labeled local demo, configure `APP_DEMO_MODE=true` in `backend/.env` and `VITE_DEMO_MODE=true` in `frontend/.env`. The demo does not call Gemini or save data to Supabase; it stores the demo review in this browser only.

For live analysis and authenticated persistence, configure a newly rotated Gemini key and Supabase URL/publishable key in the appropriate local `.env` files, then apply the migration in `supabase/migrations/`. **Never put API keys, database passwords or service-role keys in frontend configuration.** Only the Supabase publishable key belongs in `frontend/.env`.

## Confidence and uncertainty

The workflow scores evidence verification, playbook-rule matching, deterministic numerical validation, replacement validation and ambiguity. Scores from 85 to 100 may be eligible for a suggestion; lower scores require review, and scores below 60 indicate insufficient confidence. Missing evidence, failed validation and rule conflicts override the score and require human review. The liability rule keeps the written 12-month maximum; the separate 12-month-minimum note is treated as a conflict, not silently adopted.

## Verification status

The frontend type-check and production build, Python compile check, dependency consistency check and backend test suite have been run locally. A live Gemini smoke test on synthetic contract text completed all workflow stages; local demo API and browser flows were also exercised. Supabase authentication/database isolation have **not** been verified against the live project because the migration and cross-user tests remain outstanding. See [docs/TESTING.md](docs/TESTING.md) and [docs/DEBUGGING.md](docs/DEBUGGING.md) for exact results and observed issues.

## API documentation

FastAPI exposes Swagger UI at `http://127.0.0.1:8001/docs` when the backend is running. Endpoint details are in [docs/API.md](docs/API.md).

## Security

- Backend validates the Supabase access token against Supabase Auth before deriving the user ID.
- Database calls use the user's token and publishable key so PostgreSQL RLS applies; there is no service-role key in the app.
- RLS policies scope contract and child records to `auth.uid()`.
- `.env`, frontend build output, installed packages and `private/` are excluded by `.gitignore`.
- Demo mode is a separate, explicitly labeled local-only path.


- Live Gemini and Supabase integration need configuration and external verification.
- No migration was executed against a live Supabase project; no cross-user database integration test has been performed.
- OCR is not supported; scanned PDFs return an explicit error.
- The official Track B reference/sample contract was not present, so the existing local demo file is used instead.
- Production hosting is deployed; verify CORS and authenticated data isolation using [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) before treating production as fully validated.
- DOCX export preserves clause text but not source formatting or tracked changes.
- Add browser-driven frontend tests, encrypted document storage, OCR, audit-log hardening and production monitoring before handling confidential agreements.

## Deployment

The deployed application is available at [ClauseGuard AI](https://prinka-zycus-assignment.vercel.app), with its API at <https://clauseguard-ai-backend-95tw.onrender.com>. Configure Vercel with `VITE_API_URL=https://clauseguard-ai-backend-95tw.onrender.com`, `VITE_DEMO_MODE=false`, and `VITE_AUTH_REDIRECT_URL=https://prinka-zycus-assignment.vercel.app`. Configure Render with `APP_DEMO_MODE=false` and `ALLOWED_ORIGINS=https://prinka-zycus-assignment.vercel.app,http://localhost:5173,http://127.0.0.1:5173`, plus the backend-only Supabase and Gemini settings. Changes to Vite variables require a Vercel rebuild. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for all settings and live verification steps.

The production CORS fix is not considered verified until the deployed backend preflight check returns HTTP 200 with the expected `Access-Control-Allow-Origin` header; the documented check must be run after redeploying.

## AI coding tools

Implementation used an AI coding assistant for scaffolding, code changes and test iteration. All checks listed in the verification report were run locally; external service behavior is not claimed without configuration and live verification.
