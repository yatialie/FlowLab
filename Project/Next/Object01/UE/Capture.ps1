param([string]$Run='S1',[ValidateSet('A','B','C')][string]$Camera='A',[string]$Engine="C:\Program Files\Epic Games\UE_5.9\Engine")
$ErrorActionPreference='Stop'
if($Run -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Choose a new local take name'}
$lab=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..\..").Path
$base="$lab\Results\Object01\UE"
$project="$base\MorningStage\YMHS.uproject"
$out="$base\$Run\Reference\$Camera"
if(Test-Path -LiteralPath $out){throw "Output already exists $out"}
New-Item -ItemType Directory -Path $out | Out-Null
$ff=(Get-Command ffmpeg.exe).Source
$opts=@($project,'/Game/Morning/L_MorningTest?game=/Script/YMHS.MorningMode','-game','-unattended','-NoSplash','-NoSound','-NoScreenMessages','-NoSteam','-RenderOffscreen','-ResX=1920','-ResY=1080','-ForceRes','-windowed','-d3d11','-CleanPair','-MorningAuto','-MorningCapture','-MorningStart=8','-MorningStop=8','-MorningSeconds=5.8','-MorningFPS=30',"-MorningOut=$out","-MorningFF=$ff","-abslog=$out\Render.log")
if($Camera -ne 'A'){$opts+=@("-Observer$Camera")}
$proc=Start-Process -WindowStyle Hidden -FilePath "$Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $opts -WorkingDirectory "$base\MorningStage" -PassThru
Write-Output "UE S1 process $($proc.Id) camera $Camera"
$proc.WaitForExit()
Get-Content -LiteralPath "$out\Render.log" | Select-String 'MORN (SCENE|STEP|END|FILM)|: Error:' | Select-Object -Last 14
if($proc.ExitCode -or !(Test-Path -LiteralPath "$out\View.mp4")){throw 'UE capture failed'}
if(!(Select-String 'MORN END.*failed=0 ' -LiteralPath "$out\Render.log" -Quiet)){throw 'UE playback checks failed'}
foreach($dir in @('Input','Auxiliary')){New-Item -ItemType Directory -Path "$base\$Run\$dir" -Force | Out-Null}
Copy-Item -LiteralPath "$out\View.mp4" -Destination "$base\$Run\Input\$Camera.mp4"
Copy-Item -LiteralPath "$out\Camera.csv" -Destination "$base\$Run\Auxiliary\$Camera.csv"
