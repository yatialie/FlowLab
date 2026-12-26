param([switch]$Init,[string]$Engine="C:\Program Files\Epic Games\UE_5.9\Engine")
$ErrorActionPreference = 'Stop'
$lab=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..\..").Path
$stage=Join-Path $lab 'Results\Object01\UE\MorningStage'
$options=@()
if($Init){$options+=@('--init')}
& "$lab\FlowHMR\runtime\python.exe" -B "$PSScriptRoot\Code\prepare_s1.py" @options
if($LASTEXITCODE){exit $LASTEXITCODE}
if(Test-Path -LiteralPath "$env:LOCALAPPDATA\YMHS-EngineWorkspace\.tools59"){$env:UE_SDKS_ROOT="$env:LOCALAPPDATA\YMHS-EngineWorkspace\.tools59"}
$dot="$Engine\Binaries\ThirdParty\DotNet\10.0\win-x64\dotnet.exe"
$ubt="$Engine\Binaries\DotNET\UnrealBuildTool\UnrealBuildTool.dll"
Push-Location -LiteralPath "$Engine\Binaries\DotNET\UnrealBuildTool"
try {
    & $dot $ubt 'YMHSEditor' Win64 Development "-Project=$stage\YMHS.uproject" '-MaxParallelActions=4' -NoHotReload -NoXGE
    $result=$LASTEXITCODE
} finally {Pop-Location}
exit $result
