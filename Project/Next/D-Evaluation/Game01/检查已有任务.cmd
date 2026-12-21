@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
chcp 65001 >nul
if "%~1"=="" (
  "..\..\..\..\FlowHMR\runtime\python.exe" -B "Code\check_job.py"
) else (
  "..\..\..\..\FlowHMR\runtime\python.exe" -B "Code\check_job.py" "%~1"
)
if errorlevel 1 pause
