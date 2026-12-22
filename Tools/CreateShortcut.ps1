# Rebuild the per-user shortcut after moving a complete Windows installation.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$target = Join-Path $root 'FlowHMR\runtime\pythonw.exe'
$entry = Join-Path $root 'Tools\LaunchFlowLab.py'
$icon = Join-Path $root 'FlowHMR\assets\flowhmr.ico'
foreach ($item in @($target, $entry, $icon)) {
    if (-not (Test-Path -LiteralPath $item -PathType Leaf)) { throw "Missing local component $item" }
}
$link = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'FlowLab.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($link)
if ((Test-Path -LiteralPath $link) -and ($shortcut.Arguments -notlike '*\Tools\LaunchFlowLab.py"*')) {
    throw "Unrelated shortcut already exists at $link"
}
$shortcut.TargetPath = $target
$shortcut.Arguments = '-I -B "' + $entry + '"'
$shortcut.WorkingDirectory = $root
$shortcut.Description = 'FlowLab | Body, Hands, iPhone LiDAR and Unreal Engine'
$shortcut.IconLocation = "$icon,0"
$shortcut.WindowStyle = 1
$shortcut.Save()
Write-Output $link
