$ErrorActionPreference = "Continue"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $ProjectRoot

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$Failures = 0

function Write-Ok($Message) {
    Write-Host "[OK] $Message"
}

function Write-Fail($Message) {
    Write-Host "[FAIL] $Message"
    $script:Failures += 1
}

function Write-Skip($Message) {
    Write-Host "[SKIP] $Message"
}

function Invoke-Step($Message, $Arguments) {
    Write-Host ""
    Write-Host "== $Message =="
    & $VenvPython @Arguments
    if ($LASTEXITCODE -eq 0) {
        Write-Ok $Message
    } else {
        Write-Fail "$Message (exit $LASTEXITCODE)"
    }
}

Write-Host "DesktopPetAI V0.8 smoke tests"
Write-Host "Project root: $ProjectRoot"

if (-not (Test-Path $VenvPython)) {
    Write-Fail ".venv\Scripts\python.exe not found"
    Write-Host "Please run:"
    Write-Host "powershell -ExecutionPolicy Bypass -File .\scripts\install_or_update_env.ps1"
    exit 1
}

& $VenvPython --version | Out-Host
if ($LASTEXITCODE -ne 0) {
    Write-Fail ".venv\Scripts\python.exe exists but cannot run"
    Write-Host "Please run:"
    Write-Host "powershell -ExecutionPolicy Bypass -File .\scripts\install_or_update_env.ps1"
    exit 1
}

Invoke-Step "runtime environment check" @(".\scripts\check_runtime_env.py")

$CoreFiles = @(
    "main.py",
    "pet_window.py",
    "llm_client.py",
    "llm_result.py",
    "config.py",
    "memory_db.py",
    "activity_monitor.py",
    "prompt_builder.py",
    "state_manager.py",
    "fallback_lines.py",
    "settings_store.py",
    "action_manager.py",
    "behavior_engine.py",
    "memory_summarizer.py",
    "achievement_manager.py",
    "personality_manager.py",
    "logger.py",
    "memory_policy.py",
    "report_manager.py",
    "title_manager.py"
)
Invoke-Step "compile core modules" (@("-m", "py_compile") + $CoreFiles)

$UiFiles = @(
    "ui/settings_dialog.py",
    "ui/diary_dialog.py",
    "ui/stats_dialog.py",
    "ui/achievements_dialog.py",
    "ui/personality_dialog.py",
    "ui/memory_dialog.py",
    "ui/report_dialog.py"
)
Invoke-Step "compile ui modules" (@("-m", "py_compile") + $UiFiles)

$RbirthFiles = @(
    "skin_manager.py",
    "ui/skin_dialog.py",
    "rebirth_manager.py",
    "ui/rebirth_dialog.py",
    "ui/memory_fragments_dialog.py"
)
Invoke-Step "compile rebirth modules" (@("-m", "py_compile") + $RbirthFiles)

Invoke-Step "database migration" @(".\scripts\migrate_db.py")

if (Test-Path ".\data\pet.db") {
    Invoke-Step "database check" @(".\scripts\check_db.py")
} else {
    Write-Skip "database check: data/pet.db does not exist yet"
}

Invoke-Step "settings check" @(".\scripts\check_settings.py")
Invoke-Step "privacy boundary check" @(".\scripts\check_privacy.py")

Write-Host ""
Write-Host "== unit tests =="
powershell -ExecutionPolicy Bypass -File ".\scripts\run_tests.ps1"
if ($LASTEXITCODE -eq 0) {
    Write-Ok "unit tests"
} else {
    Write-Fail "unit tests (exit $LASTEXITCODE)"
}

Write-Host ""
if ($Failures -eq 0) {
    Write-Ok "smoke tests passed"
    exit 0
}

Write-Fail "$Failures smoke test step(s) failed"
exit 1
