param([ValidateSet('Play','Replay')][string]$Entry,[string]$Run,[ValidateSet('S3','S4')][string]$Version='S3')
$ErrorActionPreference='Stop'
$lab=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..\..").Path
$source="$lab\Deliveries\FlowLab-Object01\$Version"
if($Run -notmatch '^S[34][A-Za-z0-9_-]+$'){throw 'Select an isolated launcher check folder'}
$dir="$lab\Results\Object01\UE\$Run\$Entry"
if(Test-Path -LiteralPath $dir){throw 'Choose an unused output folder'}
New-Item -ItemType Directory -Path $dir | Out-Null
$save=[Environment]::GetEnvironmentVariable('UE-CmdLineArgs','Process')
$log="$dir\startup.log"
try {
    [Environment]::SetEnvironmentVariable('UE-CmdLineArgs',"-RenderOffscreen -unattended -NoErrorReport -ForceRes -benchmark -fps=30 -benchmarkseconds=4 -abslog=$log",'Process')
    $launcher=Start-Process -WindowStyle Hidden -FilePath "$source\$Entry.cmd" -WorkingDirectory $source -PassThru
    if(!$launcher.WaitForExit(8000) -or $launcher.ExitCode -ne 0){throw 'Launcher failed'}
} finally {
    [Environment]::SetEnvironmentVariable('UE-CmdLineArgs',$save,'Process')
}
$end=(Get-Date).AddSeconds(105)
while(!(Test-Path -LiteralPath $log) -or (Get-CimInstance -ClassName Win32_Process -Filter "Name = 'UnrealEditor.exe'" |
        Where-Object { $_.CommandLine -like "*${Version}Player*CupLab.uproject*" })){
    Start-Sleep -Seconds 1
    if((Get-Date) -gt $end){throw "No UE completion log in $dir"}
}
if(!(Select-String -LiteralPath $log -Pattern 'Log file closed' -Quiet)){throw 'UE process did not finish cleanly'}
$mark=if($Entry.StartsWith('Play')){'READY'}else{'REPLAY'}
if(!(Select-String -LiteralPath $log -Pattern "$Version READY mode=$mark" -Quiet)){throw 'No gameplay state'}
if(Select-String -LiteralPath $log -Pattern ': Error:' -Quiet){throw 'UE logged an error'}
if(!(Select-String -LiteralPath $log -Pattern "Grip[\\/]$version[\\/]" -Quiet)){throw 'Actual motion input path differs'}
Get-Content -LiteralPath $log | Select-String 'S[34] READY|O1 clip|Log file closed'|ForEach-Object { $_.Line }

