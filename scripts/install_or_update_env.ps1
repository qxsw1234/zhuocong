# DesktopPetAI / 乱码兽 环境安装与更新脚本
# 目标：优先使用 Python 3.12，其次 3.11，其次 3.10，构建并修复 .venv。
# 本脚本只做环境安装，不改业务逻辑，也不做可能长时间卡死的 QtWidgets 测试。

# 尽量不要因为 native 命令的 stderr 直接抛异常，改为手动检查退出码。
$ErrorActionPreference = "Stop"

# ---------------------------------------------------------------------------
# 控制台 UTF-8，保证中文路径和中文提示不乱码
# ---------------------------------------------------------------------------
try {
    [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
    $OutputEncoding = [Console]::OutputEncoding
}
catch {
    # 某些老终端不支持，忽略即可，不影响后续流程
}

# ---------------------------------------------------------------------------
# 路径定位：脚本位于 scripts\install_or_update_env.ps1，项目根目录为上一级
# ---------------------------------------------------------------------------
$ScriptDir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$VenvDir     = Join-Path $ProjectRoot ".venv"
$VenvPython  = Join-Path $VenvDir (Join-Path "Scripts" "python.exe")
$Requirements = Join-Path $ProjectRoot "requirements.txt"

# ---------------------------------------------------------------------------
# 日志函数
# ---------------------------------------------------------------------------
function Write-Info {
    param([string]$Message)
    Write-Host "[DesktopPetAI] $Message" -ForegroundColor Cyan
}

function Write-Warn {
    param([string]$Message)
    Write-Host "[DesktopPetAI][WARN] $Message" -ForegroundColor Yellow
}

function Write-Err {
    param([string]$Message)
    Write-Host "[DesktopPetAI][ERROR] $Message" -ForegroundColor Red
}

# ---------------------------------------------------------------------------
# 查找可用的 Python 解释器
# 返回一个 hashtable：@{ Kind = "py"/"path"; Args = @(...); Version = "3.12.x"; Major=3; Minor=12 }
# 优先级：py -3.12 > py -3.11 > py -3.10 > 裸 python（仅当版本受支持）
# ---------------------------------------------------------------------------
function Get-PythonVersion {
    # 传入一个可执行调用（可执行文件 + 参数数组），
    # 返回 @{ Major; Minor; Version; ReleaseLevel } 或 $null。
    # ReleaseLevel 取自 sys.version_info[3]：final / alpha / beta / candidate。
    param(
        [string]$Exe,
        [string[]]$PreArgs = @()
    )
    try {
        $callArgs = @()
        $callArgs += $PreArgs
        $callArgs += @("-c", "import sys;v=sys.version_info;print('%d.%d.%d %s' % (v[0], v[1], v[2], v[3]))")
        $output = & $Exe @callArgs 2>$null
        if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($output)) {
            return $null
        }
        $line = ($output | Select-Object -First 1).Trim()
        $tokens = $line.Split(" ")
        $verText = $tokens[0]
        $releaseLevel = if ($tokens.Count -ge 2) { $tokens[1] } else { "final" }
        $parts = $verText.Split(".")
        if ($parts.Count -lt 2) { return $null }
        return @{
            Major        = [int]$parts[0]
            Minor        = [int]$parts[1]
            Version      = $verText
            ReleaseLevel = $releaseLevel
        }
    }
    catch {
        return $null
    }
}

function Test-SupportedPython {
    # 支持：3.10 / 3.11 / 3.12
    param([int]$Major, [int]$Minor)
    return ($Major -eq 3 -and $Minor -ge 10 -and $Minor -le 12)
}

function Test-FinalRelease {
    # 只接受正式发布版，拒绝 alpha/beta/candidate（预发布版 pip / 依赖链常有兼容问题）
    param($VerInfo)
    if ($null -eq $VerInfo) { return $false }
    return ($VerInfo.ReleaseLevel -eq "final")
}

function Test-CommandExists {
    param([string]$Name)
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    return ($null -ne $cmd)
}

function Get-PythonCandidate {
    # 返回创建 venv 用的解释器信息，或 $null（表示只找到过高版本）
    $result = @{ Exe = $null; PreArgs = @(); Version = ""; Major = 0; Minor = 0 }

    $hasPy = Test-CommandExists "py"

    if ($hasPy) {
        foreach ($target in @("3.12", "3.11", "3.10")) {
            $ver = Get-PythonVersion -Exe "py" -PreArgs @("-$target")
            if ($null -eq $ver) { continue }
            if (-not (Test-SupportedPython $ver.Major $ver.Minor)) { continue }
            if (-not (Test-FinalRelease $ver)) {
                Write-Warn "跳过 py -$target ($($ver.Version) $($ver.ReleaseLevel))：这是预发布版，pip/依赖链可能不兼容。"
                continue
            }
            Write-Info "使用 Windows Python Launcher: py -$target ($($ver.Version))"
            $result.Exe     = "py"
            $result.PreArgs = @("-$target")
            $result.Version = $ver.Version
            $result.Major   = $ver.Major
            $result.Minor   = $ver.Minor
            return $result
        }
    }

    # 没有 py 或 py 未装受支持的正式版 3.10-3.12，再看裸 python
    if (Test-CommandExists "python") {
        $ver = Get-PythonVersion -Exe "python" -PreArgs @()
        if ($null -ne $ver) {
            if ((Test-SupportedPython $ver.Major $ver.Minor) -and (Test-FinalRelease $ver)) {
                Write-Info "使用系统 python ($($ver.Version))"
                $result.Exe     = "python"
                $result.PreArgs = @()
                $result.Version = $ver.Version
                $result.Major   = $ver.Major
                $result.Minor   = $ver.Minor
                return $result
            }
            elseif ($ver.Major -eq 3 -and $ver.Minor -eq 13 -and (Test-FinalRelease $ver)) {
                Write-Warn "系统 python 为 $($ver.Version)，3.13 未推荐，但可尝试。若安装失败请改用 Python 3.12。"
                # 3.13 正式版允许但不推荐：仍返回，让用户自行承担
                $result.Exe     = "python"
                $result.PreArgs = @()
                $result.Version = $ver.Version
                $result.Major   = $ver.Major
                $result.Minor   = $ver.Minor
                return $result
            }
        }
    }

    # 只找到过高版本、预发布版，或根本没有可用 python
    return $null
}

function Show-UnsupportedGuidance {
    Write-Host ""
    Write-Warn "当前检测到 Python 3.14 或更高版本，或没有找到受支持的正式版 Python。"
    Write-Host "本项目当前建议使用 Python 3.10-3.12 的正式发布版，优先 Python 3.12。"
    Write-Host "注意：alpha / beta 等预发布版会被跳过（pip 与依赖链可能不兼容）。"
    Write-Host "请安装 Python 3.12 正式版后执行："
    Write-Host ""
    Write-Host "    py -3.12 -m venv .venv"
    Write-Host "    .\.venv\Scripts\python.exe -m pip install --upgrade pip"
    Write-Host "    .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
    Write-Host "    .\start_pet_debug.bat"
    Write-Host ""
}

# ---------------------------------------------------------------------------
# .venv 健康检查（不做 QtWidgets 测试，避免卡死）
# ---------------------------------------------------------------------------
function Test-VenvHealth {
    param([string]$PythonPath)

    if (-not (Test-Path -LiteralPath $PythonPath)) {
        return $false
    }

    # 版本必须落在 3.10-3.12
    $ver = Get-PythonVersion -Exe $PythonPath -PreArgs @()
    if ($null -eq $ver) {
        Write-Warn ".venv 中的 python 无法获取版本。"
        return $false
    }
    if (-not (Test-SupportedPython $ver.Major $ver.Minor)) {
        Write-Warn ".venv 使用的是 Python $($ver.Version)，不在 3.10-3.12 范围，将重建。"
        return $false
    }
    if (-not (Test-FinalRelease $ver)) {
        Write-Warn ".venv 使用的是预发布版 Python $($ver.Version) $($ver.ReleaseLevel)，将重建为正式版。"
        return $false
    }

    # 基础 import（快速，不含 QtWidgets）
    & $PythonPath -c "import sys, json, sqlite3" 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Warn ".venv 基础模块导入失败。"
        return $false
    }

    Write-Info ".venv 现有环境可用，Python $($ver.Version)。"
    return $true
}

function Backup-BrokenVenv {
    if (-not (Test-Path -LiteralPath $VenvDir)) {
        return
    }
    $stamp = Get-Date -Format "yyyyMMddHHmmss"
    $backup = Join-Path $ProjectRoot (".venv.broken-" + $stamp)
    Write-Warn "现有 .venv 被判定为损坏或版本不合适，备份为：$backup"
    Move-Item -LiteralPath $VenvDir -Destination $backup
}

function New-ProjectVenv {
    param(
        [string]$Exe,
        [string[]]$PreArgs
    )
    Write-Info "正在创建虚拟环境 .venv ..."
    $createArgs = @()
    $createArgs += $PreArgs
    $createArgs += @("-m", "venv", $VenvDir)
    & $Exe @createArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Err "创建 .venv 失败。"
        return $false
    }
    if (-not (Test-Path -LiteralPath $VenvPython)) {
        Write-Err "创建后仍未找到 $VenvPython。"
        return $false
    }
    Write-Info ".venv 创建完成。"
    return $true
}

function Install-Requirements {
    Write-Info "升级 pip ..."
    & $VenvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) {
        Write-Err "pip 升级失败。"
        return $false
    }

    if (-not (Test-Path -LiteralPath $Requirements)) {
        Write-Err "未找到 requirements.txt：$Requirements"
        return $false
    }

    Write-Info "安装依赖 requirements.txt ..."
    & $VenvPython -m pip install -r $Requirements
    if ($LASTEXITCODE -ne 0) {
        Write-Err "依赖安装失败。请改用 Python 3.12 重建 .venv 后重试。"
        return $false
    }
    return $true
}

function Test-ProjectImports {
    # 依赖导入检查（不含 QtWidgets，QtWidgets 交给 check_runtime_env.py）
    $checks = @(
        @{ Name = "PySide6.QtCore"; Code = "from PySide6.QtCore import QTimer; print('PySide6.QtCore OK')" },
        @{ Name = "openai.OpenAI";  Code = "from openai import OpenAI; print('OpenAI OK')" },
        @{ Name = "dotenv";         Code = "from dotenv import load_dotenv; print('dotenv OK')" },
        @{ Name = "sqlite3";        Code = "import sqlite3; print('sqlite3 OK')" },
        @{ Name = "json";           Code = "import json; print('json OK')" }
    )

    $allOk = $true
    foreach ($check in $checks) {
        & $VenvPython -c $check.Code
        if ($LASTEXITCODE -ne 0) {
            Write-Err "导入失败：$($check.Name)"
            $allOk = $false
        }
    }
    return $allOk
}

# ===========================================================================
# 主流程
# ===========================================================================
Write-Info "项目根目录：$ProjectRoot"

# 1. 若已有 .venv，先做健康检查
if (Test-Path -LiteralPath $VenvDir) {
    if (-not (Test-VenvHealth $VenvPython)) {
        Backup-BrokenVenv
    }
}

# 2. 若无 .venv（含刚备份掉的情况），需要选 Python 并重建
if (-not (Test-Path -LiteralPath $VenvDir)) {
    $candidate = Get-PythonCandidate
    if ($null -eq $candidate) {
        Show-UnsupportedGuidance
        Write-Err "没有找到受支持的 Python（3.10-3.12），已停止。"
        exit 1
    }

    if (-not (New-ProjectVenv -Exe $candidate.Exe -PreArgs $candidate.PreArgs)) {
        Write-Err "虚拟环境创建失败，请参考上面的手动命令。"
        Show-UnsupportedGuidance
        exit 1
    }
}

# 3. 再次确认 .venv python 存在
if (-not (Test-Path -LiteralPath $VenvPython)) {
    Write-Err "未找到 .venv 的 python：$VenvPython"
    Show-UnsupportedGuidance
    exit 1
}

# 4. 安装依赖
if (-not (Install-Requirements)) {
    Show-UnsupportedGuidance
    exit 1
}

# 5. 导入检查
if (-not (Test-ProjectImports)) {
    Write-Err "依赖导入检查未通过。建议使用 Python 3.12 重建 .venv 后重试："
    Show-UnsupportedGuidance
    exit 1
}

# 6. 生成图标（失败不阻塞）
$IconScript = Join-Path $ProjectRoot (Join-Path "scripts" "generate_icon.py")
if (Test-Path -LiteralPath $IconScript) {
    Write-Info "尝试生成图标 assets/app.ico ..."
    & $VenvPython $IconScript
    if ($LASTEXITCODE -ne 0) {
        Write-Warn "图标生成失败，忽略，不影响运行。"
    }
}

# 7. 完成
Write-Host ""
Write-Info "环境检查完成。"
Write-Host "推荐下一步运行："
Write-Host "    .\start_pet_debug.bat"
exit 0
