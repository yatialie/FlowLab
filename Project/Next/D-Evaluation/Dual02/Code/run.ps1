param([int[]]$Views=@(0,1,2),[switch]$Calibrate,[switch]$Replay)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath "$PSScriptRoot\..\..\..\..\.."
$lab=(Resolve-Path "Hands\LensLab_Dual02").Path
$py=(Resolve-Path "FlowHMR\runtime\python.exe").Path
$env:PYTHONUTF8="1"
$env:PYTHONDONTWRITEBYTECODE="1"
function Invoke-Experiment([string]$File,[string[]]$Parameters=@()){
  Write-Output "$(Get-Date -Format o) view=$env:VIEW $File $Parameters"
  & $py -B -u $File @Parameters
  if ($LASTEXITCODE -ne 0){throw "Failed $File"}
}
if($Calibrate){ Invoke-Experiment "$PSScriptRoot\survey.py" @('0','4','5','6','7') }
foreach($v in $Views){
 $env:VIEW=[string]$v
 if(-not $Replay){
  if ($v -eq 0){ Invoke-Experiment "$PSScriptRoot\reference.py" }
  else { Invoke-Experiment "$lab\Scripts\dual.py" @('both') }
  Invoke-Experiment "$lab\Scripts\evidence.py"
  Invoke-Experiment "$lab\Scripts\recover.py" @('Single','OnlyB','Dual')
  Invoke-Experiment "$lab\Scripts\bind.py"
 }else{
  Invoke-Experiment "$lab\Scripts\play.py" @('Single','OnlyB','Dual')
  Invoke-Experiment "$lab\Scripts\score.py"
 }
}
