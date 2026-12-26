@echo off
setlocal
set "UE=C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe"
for %%P in ("%~dp0..\..\..\Results\Object01") do set "OUT=%%~fP"
if not exist "%OUT%\UE\S4Player\CupLab.uproject" for %%P in ("%~dp0..\..\..\..\..\Results\Object01") do set "OUT=%%~fP"
if not exist "%UE%" goto :missing
if not exist "%OUT%\UE\S4Player\Binaries\Win64\UnrealEditor-CupLab.dll" goto :missing
for %%F in (Normal.ahp Small.ahp Offset.ahp Both.ahp Motion.csv ownership.csv) do if not exist "%OUT%\Grip\S4\%%F" goto :missing
set "FLAGS="
if /i "%~1"=="Replay" set "FLAGS=-S4Replay"
if /i not "%~1"=="Replay" if not exist "%OUT%\Grip\S4\motion_events.csv" goto :missing
if /i "%~2"=="Small" set "FLAGS=%FLAGS% -SmallCup"
if /i "%~3"=="Offset" set "FLAGS=%FLAGS% -OffsetCup"
start "" "%UE%" "%OUT%\UE\S4Player\CupLab.uproject" /Engine/Maps/Entry?game=/Script/CupLab.CupMode -game -windowed -ResX=1440 -ResY=810 -NoSplash -NoScreenMessages -NoSound -NoSteam "-CupData=%OUT%\Grip\S4" %FLAGS%
exit /b 0
:missing
echo Missing S4 player, pose assets or UE 5.9. See Project/Next/Object01/UE/S4/README.md.
pause
exit /b 2
