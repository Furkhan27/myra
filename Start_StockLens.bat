@echo off
title StockLens Launcher
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv. Complete the existing installation first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" launch_delivery.py %*
if errorlevel 1 pause
endlocal
