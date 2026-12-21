@echo off
setlocal
if "%~1"=="" (
 echo Drag an AutoHands FBX here to open at its native rate in Blender 4.5.17.
 pause
 exit /b 1
)
start "" "%LOCALAPPDATA%\BlenderPortable\blender-4.5.17-windows-x64\blender.exe" --factory-startup -P "%~dp0Tools\reopen.py" -- "%~f1"
endlocal