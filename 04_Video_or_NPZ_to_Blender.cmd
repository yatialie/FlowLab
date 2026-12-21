@echo off
setlocal
if "%~1"=="" (
  echo Drop a single-person FlowHMR NPZ or a fixed-camera video onto this file.
  pause
  exit /b 1
)
set "PYTHONUTF8=1"
"C:\FlowLab\FlowHMR\runtime\python.exe" "C:\FlowLab\Official\Tools\to_blender.py" "%~f1"
if errorlevel 1 pause

