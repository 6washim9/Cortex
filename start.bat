@echo off
rem ============================================================
rem  Agent OS - Windows launcher
rem  Starts the daemon (:8787) and the dashboard (:3000)
rem  in two separate windows, then points your browser at the
rem  dashboard.
rem
rem  Requirements (installed once):
rem    Python 3.12+  ->  https://www.python.org/downloads/
rem    uv            ->  pip install uv   (or: winget install astral-sh.uv)
rem    Node.js 20+   ->  https://nodejs.org/
rem    pnpm          ->  npm install -g pnpm
rem ============================================================
setlocal

echo.
echo [1/3] Installing daemon dependencies (first run only)...
call uv sync --extra dev
if errorlevel 1 (
    echo ERROR: uv sync failed. Is Python 3.12+ and uv installed?
    pause
    exit /b 1
)

echo.
echo [2/3] Installing dashboard dependencies (first run only)...
pushd dashboard
call pnpm install
if errorlevel 1 (
    echo ERROR: pnpm install failed. Is Node.js 20+ and pnpm installed?
    pause
    exit /b 1
)
popd

echo.
echo [3/3] Starting services...
start "Agent OS - daemon (:8787)" cmd /k "uv run aos serve"
start "Agent OS - dashboard (:3000)" cmd /k "cd /d dashboard && pnpm dev"

echo.
echo Done. Wait for both windows to report "Ready", then open:
echo     http://localhost:3000
echo The API lives at http://127.0.0.1:8787  (docs: /docs)
echo.
pause
endlocal
