param([Parameter(Mandatory=$true)][string]$Run,
      [ValidateSet('Normal','Small','Offset','Both','Play')][string]$Mode='Normal',
      [string]$Data='S3',[switch]$Room,[switch]$Dock,
      [ValidateSet('A','B','Bwide','Game')][string]$Lens='A',
      [string]$Engine="C:\Program Files\Epic Games\UE_5.9\Engine")
$ErrorActionPreference='Stop'
if($Run -notmatch '^S3[a-zA-Z0-9_-]+$'){throw 'A new isolated S3 directory is required'}
$lab=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..\..").Path
$base="$lab\Results\Object01\UE"
$stage="$base\S3Player"
if($Dock){$stage+='3'}
elseif($Room){$stage+='2'}
$project="$stage\CupLab.uproject"
$out="$base\$Run"
$src=(Resolve-Path -LiteralPath "$lab\Results\Object01\Grip\$Data").Path
if(!$src.StartsWith("$lab\Results\Object01\Grip\S3",[StringComparison]::OrdinalIgnoreCase)){throw 'S3 pose data missing'}
if(Test-Path -LiteralPath $out){throw "Output exists $out"}
New-Item -ItemType Directory -Path $out | Out-Null
$opts=@($project,'/Engine/Maps/Entry?game=/Script/CupLab.CupMode','-game','-unattended','-NoSplash','-NoSound','-NoScreenMessages','-NoSteam','-RenderOffscreen','-ForceRes','-windowed',"-CupProof=$out","-CupData=$src","-abslog=$out\Render.log")
if($Mode -eq 'Play'){$Lens='Game'}
else{
    $opts+=@('-S3Replay','-NoCupHUD')
    if($Mode -in @('Small','Both')){$opts+='-SmallCup'}
    if($Mode -in @('Offset','Both')){$opts+='-OffsetCup'}
}
if($Lens -eq 'Game'){$opts+=@('-ResX=1600','-ResY=900')}
else {
    $opts+=@('-ResX=1920','-ResY=1440')
    if($Lens -eq 'A'){$opts+='-EyeX=-61 -EyeY=-12 -EyeZ=42 -AimX=-9 -AimY=10 -AimZ=11 -LensHF=48'}
    if($Lens -eq 'B'){$opts+='-EyeX=16 -EyeY=-45 -EyeZ=53 -AimX=-8 -AimY=6 -AimZ=12 -LensHF=46'}
    if($Lens -eq 'Bwide'){$opts+='-EyeX=16 -EyeY=-45 -EyeZ=53 -AimX=-7 -AimY=4 -AimZ=8.5 -LensHF=61'}
}
$files=@('Normal.ahp','Small.ahp','Offset.ahp','Both.ahp','Motion.csv','motion_events.csv')
$items=foreach($file in $files){if(Test-Path -LiteralPath "$src\$file"){Get-FileHash -LiteralPath "$src\$file"}}
$items | Select-Object Path,Hash | ConvertTo-Json | Set-Content -LiteralPath "$out\input.json" -Encoding UTF8
$proc=Start-Process -WindowStyle Hidden -FilePath "$Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $opts -WorkingDirectory $stage -PassThru
Write-Output "S3 launch $($proc.Id) $Mode $Lens"
$proc.WaitForExit()
Get-Content -LiteralPath "$out\Render.log" | Select-String 'S3 (READY|DONE)|: Error:' | Select-Object -Last 9
if($proc.ExitCode -or !(Test-Path -LiteralPath "$out\UE-pose.bin")){throw 'UE recording failed'}
if(!(Select-String 'S3 DONE' -LiteralPath "$out\Render.log" -Quiet)){throw 'UE playback checks failed'}
foreach($item in $items){if((Get-FileHash -LiteralPath $item.Path).Hash -ne $item.Hash){throw 'Pose changed during recording'}}
& ffmpeg.exe -loglevel error -n -framerate 30 -i "$out\%06d.jpg" -c:v libx264 -preset veryfast -crf 15 -threads 4 -pix_fmt yuv420p -g 30 -movflags +faststart -an "$out\UE.mp4"
if($LASTEXITCODE){throw 'Encoding failed'}
