$ErrorActionPreference='Stop'
$homePath=(Split-Path -Parent $PSScriptRoot)
$engine="C:\Program Files\Epic Games\UE_5.9\Engine"
$env:UE_SDKS_ROOT="$env:LOCALAPPDATA\YMHS-EngineWorkspace\.tools59"
$proj=Join-Path $homePath "NightShift\NightShift.uproject"
$dot="$engine\Binaries\ThirdParty\DotNet\10.0\win-x64\dotnet.exe"
$ubt="$engine\Binaries\DotNET\UnrealBuildTool\UnrealBuildTool.dll"
Set-Location "$engine\Binaries\DotNET\UnrealBuildTool"
& $dot $ubt 'NightShiftEditor' Win64 Development "-Project=$proj" '-MaxParallelActions=3' -NoHotReload -NoXGE
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
& "$homePath\Build\ship.ps1" -Tag Player8