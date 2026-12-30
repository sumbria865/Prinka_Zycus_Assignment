# Deployment

## Live URLs

- Frontend: <https://prinka-zycus-assignment.vercel.app>
- Backend: <https://clauseguard-ai-backend-95tw.onrender.com>

## Vercel frontend

Set the project root to `frontend`, build command to `npm run build`, and output directory to `dist`. Set these Vercel environment variables for Production (and Preview if used):

```text
VITE_SUPABASE_URL=https://your-project.supabase.co
VITE_SUPABASE_ANON_KEY=your-supabase-publishable-key
VITE_API_URL=https://clauseguard-ai-backend-95tw.onrender.com
VITE_DEMO_MODE=false
VITE_AUTH_REDIRECT_URL=https://prinka-zycus-assignment.vercel.app
```

`VITE_API_URL` is compiled into the frontend at build time. Redeploy after changing it. Never set it to localhost in Vercel and never put Gemini or Supabase service-role credentials in frontend variables.

## Render backend

Use the repository root, build command `pip install -r requirements.txt`, and start command `uvicorn app:app --host 0.0.0.0 --port $PORT`. Configure:

```text
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-supabase-publishable-key
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-2.5-flash
APP_DEMO_MODE=false
ALLOWED_ORIGINS=https://prinka-zycus-assignment.vercel.app,http://localhost:5173,http://127.0.0.1:5173
```

`ALLOWED_ORIGINS` is comma-separated. The production Vercel origin and both local development origins are already allowlisted by default; this variable can add more exact origins. Wildcard origins are rejected because credentials are enabled. Save the Render environment and wait for the service to redeploy.

Apply the SQL migration through Supabase SQL Editor before authenticated workflows. Set Supabase Auth's Site URL to `https://prinka-zycus-assignment.vercel.app` and add `https://prinka-zycus-assignment.vercel.app/**` to its allowed redirect URLs. Keep the Gemini key on Render only.

The Supabase publishable key is public; do not use or expose a service-role key. Render free instances may cold-start, so configure frontend request handling for delayed API availability. Use HTTPS in production.

## Deployment checks

- Confirm `https://clauseguard-ai-backend-95tw.onrender.com/api/health` returns `status: ok`.
- Check the preflight from Windows PowerShell:

  ```powershell
  curl.exe -i -X OPTIONS "https://clauseguard-ai-backend-95tw.onrender.com/api/contracts" `
    -H "Origin: https://prinka-zycus-assignment.vercel.app" `
    -H "Access-Control-Request-Method: GET" `
    -H "Access-Control-Request-Headers: authorization,content-type"
  ```

  Expect HTTP 200 and `access-control-allow-origin: https://prinka-zycus-assignment.vercel.app`. A 400 `Disallowed CORS origin` means the deployed backend has not loaded the expected CORS configuration.
- Test a verified Supabase session against `/api/me`.
- Confirm RLS by attempting to access a second user's contract from a separate account.
- Confirm accepted edits, unresolved warnings and review report contents.
- Check Render logs for failures without logging contract contents or credentials.
