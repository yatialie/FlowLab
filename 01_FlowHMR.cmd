@echo off
setlocal
cd /d "%~dp0"
start "" "%~dp0FlowHMR\runtime\pythonw.exe" -I -B "%~dp0Tools\LaunchFlowLab.py"
