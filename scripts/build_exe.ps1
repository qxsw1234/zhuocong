Continue = "Stop"

Write-Host "=== DesktopPetAI V1.0 Build Script ===" -ForegroundColor Cyan

 = Split-Path -Parent System.Management.Automation.InvocationInfo.MyCommand.Path
 = Resolve-Path "/.."
Write-Host "Project Root: " -ForegroundColor Green

function Step-Message {
    param([int], [string])
    Write-Host "
[/7] ..." -ForegroundColor Yellow
}

# Step 1: Clean
Step-Message 1 "Cleaning previous build artifacts"
if (Test-Path "/build") { Remove-Item -Recurse -Force "/build" }
if (Test-Path "/dist") { Remove-Item -Recurse -Force "/dist" }
if (Test-Path "/release") { Remove-Item -Recurse -Force "/release" }
Remove-Item "/*.spec" -Force -ErrorAction SilentlyContinue
Write-Host "  Done" -ForegroundColor Green

# Step 2: Smoke tests
Step-Message 2 "Running smoke tests"
Push-Location ""
try {
    & ".\scripts\run_smoke_tests.ps1"
    if ( -ne 0) { throw "Smoke tests failed (exit code: )" }
} finally {
    Pop-Location
}
Write-Host "  Smoke tests passed" -ForegroundColor Green

# Step 3: Check PyInstaller
Step-Message 3 "Checking PyInstaller"
try {
    & "/.venv/Scripts/python.exe" -c "import PyInstaller; print(f'PyInstaller {PyInstaller.__version__}')"
} catch {
    Write-Host "  Installing PyInstaller..." -ForegroundColor Yellow
    & "/.venv/Scripts/python.exe" -m pip install pyinstaller
}
Write-Host "  PyInstaller ready" -ForegroundColor Green

# Step 4: Build with PyInstaller
Step-Message 4 "Building DesktopPetAI.exe"
 = @(
    "--name=DesktopPetAI"
    "--onefile"
    "--windowed"
    "--noconfirm"
    "--clean"
    "--add-data=assets;assets"
    "--add-data=.env.example;."
    "--add-data=LICENSE;."
    "--add-data=docs;docs"
    "--hidden-import=PySide6.QtCore"
    "--hidden-import=PySide6.QtWidgets"
    "--hidden-import=PySide6.QtGui"
    "--hidden-import=openai"
    "--hidden-import=dotenv"
    "--exclude-module=tkinter"
    "--exclude-module=matplotlib"
    "--exclude-module=numpy"
    "--exclude-module=pandas"
    "--exclude-module=PIL"
    "--exclude-module=cv2"
    "main.py"
)
& "/.venv/Scripts/python.exe" -m PyInstaller @PyInstallerArgs
if ( -ne 0) { throw "PyInstaller build failed (exit code: )" }
Write-Host "  Build complete" -ForegroundColor Green

# Step 5: Verify exe
Step-Message 5 "Verifying exe"
 = "/dist/DesktopPetAI.exe"
if (-not (Test-Path )) {
    throw "DesktopPetAI.exe not found at "
}
Write-Host "  Exe found: " -ForegroundColor Green

# Step 6: Create release zip
Step-Message 6 "Creating release zip"
New-Item -ItemType Directory -Force -Path "/release" | Out-Null
 = "1.0.0"
 = "DesktopPetAI-v-win64.zip"
 = "/release/"
if (Test-Path ) { Remove-Item  -Force }

# Build a proper release directory structure
 = "/release/tmp"
New-Item -ItemType Directory -Force -Path "" | Out-Null
Copy-Item  "/DesktopPetAI.exe"
Copy-Item "/LICENSE" "/LICENSE"
Copy-Item "/.env.example" "/.env.example"
New-Item -ItemType Directory -Force -Path "/docs" | Out-Null
if (Test-Path "/docs/privacy.md") {
    Copy-Item "/docs/privacy.md" "/docs/privacy.md"
}
if (Test-Path "/docs/faq.md") {
    Copy-Item "/docs/faq.md" "/docs/faq.md"
}
# Create assets/skins/default
New-Item -ItemType Directory -Force -Path "/assets/skins/default" | Out-Null
if (Test-Path "/assets/skins/default/manifest.json") {
    Copy-Item "/assets/skins/default/manifest.json" "/assets/skins/default/manifest.json"
}

try {
    Compress-Archive -Path "/*" -DestinationPath  -Force
    Write-Host "  Zip created: " -ForegroundColor Green
} catch {
    Write-Host "  Compress-Archive failed, using .NET fallback..." -ForegroundColor Yellow
    Add-Type -AssemblyName System.IO.Compression.FileSystem
     = [System.IO.Compression.ZipFile]::Open(, [System.IO.Compression.ZipArchiveMode]::Create)
    try {
        Get-ChildItem -Path  -Recurse | ForEach-Object {
             = .FullName.Substring(.Length + 1)
            [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(, .FullName, ) | Out-Null
        }
    } finally {
        .Dispose()
    }
    Write-Host "  Zip created via .NET: " -ForegroundColor Green
}
Remove-Item -Recurse -Force 

# Step 7: Check release package
Step-Message 7 "Running release package check"
& "/.venv/Scripts/python.exe" "/scripts/check_release_package.py" --dist-dir "/dist" --zip ""
if ( -ne 0) { throw "Release package check failed (exit code: )" }
Write-Host "  Release package check passed" -ForegroundColor Green

Write-Host "
========================================" -ForegroundColor Cyan
Write-Host "Build complete!" -ForegroundColor Green
Write-Host "EXE: " -ForegroundColor White
Write-Host "ZIP: " -ForegroundColor White
Write-Host "========================================"
