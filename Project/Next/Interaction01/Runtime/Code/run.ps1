param([Parameter(Mandatory=$true)][string]$Clip,
      [Parameter(Mandatory=$true)][string]$Out,
      [switch]$Play,
      [string]$Obj,
      [int]$Width=1600,
      [string]$Engine='C:\Program Files\Epic Games\UE_5.9\Engine')
$ErrorActionPreference='Stop'
$lab=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..\..\..").Path
$options=@('--clip',$Clip,'--out',$Out,'--width',$Width,'--engine',$Engine)
if($Play){$options+='--play'}
if($Obj){$options+=@('--obj',$Obj)}
& "$lab\FlowHMR\runtime\python.exe" -B "$PSScriptRoot\run.py" @options
if($LASTEXITCODE){exit $LASTEXITCODE}
