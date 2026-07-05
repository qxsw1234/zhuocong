from __future__ import annotations

from pathlib import Path


CHAT_PROCESSES = {
    "wechat.exe",
    "weixin.exe",
    "qq.exe",
    "tim.exe",
    "telegram.exe",
    "telegramdesktop.exe",
    "discord.exe",
    "slack.exe",
    "teams.exe",
}
CODING_PROCESSES = {
    "code.exe",
    "pycharm64.exe",
    "pycharm.exe",
    "idea64.exe",
    "idea.exe",
    "devenv.exe",
    "cursor.exe",
    "windsurf.exe",
    "notepad++.exe",
}
BROWSER_PROCESSES = {
    "chrome.exe",
    "msedge.exe",
    "firefox.exe",
    "brave.exe",
    "opera.exe",
    "iexplore.exe",
}
VIDEO_PROCESSES = {
    "potplayermini64.exe",
    "potplayermini.exe",
    "vlc.exe",
    "mpv.exe",
    "bilibili.exe",
    "youtube.exe",
}
DOCUMENT_PROCESSES = {
    "winword.exe",
    "wps.exe",
    "wpp.exe",
    "et.exe",
    "acrobat.exe",
    "acrord32.exe",
    "foxitpdfreader.exe",
    "onenote.exe",
    "notepad.exe",
}
GAME_PROCESSES = {
    "steam.exe",
    "epicgameslauncher.exe",
    "leagueclient.exe",
    "valorant.exe",
    "genshinimpact.exe",
    "starrail.exe",
}
MUSIC_PROCESSES = {
    "spotify.exe",
    "cloudmusic.exe",
    "qqmusic.exe",
    "music.ui.exe",
}


def _normalize_process_name(process_name: str | None) -> str:
    if not process_name:
        return ""
    return Path(process_name).name.lower()


def classify_app(process_name: str | None, window_title: str | None = None) -> str:
    process = _normalize_process_name(process_name)
    title = (window_title or "").lower()

    if process in CHAT_PROCESSES:
        return "chat_app"
    if process in CODING_PROCESSES:
        return "coding"
    if process in BROWSER_PROCESSES:
        return "browser"
    if process in VIDEO_PROCESSES:
        return "video"
    if process in DOCUMENT_PROCESSES:
        return "document"
    if process in GAME_PROCESSES:
        return "game"
    if process in MUSIC_PROCESSES:
        return "music"

    if any(keyword in title for keyword in ("youtube", "bilibili", "netflix", "抖音")):
        return "video"
    if any(keyword in title for keyword in ("visual studio code", "pycharm", ".py", ".js")):
        return "coding"
    if any(keyword in title for keyword in ("word", "pdf", "wps", ".docx", ".pdf")):
        return "document"
    if process:
        return "other"
    return "unknown"


def sanitize_window_title(process_name: str | None, window_title: str | None) -> str:
    """Return only a broad category, never the private window title."""
    return classify_app(process_name, window_title)


def get_current_activity() -> dict[str, str]:
    try:
        import psutil
        import win32gui
        import win32process
    except Exception:
        return {
            "active_app": "unknown",
            "window_title": "unknown",
            "app_category": "unknown",
        }

    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            raise RuntimeError("No foreground window")

        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        process_name = psutil.Process(pid).name()
        raw_title = win32gui.GetWindowText(hwnd)
        app_category = sanitize_window_title(process_name, raw_title)
        return {
            "active_app": process_name or "unknown",
            "window_title": app_category,
            "app_category": app_category,
        }
    except Exception:
        return {
            "active_app": "unknown",
            "window_title": "unknown",
            "app_category": "unknown",
        }

