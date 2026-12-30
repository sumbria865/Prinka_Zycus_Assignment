# Setup

## Requirements

- Python 3.12 or newer supported by the installed dependencies
- Node.js 20.19+ or 22.12+
- PowerShell on Windows; a terminal on macOS/Linux
- For live mode only: a Supabase project and a newly rotated Gemini API key

The repository currently has a virtual environment at `.venv`. Re-create it only if needed.

## Local demo mode

Demo mode runs deterministic rule checks only. It does not call Gemini, use Supabase, or store review data on the server. Reviews are saved in this browser's local storage and are clearly marked as demo data.

### Windows PowerShell

Open two PowerShell terminals in the project folder:

```powershell
cd C:\path\to\clauseguard-ai
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
```

The first command changes to the project folder. The second creates an isolated Python environment. The third installs backend packages. The fourth creates a local backend configuration file from the safe template only if one does not already exist, so it will not overwrite configured credentials.

In the backend terminal, edit `backend\.env` and set `APP_DEMO_MODE=true`, then run:

```powershell
.\.\.venv\Scripts\python.exe -m uvicorn app:app --reload --host 127.0.0.1 --port 8001
```

This starts the API with automatic reload on file changes. Port 8001 is used because port 8000 is already occupied on this machine. Open another PowerShell terminal:

```powershell
cd C:\path\to\clauseguard-ai\frontend
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm.cmd install
npm.cmd run dev
```

These commands enter the frontend folder, create its local environment file only if one does not already exist, install JavaScript packages, and start Vite. Open the URL printed by Vite, usually `http://localhost:5173`.

Use `npm.cmd` if PowerShell blocks `npm.ps1` due to the execution policy; do not lower the machine-wide policy just to run npm.

### macOS/Linux

From the project directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp backend/.env.example backend/.env
```

Set `APP_DEMO_MODE=true` in `backend/.env`, then run:

```bash
python -m uvicorn app:app --reload --host 127.0.0.1 --port 8001
```

In a second terminal:

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open the Vite URL shown in the terminal.

## Live Supabase and Gemini mode

1. In Supabase, create a project and copy its project URL and publishable key from **Project Settings → API**.
2. In Google AI Studio, create a **new Gemini API key**. Rotate the key pasted into chat before using the integration.
3. Copy `backend/.env.example` to `backend/.env` and set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `GEMINI_API_KEY`, `GEMINI_MODEL`, and `APP_DEMO_MODE=false`.
4. Copy `frontend/.env.example` to `frontend/.env`; set the same Supabase project URL and publishable key in `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`, set `VITE_DEMO_MODE=false`, `VITE_API_URL=http://127.0.0.1:8001`, and `VITE_AUTH_REDIRECT_URL=http://localhost:5173`.
5. In Supabase SQL Editor, run `supabase/migrations/202612300001_initial.sql`.
6. In Supabase Authentication → URL Configuration, set the local Site URL to `http://localhost:5173` and add `http://localhost:5173/**` to the allowed redirect URLs.
7. Restart both development servers after editing environment files.

The backend accepts only a publishable/anon key and user access token for RLS-scoped API access. **Do not place a service-role key, direct database password or Gemini key in the frontend.** The app does not need the database connection string.

To apply the migration with local `psql` instead of the Dashboard SQL Editor, add a private `SUPABASE_DB_URL` connection URI to `backend/.env`. Use it only for the migration; never commit it or paste it into chat. The runtime API does not use this variable.

## Checks

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Set-Location frontend
npm.cmd run build
```

The first command runs backend tests. The second changes into the frontend folder; the third runs TypeScript checks and creates the production build.

## Troubleshooting

- If `python` opens the Store, use `py -3.12` to create the venv and call `.\.venv\Scripts\python.exe` directly.
- If `Activate.ps1` is missing, verify that `.venv` was created in the project folder. Activation is optional; the commands above use the venv executable directly.
- If a local port is in use, choose a free backend port and update `ALLOWED_ORIGINS` and `VITE_API_URL` to match.
- If browser requests fail CORS, add the exact frontend origin (scheme, host and port) to backend `ALLOWED_ORIGINS`.
- If live analysis returns 503, verify `GEMINI_API_KEY` exists in `backend/.env` and restart FastAPI.
- If an email verification link is expired or redirects to the wrong local port, configure the local Site URL and allowed redirect URL above, then request a new email link. A phone cannot reach `localhost`; phone sign-in requires a deployed HTTPS frontend URL.

See [DEBUGGING.md](DEBUGGING.md) for observed errors and their verified fixes.
