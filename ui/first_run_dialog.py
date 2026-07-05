from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from logger import get_app_logger
from settings_store import DEFAULT_SETTINGS, save_settings


_PRIVACY_TEXT = """
<h3>DesktopPetAI / 乱码兽 — 隐私说明</h3>
<p><b>乱码兽会记录这些本地数据（保存在你电脑上）：</b></p>
<ul>
  <li>前台应用的脱敏活动分类（如 coding / game / video）</li>
  <li>聊天记录（你主动输入的内容和本地生成的回复）</li>
  <li>状态值 / 行为数据（仅本地存储）</li>
  <li>长期记忆摘要（仅本地存储）</li>
</ul>
<p><b>乱码兽不会：</b></p>
<ul>
  <li>❌ 截图</li>
  <li>❌ 读取聊天软件正文</li>
  <li>❌ 读取浏览器正文</li>
  <li>❌ 上传完整窗口标题</li>
  <li>❌ 将你的 API Key 发给第三方</li>
</ul>
<p>详细隐私说明请查看 <code>docs/privacy.md</code>。</p>
""".strip()


class FirstRunDialog(QDialog):
    """First-run setup wizard."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("欢迎使用 DesktopPetAI / 乱码兽")
        self.setMinimumWidth(520)
        self.setMinimumHeight(480)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self._logger = get_app_logger()
        self._setup_mode: str = "fallback_only"
        self._api_key: str = ""
        self._setup_ui()
        self._logger.info("first run dialog opened")

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Welcome
        title = QLabel("<h2>欢迎使用 DesktopPetAI / 乱码兽</h2>")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        # Privacy section
        privacy_browser = QTextBrowser()
        privacy_browser.setHtml(_PRIVACY_TEXT)
        privacy_browser.setOpenExternalLinks(False)
        privacy_browser.setMaximumHeight(200)
        layout.addWidget(QLabel("<b>隐私说明（简要）</b>"))
        layout.addWidget(privacy_browser)

        # Setup mode
        layout.addWidget(QLabel("<b>选择运行模式</b>"))

        self._fallback_radio = QRadioButton("Fallback Only 本地模式（推荐）")
        self._fallback_radio.setChecked(True)
        self._fallback_radio.toggled.connect(self._on_mode_changed)
        layout.addWidget(self._fallback_radio)

        fallback_desc = QLabel(
            "  不使用 DeepSeek API，所有回复使用本地预设内容。\n"
            "  适合首次体验或不需云端 AI 对话的场景。"
        )
        fallback_desc.setWordWrap(True)
        fallback_desc.setStyleSheet("color: #666; font-size: 12px;")
        layout.addWidget(fallback_desc)

        self._api_radio = QRadioButton("DeepSeek API 模式")
        self._api_radio.toggled.connect(self._on_mode_changed)
        layout.addWidget(self._api_radio)

        # API Key section (hidden by default)
        self._api_key_widget = QWidget()
        api_layout = QVBoxLayout(self._api_key_widget)
        api_layout.setContentsMargins(0, 0, 0, 0)

        self._api_key_input = QLineEdit()
        self._api_key_input.setPlaceholderText("输入你的 DeepSeek API Key...")
        self._api_key_input.setEchoMode(QLineEdit.Password)
        api_layout.addWidget(QLabel("DeepSeek API Key："))
        api_layout.addWidget(self._api_key_input)

        key_note = QLabel(
            "API Key 仅保存在本机 .env 文件中，不会上传到第三方。\n"
            "不配置 Key 也可以正常使用 fallback only 模式。"
        )
        key_note.setWordWrap(True)
        key_note.setStyleSheet("color: #888; font-size: 11px;")
        api_layout.addWidget(key_note)

        self._test_btn = QPushButton("测试连接")
        self._test_btn.clicked.connect(self._test_connection)
        api_layout.addWidget(self._test_btn)

        self._test_result_label = QLabel("")
        self._test_result_label.setWordWrap(True)
        api_layout.addWidget(self._test_result_label)

        self._api_key_widget.setVisible(False)
        layout.addWidget(self._api_key_widget)

        # Finish button
        layout.addStretch()
        self._finish_btn = QPushButton("完成设置")
        self._finish_btn.clicked.connect(self._on_finish)
        layout.addWidget(self._finish_btn)

    def _on_mode_changed(self) -> None:
        is_api = self._api_radio.isChecked()
        self._api_key_widget.setVisible(is_api)
        if not is_api:
            self._api_key_input.clear()
            self._test_result_label.setText("")

    def _test_connection(self) -> None:
        key = self._api_key_input.text().strip()
        if not key:
            self._test_result_label.setText("<span style='color:red;'>请先输入 API Key</span>")
            return

        self._test_result_label.setText("正在测试连接...")
        self._test_btn.setEnabled(False)
        QApplication.processEvents()

        try:
            from openai import OpenAI
            client = OpenAI(api_key=key, base_url="https://api.deepseek.com", timeout=10.0, max_retries=0)
            models = client.models.list()
            self._test_result_label.setText("<span style='color:green;'>✓ 连接成功！</span>")
            self._logger.info("API key test connection succeeded")
        except Exception as exc:
            err_msg = str(exc)
            # Sanitize the key from error messages
            if key:
                err_msg = err_msg.replace(key, "[REDACTED]")
            self._test_result_label.setText(
                f"<span style='color:red;'>✗ 连接失败：{err_msg[:120]}</span>"
            )
            self._logger.info("API key test connection failed")
        finally:
            self._test_btn.setEnabled(True)

    def _on_finish(self) -> None:
        """Save settings based on user choices."""
        self._setup_mode = "fallback_only" if self._fallback_radio.isChecked() else "api"

        if self._api_radio.isChecked():
            key = self._api_key_input.text().strip()
            if key:
                self._api_key = key
                self._save_api_key_to_env(key)
            else:
                reply = QMessageBox.question(
                    self,
                    "未填写 API Key",
                    "你选择了 API 模式但没有填写 API Key。\n"
                    "应用将以 fallback only 模式运行，\n"
                    "之后可以在设置中重新配置。\n"
                    "是否继续？",
                    QMessageBox.Yes | QMessageBox.No,
                )
                if reply != QMessageBox.Yes:
                    return

        # Save settings
        settings = {
            "first_run_completed": True,
            "setup_mode": self._setup_mode,
            "fallback_only": self._setup_mode == "fallback_only",
        }
        save_settings(settings)
        self._logger.info(f"first run completed, mode={self._setup_mode}")
        self.accept()

    def _save_api_key_to_env(self, key: str) -> None:
        """Save API key to .env file."""
        import app_paths
        env_path = app_paths.get_resource_dir() / ".env"
        try:
            existing = ""
            if env_path.exists():
                existing = env_path.read_text(encoding="utf-8")
            lines = existing.splitlines()
            new_lines = []
            found = False
            for line in lines:
                if line.strip().startswith("DEEPSEEK_API_KEY="):
                    new_lines.append(f"DEEPSEEK_API_KEY={key}")
                    found = True
                else:
                    new_lines.append(line)
            if not found:
                new_lines.append(f"DEEPSEEK_API_KEY={key}")
            env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
            self._logger.info("API key saved to .env")
        except Exception as exc:
            self._logger.error(f"failed to save API key: {type(exc).__name__}: {exc}")
            QMessageBox.warning(
                self,
                "保存失败",
                f"无法保存 API Key 到 .env 文件：{type(exc).__name__}: {exc}",
            )

    @property
    def setup_mode(self) -> str:
        return self._setup_mode

    @property
    def api_key(self) -> str:
        return self._api_key


