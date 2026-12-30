# Deployment preparation

No deployment has been performed and no live URL is available.

## Vercel frontend

1. Import the project into Vercel and set the project root to `frontend`.
2. Use `npm run build` as the build command and `dist` as the output directory.
3. Set `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_URL` (the deployed Render API URL), and `VITE_DEMO_MODE=false`.
4. Add the deployed frontend URL to Supabase Auth's allowed redirect URLs.
5. Confirm SPA deep links are served from `index.html`; Vite's normal static build requires a Vercel rewrite for unmatched paths if client routing is introduced.

## Render backend

1. Create a Python web service from the repository root.
2. Use the build command `pip install -r requirements.txt`.
3. Use the start command `uvicorn app:app --host 0.0.0.0 --port $PORT`.
4. Set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `APP_DEMO_MODE=false`, and `ALLOWED_ORIGINS` to the exact Vercel origin.
5. Apply the SQL migration through Supabase SQL Editor before enabling authenticated workflows.
6. Check `/api/health` and `/docs`; confirm no privileged credentials are exposed in frontend assets.

The Gemini key must remain a Render backend secret. The Supabase publishable key is public; do not use or expose a service-role key. Render free instances may cold-start, so configure frontend request handling for delayed API availability. Use HTTPS in production.

## Deployment checks

- Test a verified Supabase session against `/api/me`.
- Confirm RLS by attempting to access a second user's contract from a separate account.
- Confirm accepted edits, unresolved warnings and review report contents.
- Verify CORS accepts only the deployed frontend origin.
- Check Render logs for failures without logging contract contents or credentials.
