param([string]$Engine="C:\Program Files\Epic Games\UE_5.9\Engine")
$ErrorActionPreference = 'Stop'
$lab=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..\..").Path
$dest=Join-Path $lab 'Results\Object01\UE\Stage'
$watch=Join-Path $lab 'Hands\AutoHands8\NightShift\Content\Watch'
New-Item -ItemType Directory -Path "$dest\Content\Watch" -Force | Out-Null
foreach($x in @('Config','Source','CupLab.uproject')){Copy-Item -LiteralPath "$PSScriptRoot\$x" -Destination $dest -Force -Recurse}
foreach($x in @('M_Cuff04','M_Measure','M_Nail04','M_Skin04','SK_Contour8','SK_Contour8_Skeleton')){
    $dst="$dest\Content\Watch\$x.uasset"
    if(!(Test-Path -LiteralPath $dst) -or (Get-FileHash -LiteralPath $dst).Hash -ne (Get-FileHash -LiteralPath "$watch\$x.uasset").Hash){
        Copy-Item -LiteralPath "$watch\$x.uasset" -Destination $dst -Force
    }
}
if(Test-Path -LiteralPath "$env:LOCALAPPDATA\YMHS-EngineWorkspace\.tools59"){$env:UE_SDKS_ROOT="$env:LOCALAPPDATA\YMHS-EngineWorkspace\.tools59"}
$dot="$Engine\Binaries\ThirdParty\DotNet\10.0\win-x64\dotnet.exe"
$ubt="$Engine\Binaries\DotNET\UnrealBuildTool\UnrealBuildTool.dll"
Push-Location -LiteralPath "$Engine\Binaries\DotNET\UnrealBuildTool"
try {
    & $dot $ubt 'CupLabEditor' Win64 Development "-Project=$dest\CupLab.uproject" '-MaxParallelActions=3' -NoHotReload -NoXGE
    $result=$LASTEXITCODE
} finally {Pop-Location}
exit $result
