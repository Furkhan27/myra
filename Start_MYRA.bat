@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv. Complete the documented installation first.
  pause
  exit /b 1
)
if not exist "myra_web\node_modules" (
  echo Missing frontend dependencies. Run pnpm install in myra_web first.
  pause
  exit /b 1
)
where pnpm.cmd >nul 2>&1
if errorlevel 1 (
  echo pnpm.cmd not found.
  pause
  exit /b 1
)
rem Keep legacy network and background tasks disabled until verified.
set MYRA_EMBED_SCHEDULER=0
set DISABLE_SCHEDULER=True
start "MYRA Backend" cmd /k ".venv\Scripts\python.exe -m uvicorn myra_web.myra_fastapi_server:app --host 127.0.0.1 --port 8000"
start "MYRA Frontend" /d "%~dp0myra_web" cmd /k "pnpm.cmd exec vite --host 127.0.0.1 --port 3000 --strictPort"
echo Close any older MYRA instances before launching.
start "" "http://127.0.0.1:3000/#/home"
endlocal
