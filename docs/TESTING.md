# Testing

## Local commands

Windows PowerShell from the project directory:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Set-Location frontend
npm.cmd run build
```

The Python command runs the backend suite. `Set-Location frontend` changes to the frontend directory. `npm.cmd run build` runs TypeScript project checks and creates the Vite production build.

macOS/Linux:

```bash
python -m pytest -q
cd frontend
npm run build
```

## Covered behavior

- LangGraph node order and separated clause, compliance and redline calls
- Deterministic Net/payment/notice checks and the liability ambiguity
- Exact evidence verification; unverified evidence does not produce a redline
- Missing clauses and confidence-driven human-review routing
- Demo mode labeling and API availability
- Authentication required outside demo mode
- TXT and invalid file upload handling; scanned PDF OCR error
- DOCX export preserves unchanged clauses and applies only explicitly supplied edits
- Missing-table PostgREST errors direct setup toward the Supabase migration

## Latest run

The local Python suite passed **14 tests**. The frontend `npm.cmd run build` passed TypeScript and the Vite production build. Vite reported that the 559.18 kB main JavaScript chunk exceeds its 500 kB advisory threshold; this is a build warning, not a failure. The chart is emitted separately. A live Gemini smoke test on synthetic contract text completed all six LangGraph stages and returned structured findings. The local demo API and browser flow were exercised: sample load, demo analysis, review workspace and playbook rendering. DOCX export is covered by the API test; browser-triggered download was not verified.

## Not verified

- Gemini quality across representative agreements, quota handling and timeout behavior; only a single synthetic smoke test was run.
- Supabase signup/email verification, JWT expiry, live migration execution, PostgreSQL policy enforcement and cross-user isolation; no live migration or authenticated test users were available.
- Vercel/Render deployment and production CORS.
- The official assignment sample contract; it was not present in the workspace.

Do not treat mock-model tests as proof of live Gemini behavior. Tests using `FixtureModel` are deterministic workflow tests and are not represented as Gemini-generated output.
