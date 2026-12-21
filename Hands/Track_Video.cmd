@echo off
setlocal
pushd "%~dp0"
if "%~1"=="" (
 "..\FlowHMR\runtime\python.exe" -u Tools\capture.py Source\EgoInput.mp4
) else (
 "..\FlowHMR\runtime\python.exe" -u Tools\capture.py "%~f1"
)
pause
popd
