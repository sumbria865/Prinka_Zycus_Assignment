# Architecture

## Overview

The Vite frontend talks to FastAPI. Supabase Auth owns identity, and the backend validates each bearer token through Supabase Auth before deriving a user ID. Database requests use that user's token and the Supabase publishable key, so Row Level Security remains active; the backend never uses a service-role key.

```mermaid
flowchart LR
  Browser[React + Vite] -->|Supabase Auth session| Auth[Supabase Auth]
  Browser -->|Bearer token| API[FastAPI]
  API -->|Validate token| Auth
  API -->|User token + publishable key| DB[Postgres + RLS]
  API --> Parse[PyMuPDF / python-docx / TXT]
  API --> Graph[LangGraph]
  Graph --> Extract[Clause extraction agent]
  Graph --> Rules[Playbook lookup]
  Graph --> Analyze[Compliance analysis agent]
  Graph --> Redline[Redline generation agent]
  Graph --> Validate[Evidence and threshold validation]
  Extract --> Gemini[Google Gemini]
  Analyze --> Gemini
  Redline --> Gemini
```

## Analysis flow

1. The parser normalizes document paragraphs and assigns stable clause IDs.
2. The clause extraction agent classifies clauses using structured Pydantic output.
3. The playbook node loads the configured rule set. In authenticated mode, rules come from the RLS-visible Supabase playbook; demo mode uses the included seven-rule fixture.
4. The compliance agent returns status, exact source evidence and explanation.
5. Redline generation only receives a verified violation with evidence that matches its clause.
6. Validation checks references, quoted evidence, deterministic numeric terms and replacement language. A failed check or ambiguity forces human review.
7. Findings and the playbook version are saved with the contract. Reviewer decisions are separate records.
8. Contract export reads saved decisions and applies accepted edits only.

Uploaded contract text is included as quoted data and explicitly treated as untrusted input. The system instructs models to ignore embedded instructions. This is a defense-in-depth measure, not a guarantee against every prompt-injection technique.

## Authentication and data boundaries

- Frontend registration, sign-in, session refresh and password recovery use `@supabase/supabase-js`.
- FastAPI calls Supabase Auth `/auth/v1/user`; it does not trust a submitted user ID.
- PostgREST calls carry the verified user's bearer token. No privileged service credential is present.
- RLS scopes profiles, contracts, analyses, clauses, findings, decisions, rules and audit rows.
- Demo mode is separate from signed-in data and is stored only in browser local storage.

## Storage model

The migration creates profiles, playbooks, rules, contracts, analysis runs, clauses, findings, review decisions and audit logs. Child rows include `user_id` and have both foreign-key and RLS ownership checks. See [the SQL migration](../supabase/migrations/202612300001_initial.sql).

## Local modes

- **Local demo:** deterministic rules only; no Gemini or Supabase persistence. Demo UI is visibly labeled.
- **Live:** Supabase login and RLS-backed storage, plus a server-side Gemini key. Live external integrations require local credentials and have not yet been verified in this workspace.
