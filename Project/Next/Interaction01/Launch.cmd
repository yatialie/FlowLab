@echo off
setlocal
cd /d "%~dp0..\..\.."
if not exist "FlowHMR\runtime\pythonw.exe" goto missing
if not exist "Project\Next\Interaction01\Launcher\Code\app.py" goto missing
if /i "%~1"=="--check" goto check
start "" "FlowHMR\runtime\pythonw.exe" -B -X utf8 "Project\Next\Interaction01\Launcher\Code\app.py"
exit /b 0
:check
start "" /wait "FlowHMR\runtime\pythonw.exe" -B -X utf8 "Project\Next\Interaction01\Launcher\Code\app.py" --check
exit /b %errorlevel%
:missing
echo Missing local FlowLab runtime or Interaction01 source. See README.md.
pause
exit /b 1
