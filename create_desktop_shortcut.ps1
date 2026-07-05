$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Desktop = [Environment]::GetFolderPath("Desktop")
$PetName = -join ([char]0x4E71, [char]0x7801, [char]0x517D)
$ShortcutName = "DesktopPetAI $PetName.lnk"
$ShortcutPath = Join-Path $Desktop $ShortcutName
$TargetPath = Join-Path $ProjectRoot "start_pet.bat"
$IconPath = Join-Path $ProjectRoot "assets\app.ico"

if (-not $ShortcutPath.EndsWith(".lnk", [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "ShortcutPath must end with .lnk: $ShortcutPath"
}

if (-not (Test-Path -LiteralPath $TargetPath)) {
    throw "start_pet.bat not found: $TargetPath"
}

if (Test-Path -LiteralPath $ShortcutPath) {
    Remove-Item -LiteralPath $ShortcutPath -Force
}

$Shell = New-Object -ComObject WScript.Shell
$Shortcut = $Shell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $TargetPath
$Shortcut.WorkingDirectory = $ProjectRoot
$Shortcut.Description = "DesktopPetAI $PetName"

if (Test-Path -LiteralPath $IconPath) {
    $Shortcut.IconLocation = $IconPath
}

$Shortcut.Save()

Write-Host "Desktop shortcut created:"
Write-Host $ShortcutPath
