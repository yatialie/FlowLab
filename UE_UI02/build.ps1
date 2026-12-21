$ErrorActionPreference='Stop'
$engine="C:\Program Files\Epic Games\UE_5.9\Engine"
$env:UE_SDKS_ROOT="$env:LOCALAPPDATA\YMHS-EngineWorkspace\.tools59"
$project=Join-Path $PSScriptRoot "FlowBridge.uproject"
$dot="$engine\Binaries\ThirdParty\DotNet\10.0\win-x64\dotnet.exe"
$ubt="$engine\Binaries\DotNET\UnrealBuildTool\UnrealBuildTool.dll"
Set-Location "$engine\Binaries\DotNET\UnrealBuildTool"
& $dot $ubt 'FlowBridgeEditor' Win64 Development "-Project=$project" '-MaxParallelActions=3' -NoHotReload -NoXGE
exit $LASTEXITCODE
