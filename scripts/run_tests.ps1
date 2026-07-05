# DesktopPetAI V0.4 unit test runner.
# Uses the project .venv Python (never the system default python).

try {
    [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
    $OutputEncoding = [Console]::OutputEncoding
}
catch {
}

$ScriptDir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$VenvPython  = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

Set-Location $ProjectRoot

if (-not (Test-Path -LiteralPath $VenvPython)) {
    Write-Host "[FAIL] .venv\Scripts\python.exe not found"
    Write-Host "Please run: powershell -ExecutionPolicy Bypass -File .\scripts\install_or_update_env.ps1"
    exit 1
}

Write-Host "== running unit tests (unittest discover) =="
& $VenvPython -m unittest discover -s tests -p "test_*.py" -v
$code = $LASTEXITCODE

Write-Host ""
if ($code -eq 0) {
    Write-Host "[OK] tests passed"
    exit 0
}

Write-Host "[FAIL] tests failed"
exit $code
