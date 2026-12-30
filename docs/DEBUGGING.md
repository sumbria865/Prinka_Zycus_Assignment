# Debugging log

This log records errors observed during this development session. It does not claim that external integrations or deployment were tested.

## Python command resolved to the Microsoft Store alias

- **What failed:** Creating the virtual environment with `python` did not run. PowerShell reported: `Python was not found; run without arguments to install from the Microsoft Store, or disable this shortcut from Settings > Apps > Advanced app settings > App execution aliases.`
- **Related message:** `.\.venv\Scripts\Activate.ps1 : The term '.\.venv\Scripts\Activate.ps1' is not recognized...`
- **Root cause:** The shell resolved `python.exe` to `WindowsApps` instead of the newly installed interpreter, so the venv creation command never created `.venv`.
- **Diagnosis:** `Get-Command python,py` showed the Store alias and Python Launcher. `py -0p` listed Python 3.12.10 at `C:\Users\zycus\AppData\Local\Programs\Python\Python312\python.exe`.
- **Change:** Setup now uses `py -3.12 -m venv .venv` and invokes `.venv\Scripts\python.exe` directly, avoiding PATH refresh and activation policy issues.
- **Verification:** Python 3.12.10 created the venv, dependencies installed, app endpoint returned HTTP 200 in the earlier startup check, and current backend tests pass.

## PowerShell blocked `npm.ps1`

- **What failed:** `npm --version` returned: `npm.ps1 cannot be loaded because running scripts is disabled on this system.`
- **Root cause:** PowerShell selected the npm PowerShell shim under the machine's script execution policy.
- **Change:** Use `npm.cmd` in PowerShell instead of changing the machine-wide execution policy.
- **Verification:** `npm.cmd --version` returned a version; package installation and `npm.cmd run build` succeeded.

## Pytest was not installed

- **What failed:** `python -m pytest --version` returned `No module named pytest`.
- **Root cause:** The initial dependency manifest did not include the requested test runner.
- **Change:** Added pytest and pytest-asyncio to `requirements.txt` and installed the updated manifest.
- **Verification:** `python -m pytest -q` completed with 9 passing tests.

## Vite bundle exceeded the warning threshold

- **What failed:** Vite warned that the minified JS chunk was over 500 kB.
- **Root cause:** Recharts and application/auth code were included in the initial entry chunk.
- **Change:** Lazy-loaded the activity chart as a separate module.
- **Verification:** The production build now emits separate entry and chart chunks and no longer prints the size warning.

## Browser preview CORS mismatch

- **What failed:** Browser console reported `No 'Access-Control-Allow-Origin' header is present` for a preview at `http://127.0.0.1:5174`.
- **Root cause:** The preview origin did not match the backend's configured allowed origins.
- **Change:** Added both `localhost` and `127.0.0.1` for the standard port by default and used an explicit `ALLOWED_ORIGINS` value for the alternate preview port.
- **Verification:** The browser loaded the sample text and completed local demo analysis through the isolated API on port 8001.

## Analysis response failed Pydantic response validation

- **What failed:** The API test raised `ResponseValidationError` with `Field required` for `findings[*].requirement`.
- **Root cause:** The local demo's missing-clause finding omitted the required playbook requirement field.
- **Change:** Added the rule description to every missing-clause demo finding.
- **Verification:** The endpoint response-model test passes after the change.

## Local port 8000 was already in use

- **What failed:** Uvicorn returned `[WinError 10048] only one usage of each socket address ... is normally permitted`.
- **Root cause:** A listener already owned port 8000.
- **Change:** Did not stop or alter the existing process. Started the validation API on port 8001 and configured the preview to use it.
- **Verification:** `/api/health`, `/api/sample`, and `/api/analyze` responded on port 8001.

## Private assignment source was unavailable

- **What failed:** The requested `private/` folder and Track B reference were not present in the project directory.
- **Root cause:** The workspace snapshot contains only the prototype files; no private reference files were provided there.
- **Change:** Added `private/` to `.gitignore` and used the attached build prompt as the implementation brief. The existing demo file is clearly labeled as a local example.
- **Verification:** No official Track B answer key or expected findings were copied into source, prompts or tests. Live testing against the official contract remains unavailable.
