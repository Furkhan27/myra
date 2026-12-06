@echo off
title Vantage Validation
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing virtual environment.
  exit /b 1
)
echo Running focused delivery regression tests...
".venv\Scripts\python.exe" -m unittest discover -s tests -p "test_delivery*.py" -v
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m unittest discover -s tests -p test_cached_delivery_fundamentals.py -v
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m unittest discover -s tests -p test_local_data_sync.py -v
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m unittest discover -s tests -p test_multibagger_route_contract.py -v
if errorlevel 1 exit /b 1
echo Building the protected frontend configuration...
pushd myra_web
rem This token is for the build-time config check only. Launch generates its own.
set MYRA_LOCAL_TOKEN=local-build-check
call pnpm.cmd exec vite build --config vite.delivery.config.ts
set "BUILD_RESULT=%ERRORLEVEL%"
if not "%BUILD_RESULT%"=="0" (
  popd
  exit /b %BUILD_RESULT%
)
call pnpm.cmd test
set "BUILD_RESULT=%ERRORLEVEL%"
popd
if not "%BUILD_RESULT%"=="0" exit /b %BUILD_RESULT%
echo Focused offline checks and frontend build passed. Live provider validation remains.
endlocal
