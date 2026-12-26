param([switch]$Room,[switch]$Dock,[string]$Engine="C:\Program Files\Epic Games\UE_5.9\Engine")
$ErrorActionPreference='Stop'
$lab=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..\..").Path
$dest="$lab\Results\Object01\UE\S3Player"
$options=@()
if($Dock){$dest+='3';$options+='--dock'}
elseif($Room){$dest+='2';$options+='--room'}
& "$lab\FlowHMR\runtime\python.exe" -B "$PSScriptRoot\Code\prepare_s3_player.py" @options
if($LASTEXITCODE){exit $LASTEXITCODE}
if(Test-Path -LiteralPath "$env:LOCALAPPDATA\YMHS-EngineWorkspace\.tools59"){$env:UE_SDKS_ROOT="$env:LOCALAPPDATA\YMHS-EngineWorkspace\.tools59"}
$dot="$Engine\Binaries\ThirdParty\DotNet\10.0\win-x64\dotnet.exe"
$ubt="$Engine\Binaries\DotNET\UnrealBuildTool\UnrealBuildTool.dll"
Push-Location -LiteralPath "$Engine\Binaries\DotNET\UnrealBuildTool"
try {
    & $dot $ubt 'CupLabEditor' Win64 Development "-Project=$dest\CupLab.uproject" '-MaxParallelActions=4' -NoHotReload -NoXGE
    $result=$LASTEXITCODE
} finally {Pop-Location}
exit $result
