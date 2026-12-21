$ErrorActionPreference='Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$sdk="$env:LOCALAPPDATA\YMHS-EngineWorkspace\.tools59\HostWin64\Win64"
$ms="$sdk\VS2022\14.44.35207"
$kit="$sdk\Windows Kits\10"
$ver="10.0.22621.0"
$env:INCLUDE="$ms\include;$kit\include\$ver\ucrt;$kit\include\$ver\shared;$kit\include\$ver\um"
$env:LIB="$ms\lib\x64;$kit\lib\$ver\ucrt\x64;$kit\lib\$ver\um\x64"
& "$ms\bin\Hostx64\x64\cl.exe" /nologo /EHsc /std:c++20 /O2 /MT /LD /Fo:Build\skincheck7.obj /Fe:Build\skincheck7.dll Tools\skincheck.cpp
exit $LASTEXITCODE