# Contributing

## Local setup

Read [docs/SETUP.md](docs/SETUP.md) and use the explicit local demo flag for offline UI work. Never add real API keys, passwords, private contract documents or `.env` files.

## Changes

- Keep ownership checks in Supabase RLS and use the caller's verified token for database access.
- Do not add a service-role key to frontend or backend configuration.
- Keep contract text untrusted in prompts and preserve evidence references.
- Never convert missing evidence or ambiguous clauses into compliance.
- Keep accepted review decisions separate from generated suggestions.
- Add focused tests for behavior and document actual debugging in `docs/DEBUGGING.md`.
- Do not include an assignment answer key in source code, prompts, fixtures or tests.

## Validation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Set-Location frontend
npm.cmd run build
```

Run both before submitting a change and report external checks that could not be performed.
