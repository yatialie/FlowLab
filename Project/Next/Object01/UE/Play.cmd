@echo off
setlocal
set "UE=C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe"
set "_STAGE=%~dp0..\..\Results\Object01\UE\Stage"
if not exist "%_STAGE%\CupLab.uproject" set "_STAGE=%~dp0..\..\..\..\Results\Object01\UE\Stage"
if not exist "%UE%" goto :missing
if not exist "%_STAGE%\Binaries\Win64\UnrealEditor-CupLab.dll" goto :missing
set "OPTIONS="
if /i "%~1"=="A" set "OPTIONS=-FromS2 -CupData=%_STAGE%\..\..\Grip\S2A"
if /i "%~1"=="B" set "OPTIONS=-FromS2 -CupData=%_STAGE%\..\..\Grip\S2B"
if /i "%~1"=="BC" set "OPTIONS=-FromS2 -CupData=%_STAGE%\..\..\Grip\S2BC"
if /i "%~2"=="Small" set "OPTIONS=%OPTIONS% -SmallCup"
if /i "%~3"=="Offset" set "OPTIONS=%OPTIONS% -OffsetCup"
start "" "%UE%" "%_STAGE%\CupLab.uproject" /Engine/Maps/Entry?game=/Script/CupLab.CupMode -game -windowed -ResX=1440 -ResY=810 -NoSplash -NoScreenMessages -NoSound -NoSteam %OPTIONS%
exit /b 0
:missing
echo FlowLab Object01 requires the local UE 5.9 developer workspace. See Project\Next\Object01\UE\README.md.
pause
exit /b 2
