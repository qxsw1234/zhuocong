Continue = "Stop"

 = Split-Path -Parent System.Management.Automation.InvocationInfo.MyCommand.Path
 = Resolve-Path "/.."

Write-Host "=== Cleaning DesktopPetAI Build Artifacts ===" -ForegroundColor Cyan

if (Test-Path "/build") {
    Remove-Item -Recurse -Force "/build"
    Write-Host "  Removed build/" -ForegroundColor Green
}
if (Test-Path "/dist") {
    Remove-Item -Recurse -Force "/dist"
    Write-Host "  Removed dist/" -ForegroundColor Green
}
if (Test-Path "/release") {
    Remove-Item -Recurse -Force "/release"
    Write-Host "  Removed release/" -ForegroundColor Green
}
Remove-Item "/*.spec" -Force -ErrorAction SilentlyContinue
Write-Host "  Removed *.spec files" -ForegroundColor Green

Write-Host "Clean complete." -ForegroundColor Cyan
