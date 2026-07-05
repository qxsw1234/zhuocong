"""DesktopPetAI / 乱码兽 运行环境诊断脚本。

只依赖标准库和已安装的第三方库，不导入项目业务模块，避免 import 副作用。
不会打印完整 API Key。
QtWidgets 导入使用子进程 timeout，避免卡死。
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from pathlib import Path


# 项目根目录：本脚本位于 scripts/check_runtime_env.py，根目录为上一级
PROJECT_ROOT = Path(__file__).resolve().parents[1]
FAILURES = 0


def section(title: str) -> None:
    print("")
    print("=" * 60)
    print(title)
    print("=" * 60)


def fail(message: str) -> None:
    global FAILURES
    FAILURES += 1
    print(f"[FAIL] {message}")


def print_basic_info() -> None:
    section("基础信息")
    print(f"Python executable : {sys.executable}")
    print(f"Python version    : {sys.version.splitlines()[0]}")
    print(f"platform          : {platform.platform()}")
    print(f"cwd               : {os.getcwd()}")
    print(f"project root      : {PROJECT_ROOT}")

    env_path = PROJECT_ROOT / ".env"
    settings_path = PROJECT_ROOT / "data" / "settings.json"
    db_path = PROJECT_ROOT / "data" / "pet.db"
    icon_path = PROJECT_ROOT / "assets" / "app.ico"

    print(f".env exists              : {env_path.exists()}")
    print(f"data/settings.json exists: {settings_path.exists()}")
    print(f"data/pet.db exists       : {db_path.exists()}")
    print(f"assets/app.ico exists    : {icon_path.exists()}")


def _read_env_file(env_path: Path) -> dict[str, str]:
    """极简 .env 解析，不依赖 dotenv，避免第三方缺失时无法诊断。"""
    data: dict[str, str] = {}
    try:
        text = env_path.read_text(encoding="utf-8")
    except Exception:
        return data
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def check_api_key() -> None:
    section("DEEPSEEK_API_KEY 检查")
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        print("DEEPSEEK_API_KEY loaded: False")
        print("（未找到 .env 文件）")
        return

    env = _read_env_file(env_path)
    key = env.get("DEEPSEEK_API_KEY", "").strip()

    if not key or key == "your_api_key_here":
        print("DEEPSEEK_API_KEY loaded: False")
        return

    print("DEEPSEEK_API_KEY loaded: True")
    # 脱敏预览：只显示开头几位和结尾几位
    if len(key) <= 8:
        preview = key[:2] + "***"
    else:
        preview = key[:5] + "***" + key[-4:]
    print(f"DEEPSEEK_API_KEY preview: {preview}")


def check_imports() -> None:
    section("依赖导入检查（不含 QtWidgets）")
    modules = [
        ("sqlite3", "import sqlite3"),
        ("json", "import json"),
        ("dotenv", "from dotenv import load_dotenv"),
        ("openai", "from openai import OpenAI"),
        ("PySide6.QtCore", "from PySide6.QtCore import QTimer"),
    ]
    for name, stmt in modules:
        try:
            exec(stmt, {})
            print(f"[OK]   {name}")
        except Exception as exc:  # noqa: BLE001 - 诊断脚本需捕获所有异常
            fail(f"{name}: {exc}")


def check_qtwidgets() -> None:
    section("QtWidgets 导入检查（子进程 timeout=10s）")
    code = "from PySide6.QtWidgets import QApplication; print('QtWidgets OK')"
    try:
        result = subprocess.run(
            [sys.executable, "-c", code],
            timeout=10,
            check=True,
            capture_output=True,
            text=True,
        )
        out = (result.stdout or "").strip()
        print(f"[OK]   {out or 'QtWidgets OK'}")
    except subprocess.TimeoutExpired:
        fail("QtWidgets import timeout after 10s")
        print("       建议使用 Python 3.12 重建 .venv，并用 start_pet_debug.bat 看日志。")
    except subprocess.CalledProcessError as exc:
        err = (exc.stderr or "").strip()
        fail(f"QtWidgets import error: {err}")
    except Exception as exc:  # noqa: BLE001
        fail(f"QtWidgets import failed: {exc}")


def check_database() -> None:
    section("数据库表检查")
    db_path = PROJECT_ROOT / "data" / "pet.db"
    if not db_path.exists():
        print("data/pet.db 不存在，跳过。")
        return
    try:
        import sqlite3

        conn = sqlite3.connect(str(db_path))
        try:
            rows = conn.execute(
                "select name from sqlite_master where type='table' order by name"
            ).fetchall()
        finally:
            conn.close()
        if not rows:
            print("（数据库中没有表）")
        else:
            for row in rows:
                print(f"  - {row[0]}")
    except Exception as exc:  # noqa: BLE001
        fail(f"读取数据库失败: {exc}")


def check_settings() -> None:
    section("settings.json 检查")
    settings_path = PROJECT_ROOT / "data" / "settings.json"
    if not settings_path.exists():
        print("data/settings.json 不存在，跳过。")
        return
    try:
        text = settings_path.read_text(encoding="utf-8")
        data = json.loads(text)
        print(f"[OK]   settings.json 可解析，包含 {len(data)} 个键。")
    except Exception as exc:  # noqa: BLE001
        fail(f"settings.json 解析失败: {exc}")


def main() -> int:
    # 保证 Windows 控制台按 UTF-8 输出中文
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:
        pass

    print_basic_info()
    check_api_key()
    check_imports()
    check_qtwidgets()
    check_database()
    check_settings()

    section("完成")
    print("Runtime environment check finished.")
    return 0 if FAILURES == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
