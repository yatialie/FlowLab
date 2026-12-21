@echo off
setlocal
set "PYTHONUTF8=1"
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=4"
set "AUTO_DEVICE=cpu"
"%~dp0..\..\FlowHMR\runtime\python.exe" -u "%~dp0Tools\near_game82.py" %*
exit /b %errorlevel%