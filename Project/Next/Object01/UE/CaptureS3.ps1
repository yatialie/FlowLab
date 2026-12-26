param([ValidateSet('A','B','Bwide')][string]$Camera='A',[string]$Run='S3Source',[string]$Engine="C:\Program Files\Epic Games\UE_5.9\Engine")
$ErrorActionPreference='Stop'
if($Run -notmatch '^S3[a-zA-Z0-9_-]+$'){throw 'Use an isolated S3 directory'}
$lab=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..\..").Path
$hostRoot="$lab\Results\Object01\UE"
$stage="$hostRoot\S3Stage"
$project="$stage\CupLab.uproject"
$out="$hostRoot\$Run\Reference\$Camera"
if(Test-Path -LiteralPath $out){throw "Output already exists $out"}
New-Item -ItemType Directory -Path $out | Out-Null
$lens=if($Camera -eq 'A'){'-EyeX=-61 -EyeY=-12 -EyeZ=42 -AimX=-9 -AimY=10 -AimZ=11 -LensHF=48'}else{'-EyeX=16 -EyeY=-45 -EyeZ=53 -AimX=-8 -AimY=6 -AimZ=12 -LensHF=46'}
if($Camera -eq 'Bwide'){$lens='-EyeX=16 -EyeY=-45 -EyeZ=53 -AimX=-7 -AimY=4 -AimZ=8.5 -LensHF=61'}
$argsList=@($project,'/Engine/Maps/Entry?game=/Script/CupLab.CupMode','-game','-unattended','-NoSplash','-NoSound','-NoScreenMessages','-NoSteam','-RenderOffscreen','-ResX=1920','-ResY=1440','-ForceRes','-windowed','-CupFrames=170','-NoCupHUD','-S3Camera',$lens,"-CupProof=$out","-CupData=$stage\InputClips","-abslog=$out\Render.log")
$proc=Start-Process -WindowStyle Hidden -FilePath "$Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $argsList -WorkingDirectory $stage -PassThru
Write-Output "S3 process $($proc.Id) camera $Camera"
$proc.WaitForExit()
Get-Content -LiteralPath "$out\Render.log" | Select-String 'O1 (READY|DONE)|: Error:' | Select-Object -Last 8
if($proc.ExitCode -or !(Test-Path -LiteralPath "$out\UE-pose.bin")){throw 'UE pass failed'}
if(!(Select-String 'O1 DONE frames=170' -LiteralPath "$out\Render.log" -Quiet)){throw 'UE did not reach the end'}
& ffmpeg.exe -loglevel error -n -framerate 30 -i "$out\%06d.jpg" -an -frames:v 170 -threads 4 -c:v libx264 -preset fast -crf 14 -pix_fmt yuv420p -g 30 -map_metadata -1 -movflags +faststart "$out\View.mp4"
if($LASTEXITCODE){throw 'FFmpeg did not finish'}

