param([string]$Engine='C:\Program Files\Epic Games\UE_5.9\Engine')
$ErrorActionPreference='Stop'
$lab=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..\..\..").Path
& "$lab\FlowHMR\runtime\python.exe" -B "$PSScriptRoot\stage.py" --engine $Engine
if($LASTEXITCODE){exit $LASTEXITCODE}
