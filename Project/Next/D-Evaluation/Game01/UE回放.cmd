@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
"..\..\..\..\FlowHMR\runtime\python.exe" -B Code\tool.py play "%~1"
if errorlevel 1 pause
