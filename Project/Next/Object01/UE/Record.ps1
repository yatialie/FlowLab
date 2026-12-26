param([string]$Run,[string]$Clip,[switch]$Small,[switch]$Offset,[int]$View=0,[switch]$Clean,[int]$Step=1,[int]$Frames=0,[string]$Engine="C:\Program Files\Epic Games\UE_5.9\Engine")
$ErrorActionPreference='Stop'
if($Run -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Choose a new local run name'}
$lab=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..\..").Path
$base="$lab\Results\Object01\UE"
$project="$base\Stage\CupLab.uproject"
$out="$base\$Run"
if(Test-Path -LiteralPath $out){throw "Output already exists $out"}
New-Item -ItemType Directory -Path $out | Out-Null
$opts=@($project,'/Engine/Maps/Entry?game=/Script/CupLab.CupMode','-game','-unattended','-NoSplash','-NoSound','-NoScreenMessages','-NoSteam','-RenderOffscreen','-ResX=1600','-ResY=900','-ForceRes','-windowed',"-CupProof=$out","-CupView=$View","-CupStep=$Step","-abslog=$out\Render.log")
if($Small){$opts+='-SmallCup'}
if($Offset){$opts+='-OffsetCup'}
if($Clip){$opts+=@('-FromS2',"-CupData=$lab\Results\Object01\Grip\$Clip")}
if($Clean){$opts+='-NoCupHUD'}
if($Frames -gt 0){$opts+="-CupFrames=$Frames"}
$proc=Start-Process -WindowStyle Hidden -FilePath "$Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $opts -WorkingDirectory "$base\Stage" -PassThru
Write-Output "UE proof $($proc.Id) $out"
$proc.WaitForExit()
Get-Content -LiteralPath "$out\Render.log" | Select-String 'O1 (READY|DONE|input)|: Error:' | Select-Object -Last 14
if($proc.ExitCode -or !(Test-Path -LiteralPath "$out\UE-pose.bin")){throw 'UE recording failed'}
if(!(Select-String 'O1 DONE' -LiteralPath "$out\Render.log" -Quiet)){throw 'UE playback checks failed'}
