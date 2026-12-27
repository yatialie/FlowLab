@echo off
setlocal
if "%~1"=="" goto usage
set "PY=%~dp0..\..\..\..\FlowHMR\runtime\python.exe"
if /i "%~x1"==".obj" goto inverted
if "%~2"=="" goto simple
"%PY%" -B "%~dp0Code\run.py" --interactive --clip "%~f1" --obj "%~f2"
goto result
:inverted
if "%~2"=="" goto usage
"%PY%" -B "%~dp0Code\run.py" --interactive --clip "%~f2" --obj "%~f1"
goto result
:simple
"%PY%" -B "%~dp0Code\run.py" --interactive --clip "%~f1"
:result
if not errorlevel 1 exit /b 0
echo Unable to replay this clip. See the message above.
pause
exit /b 1
:usage
echo Drop clip.json here. Optional second file: a local OBJ in the target axes.
echo Space pause, Left / Right step, R reset, V camera, Esc exit.
pause
exit /b 2
