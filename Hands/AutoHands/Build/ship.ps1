param([string]$Tag='Standalone')
$ErrorActionPreference='Stop'
$homePath=(Split-Path -Parent $PSScriptRoot)
$engine="C:\Program Files\Epic Games\UE_5.9\Engine"
$env:UE_SDKS_ROOT="$env:LOCALAPPDATA\YMHS-EngineWorkspace\.tools59"
$proj=Join-Path $homePath "NightShift\NightShift.uproject"
$tool="$engine\Binaries\DotNET\AutomationTool\AutomationTool.dll"
$dot="$engine\Binaries\ThirdParty\DotNet\10.0\win-x64\dotnet.exe"
Set-Location "$engine\Binaries\DotNET\AutomationTool"
& $dot $tool "-ScriptsForProject=$proj" BuildCookRun "-project=$proj" -utf8output -noP4 -unattended -installed -NoCompile -nocompileeditor -skipbuildeditor -targetplatform=Win64 -clientconfig=Development -build -cook "-map=/Game/Watch/L_Ego" -stage -pak -archive -nodebuginfo "-archivedirectory=$homePath\$Tag" "-ubtargs=-MaxParallelActions=3" -noXGE
exit $LASTEXITCODE