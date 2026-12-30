# ClauseGuard frontend

## Start locally on Windows

Keep the backend and frontend running in separate PowerShell terminals.

Backend terminal, from the project root:

```powershell
Set-Location C:\path\to\clauseguard-ai
.\.venv\Scripts\python.exe -m uvicorn app:app --reload --host 127.0.0.1 --port 8001
```

Frontend terminal:

```powershell
Set-Location C:\path\to\clauseguard-ai\frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

Open [http://localhost:5173](http://localhost:5173). The frontend's `.env` must point `VITE_API_URL` to `http://127.0.0.1:8001`; set `VITE_DEMO_MODE=false` to use Supabase sign-in and registration. Do not put Gemini or Supabase service-role credentials in frontend configuration.

Port 8001 is used because port 8000 is occupied on the current development machine. Press **Ctrl+C** in each terminal to stop its server.
