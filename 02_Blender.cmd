@echo off
setlocal
set "BLENDER_USER_RESOURCES=C:\FlowLab\BlenderUser"
start "" "%LOCALAPPDATA%\BlenderPortable\blender-4.5.17-windows-x64\blender.exe" %*
