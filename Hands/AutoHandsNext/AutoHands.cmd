@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=4"
set "AUTO_DEVICE=cpu"
if not exist "%~dp0..\..\FlowHMR\runtime\pythonw.exe" (
 echo FlowLab runtime not found.
 pause
 exit /b 1
)
if "%~1"=="" (
 start "" "%~dp0..\..\FlowHMR\runtime\pythonw.exe" "%~dp0Tools\studio.py"
) else (
 start "" "%~dp0..\..\FlowHMR\runtime\pythonw.exe" "%~dp0Tools\studio.py" "%~f1"
)
endlocal