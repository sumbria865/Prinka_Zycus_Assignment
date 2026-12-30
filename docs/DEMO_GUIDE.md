# Demo guide

## Start the local demo

Follow [Setup](SETUP.md) and set `APP_DEMO_MODE=true` in `backend/.env` and `VITE_DEMO_MODE=true` in `frontend/.env`. The UI shows a **DEMO DATA** label. This mode uses deterministic Python checks and does not call Gemini or save to Supabase.

## Walkthrough

1. Open the dashboard and note that counts start at zero and are calculated from browser-stored demo reviews.
2. Choose **New review** and **Load local demo agreement**. This loads the existing `sample-data/demo.txt`; it is not the missing official Track B contract.
3. Choose **Analyze contract**. The result states that AI agent stages were not run in demo mode.
4. Review the split document/findings panel. Select a clause or use the finding navigation and filters.
5. Edit a suggested replacement and add a reviewer note where required, then accept, reject or escalate. Demo decisions remain in this browser.
6. Export a reviewed DOCX; unresolved findings trigger a confirmation and remain unchanged.
7. Export the text review report and inspect the playbook page.

## Live AI demo

Use live mode only after configuring Supabase and a newly rotated Gemini key. In live mode the backend reports each LangGraph stage and persists the analysis under the authenticated user. Never label local demo output as Gemini analysis.
