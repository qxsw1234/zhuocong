from __future__ import annotations

from datetime import date, datetime

from PySide6.QtCore import QObject, QPoint, QThread, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSystemTrayIcon,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from action_manager import ActionManager
from achievement_manager import AchievementManager
from activity_monitor import get_current_activity
from behavior_engine import BehaviorDecision, BehaviorEngine
from config import AUTO_COMMENT_INTERVAL_MS, BASE_DIR, PET_NAME
import app_paths
from fallback_lines import get_fallback_line
from llm_client import LLMClient
from llm_result import LLMResult
from logger import get_app_logger, get_api_logger, get_error_logger
from memory_policy import MemoryPolicy
from memory_summarizer import MemorySummarizer
from memory_db import MemoryDB
from personality_manager import PersonalityManager, safe_update_from_event
from prompt_builder import (
    build_auto_comment_prompt,
    build_chat_prompt,
    build_diary_prompt,
    summarize_recent_events,
)
from settings_store import load_settings, load_window_position, save_window_position, update_settings
from state_manager import StateManager
from rebirth_manager import RebirthManager
from skin_manager import SkinManager, resolve_skin_emoji
from ui.achievements_dialog import AchievementsDialog
from ui.diary_dialog import DiaryDialog
from ui.rebirth_dialog import RebirthDialog
from ui.memory_fragments_dialog import MemoryFragmentsDialog
from ui.personality_dialog import PersonalityDialog
from ui.settings_dialog import SettingsDialog
from ui.memory_dialog import MemoryDialog
from report_manager import ReportManager
from title_manager import TitleManager
from ui.report_dialog import ReportDialog
from ui.stats_dialog import StatsDialog
from ui.first_run_dialog import FirstRunDialog
from ui.chat_dialog import ChatDialog
from ui.theme import PET_BUBBLE_QSS, PET_CLOSE_QSS, apply_dialog_theme, badge, card, style_menu


class ReplyWorker(QObject):
    # Emits an LLMResult (structured), not a plain string.
    finished = Signal(object)

    def __init__(
        self,
        llm_client: LLMClient,
        prompt: str,
        max_tokens: int,
        personality: str,
        fallback_category: str,
    ) -> None:
        super().__init__()
        self.llm_client = llm_client
        self.prompt = prompt
        self.max_tokens = max_tokens
        self.personality = personality
        self.fallback_category = fallback_category

    @Slot()
    def run(self) -> None:
        self.finished.emit(
            self.llm_client.generate_pet_reply(
                self.prompt,
                max_tokens=self.max_tokens,
                personality=self.personality,
                fallback_category=self.fallback_category,
            )
        )


class PetWindow(QWidget):
    def __init__(
        self,
        db: MemoryDB,
        state_manager: StateManager,
        llm_client: LLMClient,
    ) -> None:
        super().__init__()
        self.db = db
        self.state_manager = state_manager
        self.llm_client = llm_client
        self.drag_position = QPoint()
        self.active_threads: list[QThread] = []
        self.active_workers: list[ReplyWorker] = []
        self.comment_in_flight = False
        self.diary_in_flight = False
        self.is_exiting = False
        self.status_dialog: QDialog | None = None
        self.diary_dialog: QDialog | None = None
        self.settings_dialog: SettingsDialog | None = None
        self.stats_dialog: StatsDialog | None = None
        self.achievement_dialog: AchievementsDialog | None = None
        self.personality_dialog: PersonalityDialog | None = None
        self.memory_dialog_instance: MemoryDialog | None = None
        self.report_dialog_instance: ReportDialog | None = None
        self.rebirth_dialog_instance: RebirthDialog | None = None
        self.memory_fragments_dialog_instance: MemoryFragmentsDialog | None = None
        self.chat_dialog_instance: ChatDialog | None = None
        self.rebirth_manager: RebirthManager | None = None
        self.skin_manager: SkinManager | None = None
        self._drag_active = False
        self._expression_timer: QTimer | None = None
        self._blink_timer: QTimer | None = None
        self.tray_icon: QSystemTrayIcon | None = None
        self.pending_auto_comment_category = "unknown"
        self.settings = load_settings()
        self.pet_name = str(self.settings.get("pet_name", PET_NAME))
        self.app_logger = get_app_logger()
        self.api_logger = get_api_logger()
        self.error_logger = get_error_logger()
        self.action_manager = ActionManager(self)
        self.behavior_engine = BehaviorEngine()
        self.memory_summarizer = MemorySummarizer(self.db)
        self.memory_policy = MemoryPolicy(self.db)
        self.personality_manager = PersonalityManager(self.db)
        try:
            self.personality_manager.ensure_profile()
        except Exception as exc:  # noqa: BLE001 - personality must never block startup
            self.error_logger.error(
                f"personality ensure failed: {type(exc).__name__}: {exc}"
            )
        self.achievement_manager = AchievementManager(self.db)
        try:
            self.achievement_manager.sync_definitions()
        except Exception as exc:  # noqa: BLE001 - achievements must never block startup
            self.error_logger.error(
                f"achievement sync failed: {type(exc).__name__}: {exc}"
            )

        # V0.8: title and report systems
        self.title_manager = TitleManager(self.db)
        try:
            self.title_manager.sync_title_definitions()
        except Exception as exc:
            self.error_logger.error(
                f"title sync failed: {type(exc).__name__}: {exc}"
            )
        self.report_manager = ReportManager(
            self.db,
            title_manager=self.title_manager,
            llm_client=self.llm_client,
            settings=self.settings,
        )

        self._setup_ui()
        self._setup_tray_icon()
        self._restore_or_move_to_default()
        if not bool(self.settings.get("first_run_completed", False)):
            QTimer.singleShot(100, self._show_first_run_dialog)

        self.comment_timer = QTimer(self)
        self.comment_timer.timeout.connect(self.generate_auto_comment)

        self.behavior_timer = QTimer(self)
        self.behavior_timer.timeout.connect(self.check_behavior_state)
        self.apply_runtime_settings(show_message=False)
        self.app_logger.info("application started")

        QTimer.singleShot(
            800,
            lambda: self.show_bubble(f"{self.pet_name} 已上线。别装没看见。"),
        )
        # One-time full achievement check so historical data can backfill unlocks.
        QTimer.singleShot(1500, lambda: self._check_achievements("app_started"))
        QTimer.singleShot(1800, lambda: self._update_personality("app_started"))
        # Initialize rebirth system on startup
        QTimer.singleShot(2000, self._init_rebirth_system)
        # Initialize V0.10 appearance system
        QTimer.singleShot(2500, self._init_appearance_system)

    def _init_appearance_system(self) -> None:
        try:
            skin_id = str(self.settings.get("skin_id", "default"))
            self.skin_manager = SkinManager(skin_id)
            self._expression_timer = QTimer(self)
            self._expression_timer.timeout.connect(self._update_expression)
            self._expression_timer.start(10000)
            self._update_expression()
            self._start_idle_animation()
            self.app_logger.info(f"appearance system initialized (skin={skin_id})")
        except Exception as exc:
            self.error_logger.error(f"appearance init failed: {type(exc).__name__}: {exc}")
            self.skin_manager = SkinManager("default")

    def _show_first_run_dialog(self) -> None:
        """Show the first-run setup wizard and apply settings."""
        try:
            dialog = FirstRunDialog(self)
            if dialog.exec():
                self.settings = load_settings()
                self.pet_name = str(self.settings.get("pet_name", "乱码兽"))
                # If user provided an API key, update the llm_client
                if dialog.api_key:
                    self.llm_client.api_key = dialog.api_key
                    from llm_client import OpenAI
                    if OpenAI is not None:
                        self.llm_client.client = OpenAI(
                            api_key=dialog.api_key,
                            base_url="https://api.deepseek.com",
                            timeout=20.0,
                            max_retries=0,
                        )
                    self.app_logger.info("API key configured via first run dialog")
                self.app_logger.info(f"first run completed: mode={dialog.setup_mode}")
        except Exception as exc:
            self.error_logger.error(f"first run dialog failed: {type(exc).__name__}: {exc}")

    def _update_expression(self) -> None:
        try:
            if not self.skin_manager:
                return
            pet_state = self.state_manager.get_state_dict()
            lifecycle_stage = None
            if self.rebirth_manager:
                try:
                    life = self.rebirth_manager.get_current_life()
                    if life:
                        lifecycle_stage = str(life.get("status", ""))
                except Exception:
                    pass
            emoji_name = "idle"
            if lifecycle_stage in ("fading", "decaying", "reborn"):
                emoji_name = lifecycle_stage
            elif int(pet_state.get("madness", 0)) >= 80:
                emoji_name = "crazy"
            elif int(pet_state.get("mood", 50)) >= 75:
                emoji_name = "happy"
            elif int(pet_state.get("mood", 50)) <= 25:
                emoji_name = "cold"
            elif int(pet_state.get("hunger", 0)) >= 80:
                emoji_name = "hungry"
            elif pet_state.get("personality") == "cold":
                emoji_name = "cold"
            elif pet_state.get("personality") == "crazy":
                emoji_name = "crazy"
            emoji = self.skin_manager.get_emoji(emoji_name)
            self.pet_label.setText(emoji)
        except Exception as exc:
            pass

    def _start_idle_animation(self) -> None:
        try:
            if not bool(self.settings.get("idle_animation_enabled", True)):
                return
            if self._blink_timer:
                self._blink_timer.stop()
            self._blink_timer = QTimer(self)
            self._blink_timer.timeout.connect(self._blink_step)
            self._blink_timer.start(4000)
        except Exception:
            pass

    def _blink_step(self) -> None:
        if not self.skin_manager or not bool(self.settings.get("idle_animation_enabled", True)):
            return
        if self.action_manager.is_playing or self._drag_active:
            return
        try:
            current = self.pet_label.text()
            if current and len(current) > 0:
                original = current
                self.pet_label.setText("\u25cf")
                QTimer.singleShot(150, lambda: self._restore_blink(original))
        except Exception:
            pass

    def _restore_blink(self, original: str) -> None:
        try:
            if self.isVisible() and not self.is_exiting:
                self.pet_label.setText(original or "\U0001f47e")
        except Exception:
            pass

    def _setup_ui(self) -> None:
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(260, 180)
        self.setContextMenuPolicy(Qt.DefaultContextMenu)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(7)

        self.close_button = QPushButton("×", self)
        self.close_button.setFixedSize(22, 22)
        self.close_button.setCursor(Qt.PointingHandCursor)
        self.close_button.setToolTip("退出饲养舱")
        self.close_button.setStyleSheet(PET_CLOSE_QSS)
        self.close_button.clicked.connect(self.exit_app)

        self.bubble = QLabel("正在观察人类行为……")
        self.bubble.setWordWrap(True)
        self.bubble.setAlignment(Qt.AlignCenter)
        self.bubble.setStyleSheet(PET_BUBBLE_QSS)
        root.addWidget(self.bubble)

        self.pet_frame = QFrame()
        self.pet_frame.setStyleSheet("background: transparent;")
        pet_layout = QVBoxLayout(self.pet_frame)
        pet_layout.setContentsMargins(0, 0, 0, 0)

        self.pet_label = QLabel("👾")
        self.pet_label.setAlignment(Qt.AlignCenter)
        self.pet_label.setFont(QFont("Segoe UI Emoji", 54))
        self.pet_label.setCursor(Qt.PointingHandCursor)
        self.pet_label.setToolTip("单击聊天，双击摸摸头，拖动搬家。")
        self.pet_label.setStyleSheet(
            "QLabel { background: rgba(12, 16, 24, 45); border-radius: 18px; }"
            "QLabel:hover { background: rgba(110, 231, 249, 35); }"
        )
        pet_layout.addWidget(self.pet_label)
        root.addWidget(self.pet_frame, stretch=1)
        self._position_close_button()

    def _setup_tray_icon(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        icon_path = app_paths.get_assets_dir() / "app.ico"
        icon = QIcon(str(icon_path)) if icon_path.exists() else QIcon()
        self.tray_icon = QSystemTrayIcon(icon, self)
        self.tray_icon.setToolTip(f"DesktopPetAI {self.pet_name}")

        menu = style_menu(QMenu(self))
        toggle_action = menu.addAction("显示/隐藏桌宠")
        comment_action = menu.addAction("立即吐槽")
        state_action = menu.addAction("查看状态")
        diary_action = menu.addAction("查看日记")
        settings_action = menu.addAction("设置")
        stats_action = menu.addAction("活动统计")
        achievements_action = menu.addAction("成就")
        personality_profile_action = menu.addAction("人格档案")
        memory_action = menu.addAction("记忆管理")
        report_action = menu.addAction("观察报告")
        rebirth_action = menu.addAction("轮回状态")
        fragments_action = menu.addAction("记忆碎片")
        menu.addSeparator()
        exit_action = menu.addAction("退出")

        toggle_action.triggered.connect(self.toggle_visibility)
        comment_action.triggered.connect(self.generate_auto_comment)
        state_action.triggered.connect(self.show_status_dialog)
        diary_action.triggered.connect(self.show_diary_dialog)
        settings_action.triggered.connect(self.open_settings_dialog)
        stats_action.triggered.connect(self.show_stats_dialog)
        achievements_action.triggered.connect(self.open_achievements_dialog)
        personality_profile_action.triggered.connect(self.open_personality_dialog)
        memory_action.triggered.connect(self.open_memory_dialog)
        report_action.triggered.connect(self.open_report_dialog)
        rebirth_action.triggered.connect(self.open_rebirth_dialog)
        fragments_action.triggered.connect(self.open_memory_fragments_dialog)
        exit_action.triggered.connect(self.exit_app)
        self.tray_icon.activated.connect(self._handle_tray_activated)
        self.tray_icon.setContextMenu(menu)
        self.tray_icon.show()

    def _handle_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.Trigger:
            self.toggle_visibility()

    def toggle_visibility(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()
            self.activateWindow()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._position_close_button()

    def _position_close_button(self) -> None:
        if hasattr(self, "close_button"):
            self.close_button.move(self.width() - self.close_button.width() - 6, 6)
            self.close_button.raise_()

    def _restore_or_move_to_default(self) -> None:
        saved_position = load_window_position()
        if saved_position and self._is_position_visible(saved_position[0], saved_position[1]):
            self.move(saved_position[0], saved_position[1])
            return
        self._move_to_bottom_right()

    def _is_position_visible(self, x: int, y: int) -> bool:
        point = QPoint(x, y)
        app = QApplication.instance()
        screens = app.screens() if app else [self.screen()]
        for screen in screens:
            if screen.availableGeometry().adjusted(-80, -80, 80, 80).contains(point):
                return True
        return False

    def _move_to_bottom_right(self) -> None:
        screen = self.screen().availableGeometry()
        x = screen.right() - self.width() - 40
        y = screen.bottom() - self.height() - 60
        self.move(max(screen.left(), x), max(screen.top(), y))

    def get_window_position(self) -> QPoint:
        return self.pos()

    def safe_move_to(self, x: int, y: int) -> None:
        app = QApplication.instance()
        screens = app.screens() if app else [self.screen()]
        target_screen = self.screen() or (screens[0] if screens else None)
        for screen in screens:
            if screen.availableGeometry().adjusted(-80, -80, 80, 80).contains(QPoint(x, y)):
                target_screen = screen
                break
        if target_screen is None:
            self.move(x, y)
            return
        geometry = target_screen.availableGeometry()
        safe_x = max(geometry.left(), min(x, geometry.right() - self.width()))
        safe_y = max(geometry.top(), min(y, geometry.bottom() - self.height()))
        self.move(safe_x, safe_y)

    def get_pet_emoji(self) -> str:
        return self.pet_label.text()

    def set_pet_emoji(self, emoji: str) -> None:
        self.pet_label.setText(emoji or "👾")

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and bool(self.settings.get("interaction_effects_enabled", True)):
            self.handle_nurture_interaction("pat")
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.drag_position = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            self._drag_active = True
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.LeftButton and self._drag_active:
            self.move(event.globalPosition().toPoint() - self.drag_position)
            if bool(self.settings.get("interaction_effects_enabled", True)) and self.skin_manager and not self.action_manager.is_playing:
                try:
                    self.pet_label.setText(self.skin_manager.get_emoji("angry"))
                except Exception:
                    pass
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_active = False
            QTimer.singleShot(300, self._update_expression)
            moved_distance = (
                event.globalPosition().toPoint()
                - self.frameGeometry().topLeft()
                - self.drag_position
            ).manhattanLength()
            if moved_distance < 4:
                self.open_chat_dialog()
            else:
                self._save_current_position()
                QTimer.singleShot(1200, self._update_expression)
            event.accept()

    def contextMenuEvent(self, event) -> None:
        menu = style_menu(QMenu(self))
        chat_action = menu.addAction("💬 聊天")
        comment_action = menu.addAction("⚡ 立即吐槽")
        feed_action = menu.addAction("🍬 喂它一下")
        pat_action = menu.addAction("✋ 摸摸头")
        state_action = menu.addAction("📟 状态卡片")
        settings_action = menu.addAction("⚙ 设置")
        menu.addSeparator()
        write_diary_action = menu.addAction("✍ 写今日记")
        view_diary_action = menu.addAction("📓 查看日记")
        report_context_action = menu.addAction("📊 观察报告")
        achievements_action = menu.addAction("🏆 成就")
        personality_profile_action = menu.addAction("🧬 人格档案")
        personality_action = menu.addAction("🎭 人格模式")
        memory_context_action = menu.addAction("🧠 记忆管理")
        stats_action = menu.addAction("📈 活动统计")
        menu.addSeparator()
        rebirth_context_action = menu.addAction("🗃 轮回档案")
        fragments_context_action = menu.addAction("🔐 记忆碎片")

        nurture_menu = menu.addMenu("养成互动")
        style_menu(nurture_menu)
        for label, interaction_type in (
            ("喂它", "feed"),
            ("摸摸头", "pat"),
            ("安抚它", "comfort"),
            ("惹它一下", "annoy"),
            ("让它睡觉", "sleep"),
            ("叫醒它", "wake"),
        ):
            action = nurture_menu.addAction(label)
            action.setData(f"interaction:{interaction_type}")

        test_menu = menu.addMenu("测试动作")
        style_menu(test_menu)
        for label, action_name in (
            ("Test Jump", "jump"),
            ("Test Shake", "shake"),
            ("Test Sleep", "sleep"),
            ("Test Crazy", "crazy_spin"),
        ):
            action = test_menu.addAction(label)
            action.setData(f"action:{action_name}")

        menu.addSeparator()
        exit_action = menu.addAction("退出")

        selected = menu.exec(event.globalPos())
        selected_data = selected.data() if selected else None
        if isinstance(selected_data, str) and selected_data.startswith("interaction:"):
            self.handle_nurture_interaction(selected_data.removeprefix("interaction:"))
        elif isinstance(selected_data, str) and selected_data.startswith("action:"):
            action_name = selected_data.removeprefix("action:")
            self.action_manager.play_action(action_name, "manual_test")
            self.db.save_behavior_event(
                event_type="action_played",
                action_name=action_name,
                speech_category="action_played",
                reason="manual_test",
                state_delta={},
                state_snapshot=self.state_manager.get_state_dict(),
            )
        elif selected == chat_action:
            self.open_chat_dialog()
        elif selected == comment_action:
            self.generate_auto_comment()
        elif selected == feed_action:
            self.handle_nurture_interaction("feed")
        elif selected == pat_action:
            self.handle_nurture_interaction("pat")
        elif selected == state_action:
            self.show_status_dialog()
        elif selected == write_diary_action:
            self.write_today_diary()
        elif selected == view_diary_action:
            self.show_diary_dialog()
        elif selected == personality_action:
            personality = self._current_personality(self.state_manager.get_state_dict())
            self.show_placeholder("人格模式", f"当前人格：{personality}")
        elif selected == settings_action:
            self.open_settings_dialog()
        elif selected == stats_action:
            self.show_stats_dialog()
        elif selected == achievements_action:
            self.open_achievements_dialog()
        elif selected == personality_profile_action:
            self.open_personality_dialog()
        elif selected == memory_context_action:
            self.open_memory_dialog()
        elif selected == report_context_action:
            self.open_report_dialog()
        elif selected == rebirth_context_action:
            self.open_rebirth_dialog()
        elif selected == fragments_context_action:
            self.open_memory_fragments_dialog()
        elif selected == exit_action:
            self.exit_app()

    def show_bubble(self, text: str) -> None:
        self.bubble.setText(text.strip() or "…")

    def show_placeholder(self, title: str, message: str) -> None:
        QMessageBox.information(self, title, message)

    def open_settings_dialog(self) -> None:
        if self.settings_dialog is not None:
            self.settings_dialog.raise_()
            self.settings_dialog.activateWindow()
            return
        dialog = SettingsDialog(self.settings, self)
        self.settings_dialog = dialog
        dialog.settings_saved.connect(self.handle_settings_saved)
        dialog.destroyed.connect(lambda: setattr(self, "settings_dialog", None))
        dialog.show()

    def handle_settings_saved(self, values: dict) -> None:
        try:
            old_fallback_only = bool(self.settings.get("fallback_only", False))
            self.settings = update_settings(values)
            self.apply_runtime_settings(show_message=True)
            if bool(self.settings.get("fallback_only", False)) and not old_fallback_only:
                self._update_personality("fallback_only", {"reason": "settings_changed"})
            if self.chat_dialog_instance is not None:
                self.chat_dialog_instance.set_fallback_only(bool(self.settings.get("fallback_only", False)))
            self._check_achievements("settings_changed")
        except Exception as exc:
            print(f"[Settings] Save failed: {type(exc).__name__}: {exc}")
            self.error_logger.error(f"settings save failed: {type(exc).__name__}: {exc}")
            QMessageBox.warning(self, "设置保存失败", "设置没有保存成功，请查看调试窗口。")

    def apply_runtime_settings(self, show_message: bool = False) -> None:
        self.pet_name = str(self.settings.get("pet_name", PET_NAME) or PET_NAME)
        self.setWindowTitle(self.pet_name)
        if self.tray_icon:
            self.tray_icon.setToolTip(f"DesktopPetAI {self.pet_name}")

        flags = Qt.FramelessWindowHint | Qt.Tool
        if bool(self.settings.get("always_on_top", True)):
            flags |= Qt.WindowStaysOnTopHint
        was_visible = self.isVisible()
        self.setWindowFlags(flags)
        if was_visible:
            self.show()
            self.raise_()

        self.setWindowOpacity(float(self.settings.get("opacity", 1.0)))
        self.apply_pet_size(str(self.settings.get("pet_size", "medium")))
        self.sync_timers_from_settings()
        self.app_logger.info(
            "runtime settings applied: "
            f"always_on_top={bool(self.settings.get('always_on_top', True))}, "
            f"opacity={float(self.settings.get('opacity', 1.0)):.2f}, "
            f"pet_size={self.settings.get('pet_size', 'medium')}, "
            f"proactive={bool(self.settings.get('enable_proactive_comment', True))}, "
            f"interval_ms={int(self.settings.get('proactive_interval_ms', AUTO_COMMENT_INTERVAL_MS))}, "
            f"fallback_only={bool(self.settings.get('fallback_only', False))}, "
            f"behavior_engine={bool(self.settings.get('enable_behavior_engine', True))}, "
            f"personality_growth={bool(self.settings.get('personality_growth_enabled', True))}"
        )
        if show_message:
            self.show_bubble("设置已保存。乱码兽的参数发生了可疑变化。")

    def apply_pet_size(self, pet_size: str) -> None:
        size_map = {
            "small": (220, 150, 44),
            "medium": (260, 180, 54),
            "large": (320, 220, 72),
        }
        width, height, font_size = size_map.get(pet_size, size_map["medium"])
        current_position = self.pos()
        self.setFixedSize(width, height)
        self.pet_label.setFont(QFont("Segoe UI Emoji", font_size))
        self._position_close_button()
        self.safe_move_to(current_position.x(), current_position.y())

    def sync_timers_from_settings(self) -> None:
        if bool(self.settings.get("enable_proactive_comment", True)):
            interval = int(self.settings.get("proactive_interval_ms", AUTO_COMMENT_INTERVAL_MS))
            self.comment_timer.start(max(5000, interval))
        else:
            self.comment_timer.stop()

        if bool(self.settings.get("enable_behavior_engine", True)):
            self.behavior_timer.start(60000)
        else:
            self.behavior_timer.stop()

    def handle_nurture_interaction(self, interaction_type: str) -> None:
        if self.is_exiting:
            return
        result = self.state_manager.apply_interaction(interaction_type)
        self.db.save_interaction_event(
            result["interaction_type"],
            result["state_delta"],
            result["state"],
        )
        self.db.save_behavior_event(
            event_type="user_interaction",
            action_name=str(result["action_name"]),
            speech_category="user_interaction",
            reason=f"interaction:{interaction_type}",
            state_delta=result["state_delta"],
            state_snapshot=result["state"],
        )
        self.show_bubble(str(result["message"]))
        self.action_manager.play_action(str(result["action_name"]), f"interaction:{interaction_type}")
        self._update_personality(
            "user_interaction",
            {"interaction_type": interaction_type},
        )
        self._check_achievements("interaction")

    def check_behavior_state(self) -> None:
        if (
            self.is_exiting
            or not self.isVisible()
            or not bool(self.settings.get("enable_behavior_engine", True))
        ):
            return
        state = self.state_manager.get_state_dict()
        decision = self.behavior_engine.decide_from_state(state)
        if decision is None:
            decision = self.behavior_engine.decide_for_idle(self._idle_minutes(state))
        if decision is not None:
            self.apply_behavior_decision(decision, show_speech=True)

    def apply_behavior_decision(
        self,
        decision: BehaviorDecision,
        show_speech: bool = False,
        event_type: str = "state_changed",
    ) -> None:
        if self.is_exiting:
            return
        if not bool(self.settings.get("enable_behavior_engine", True)):
            return
        applied_delta = {}
        if decision.state_delta:
            applied_delta = self.state_manager.apply_delta(decision.state_delta)
        state = self.state_manager.get_state_dict()
        self.db.save_behavior_event(
            event_type=event_type,
            action_name=decision.action_name,
            speech_category=decision.speech_category,
            reason=decision.reason,
            state_delta=applied_delta,
            state_snapshot=state,
        )
        if show_speech:
            self.show_bubble(
                get_fallback_line(
                    category=decision.speech_category,
                    personality=self._current_personality(state),
                )
            )
        self.action_manager.play_action(decision.action_name, decision.reason)

    @staticmethod
    def _idle_minutes(state: dict) -> int:
        raw_time = state.get("last_interaction_at")
        if not raw_time:
            return 0
        try:
            last_interaction = datetime.fromisoformat(str(raw_time))
        except ValueError:
            return 0
        return max(0, int((datetime.now() - last_interaction).total_seconds() // 60))

    def show_status_dialog(self) -> None:
        state = self.state_manager.get_state_dict()
        activity = get_current_activity()
        personality = self._current_personality(state)
        lifecycle_stage = "normal"
        if self.rebirth_manager:
            try:
                life = self.rebirth_manager.get_current_life()
                if life:
                    lifecycle_stage = str(life.get("status", "normal"))
            except Exception:
                lifecycle_stage = "normal"

        dialog = QDialog(self)
        self.status_dialog = dialog
        dialog.setWindowTitle("乱码兽状态卡片")
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.setMinimumWidth(430)
        apply_dialog_theme(dialog)
        dialog.destroyed.connect(lambda: setattr(self, "status_dialog", None))

        root = QVBoxLayout(dialog)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.addWidget(badge(f"人格 {state.get('personality', personality)}", "purple"))
        header.addWidget(badge(f"活动 {activity.get('app_category', 'unknown')}", "cyan"))
        header.addStretch(1)
        root.addLayout(header)

        bars = card()
        form = QFormLayout(bars)
        form.setContentsMargins(14, 14, 14, 14)
        form.setSpacing(10)
        for label, key in (
            ("🍙 饥饿", "hunger"),
            ("💗 心情", "mood"),
            ("🤝 亲密", "intimacy"),
            ("⚠ 发疯", "madness"),
        ):
            value = self._clamp_status_value(state.get(key, 0))
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(value)
            bar.setFormat(f"{value}/100")
            if key == "madness" and value >= 70:
                bar.setStyleSheet(
                    "QProgressBar::chunk { background: #ff5c8a; }"
                )
            form.addRow(label, bar)
        root.addWidget(bars)

        info = card()
        info_form = QFormLayout(info)
        info_form.setContentsMargins(14, 14, 14, 14)
        info_form.setSpacing(9)
        rows = {
            "当前人格": state.get("personality", personality),
            "生命阶段": lifecycle_stage,
            "今日互动": self.db.get_today_summary().get("interaction_count", 0),
            "最近更新": self.state_manager.get_last_update(),
        }
        for label, value in rows.items():
            value_label = QLabel(str(value))
            value_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            info_form.addRow(label, value_label)
        root.addWidget(info)

        dialog.show()

    def show_diary_dialog(self) -> None:
        if self.diary_dialog is not None:
            self.diary_dialog.raise_()
            self.diary_dialog.activateWindow()
            return
        dialog = DiaryDialog(self.db, self)
        self.diary_dialog = dialog
        dialog.destroyed.connect(lambda: setattr(self, "diary_dialog", None))
        dialog.show()

    def show_stats_dialog(self) -> None:
        if self.stats_dialog is not None:
            self.stats_dialog.raise_()
            self.stats_dialog.activateWindow()
            return
        dialog = StatsDialog(self.db, self.state_manager.get_state_dict(), self)
        self.stats_dialog = dialog
        dialog.destroyed.connect(lambda: setattr(self, "stats_dialog", None))
        dialog.show()

    def open_achievements_dialog(self) -> None:
        # Backfill + bubble any newly discovered unlocks before showing the page.
        self._check_achievements("open_achievements")
        if self.achievement_dialog is not None:
            self.achievement_dialog.raise_()
            self.achievement_dialog.activateWindow()
            return
        dialog = AchievementsDialog(self.achievement_manager, self)
        self.achievement_dialog = dialog
        dialog.destroyed.connect(lambda: setattr(self, "achievement_dialog", None))
        dialog.show()

    def open_personality_dialog(self) -> None:
        if self.personality_dialog is not None:
            self.personality_dialog.raise_()
            self.personality_dialog.activateWindow()
            return
        try:
            self.personality_manager.ensure_profile()
        except Exception as exc:  # noqa: BLE001
            self.error_logger.error(
                f"personality dialog prepare failed: {type(exc).__name__}: {exc}"
            )
            QMessageBox.warning(self, "人格档案", "人格档案暂时无法打开，请查看日志。")
            return
        dialog = PersonalityDialog(self.personality_manager, self)
        self.personality_dialog = dialog
        dialog.destroyed.connect(lambda: setattr(self, "personality_dialog", None))
        dialog.show()

    def open_report_dialog(self) -> None:
        """Open the report dialog. Safe to call repeatedly."""
        if self.report_dialog_instance is not None:
            self.report_dialog_instance.raise_()
            self.report_dialog_instance.activateWindow()
            return
        dialog = ReportDialog(
            self.db, self.report_manager,
            self.title_manager, self.settings, self,
        )
        self.report_dialog_instance = dialog
        dialog.destroyed.connect(lambda: setattr(self, "report_dialog_instance", None))
        dialog.show()

    def _init_rebirth_system(self) -> None:
        """Initialize rebirth manager and check lifecycle if enabled."""
        try:
            rebirth_enabled = bool(self.settings.get("rebirth_enabled", True))
            if not rebirth_enabled:
                self.app_logger.info("rebirth system disabled by settings")
                return
            self.rebirth_manager = RebirthManager(self.db)
            self.rebirth_manager.get_or_create_current_life()
            self.rebirth_manager.update_lifecycle_stage()
            self.app_logger.info("rebirth system initialized")
        except Exception as exc:
            self.error_logger.error(f"rebirth system init failed: {type(exc).__name__}: {exc}")

    def open_rebirth_dialog(self) -> None:
        """Open the rebirth status dialog."""
        if self.rebirth_dialog_instance is None or not self.rebirth_dialog_instance.isVisible():
            self.rebirth_dialog_instance = RebirthDialog(self.db, self)
            self.rebirth_dialog_instance.show()
        else:
            self.rebirth_dialog_instance.raise_()

    def open_memory_fragments_dialog(self) -> None:
        """Open the memory fragments dialog."""
        if self.memory_fragments_dialog_instance is None or not self.memory_fragments_dialog_instance.isVisible():
            self.memory_fragments_dialog_instance = MemoryFragmentsDialog(self.db, self)
            self.memory_fragments_dialog_instance.show()
        else:
            self.memory_fragments_dialog_instance.raise_()

    def open_memory_dialog(self) -> None:
        """Open the memory management dialog. Safe to call repeatedly."""
        if self.memory_dialog_instance is not None:
            self.memory_dialog_instance.raise_()
            self.memory_dialog_instance.activateWindow()
            return
        try:
            self.memory_policy.dedupe_memories()
            self.memory_policy.trim_memories()
        except Exception as exc:
            self.error_logger.error(
                f"memory maintenance before dialog failed: {type(exc).__name__}: {exc}"
            )
        dialog = MemoryDialog(self.db, self.settings, self)
        self.memory_dialog_instance = dialog
        dialog.destroyed.connect(lambda: setattr(self, "memory_dialog_instance", None))
        dialog.show()

    def _personality_prompt_context(self) -> dict:
        try:
            return self.personality_manager.build_prompt_context()
        except Exception as exc:  # noqa: BLE001
            self.error_logger.error(
                f"personality prompt context failed: {type(exc).__name__}: {exc}"
            )
            return {}

    def _update_personality(
        self,
        event_type: str,
        metadata: dict | None = None,
    ) -> None:
        if self.is_exiting:
            return
        if not bool(self.settings.get("personality_growth_enabled", True)):
            return
        safe_update_from_event(self.personality_manager, event_type, metadata)

    def _personality_event_from_llm_result(self, result: LLMResult) -> str:
        if result.ok and result.source == "api":
            return "api_success"
        return str(result.error_type or "network_error")

    def _on_personality_changed(self) -> None:
        """Generate a personality-type memory if personality changed."""
        if not bool(self.settings.get("memory_enabled", True)):
            return
        if not bool(self.settings.get("personality_growth_enabled", True)):
            return
        try:
            profile = self.personality_manager.get_profile()
            self.memory_policy.add_memory_safely(
                memory_type="personality",
                content=f"人格状态: 说话风格={profile.speech_style}",
                importance=50,
                source_type="personality",
                source_id="auto",
            )
        except Exception as exc:
            self.error_logger.error(f"personality memory failed: {type(exc).__name__}: {exc}")

    def _check_achievements(self, source: str) -> None:
        """Evaluate achievements after a meaningful event. Never breaks the app.

        Achievement checks are fully local and require no API access.
        """
        if self.is_exiting:
            return
        try:
            unlocks = self.achievement_manager.evaluate_on_event(source)
        except Exception as exc:  # noqa: BLE001
            self.error_logger.error(
                f"achievement check failed ({source}): {type(exc).__name__}: {exc}"
            )
            return
        self._handle_achievement_unlocks(unlocks)

    def _handle_achievement_unlocks(self, unlocks: list) -> None:
        if not unlocks or self.is_exiting:
            return
        for unlock in unlocks:
            self._update_personality(
                "achievement_unlocked",
                {"achievement_id": getattr(unlock, "achievement_id", "unknown")},
            )
            if bool(self.settings.get("memory_enabled", True)):
                self._on_achievement_unlocked_generate_memory(
                    getattr(unlock, "achievement_id", "unknown"),
                    getattr(unlock, "title", "未知成就"),
                )
        # Behavior event is already recorded inside the manager; here we only
        # play a light action and show (queued, capped) bubbles.
        try:
            first = unlocks[0]
            decision = self.behavior_engine.decide_for_achievement_unlock(first.is_hidden)
            self.action_manager.play_action(decision.action_name, "achievement_unlocked")
        except Exception as exc:  # noqa: BLE001
            self.error_logger.error(
                f"achievement action failed: {type(exc).__name__}: {exc}"
            )
        # Show at most the first 3 unlocks, staggered, without blocking the UI.
        delay = 1600
        for unlock in unlocks[:3]:
            QTimer.singleShot(
                delay, lambda u=unlock: self._show_achievement_bubble(u)
            )
            delay += 2600

    def _show_achievement_bubble(self, unlock) -> None:
        if self.is_exiting:
            return
        try:
            self.show_bubble(self.achievement_manager.pop_line(unlock))
        except Exception as exc:  # noqa: BLE001
            self.error_logger.error(
                f"achievement bubble failed: {type(exc).__name__}: {exc}"
            )

    @staticmethod
    def _format_diary_entries(entries: list[dict]) -> str:
        if not entries:
            return "还没有日记。右键选择“写今日记”来生成第一篇。"
        parts = []
        for entry in entries:
            parts.append(
                "\n".join(
                    [
                        f"{entry.get('created_at', '')}  {entry.get('personality', 'normal')}",
                        f"mood={entry.get('mood')} intimacy={entry.get('intimacy')} madness={entry.get('madness')}",
                        str(entry.get("content", "")),
                    ]
                )
            )
        return "\n\n---\n\n".join(parts)

    @staticmethod
    def _clamp_status_value(value: int) -> int:
        try:
            number = int(value)
        except (TypeError, ValueError):
            number = 0
        return max(0, min(100, number))

    def _format_percent(self, value: int) -> str:
        return f"{self._clamp_status_value(value)}/100"

    def _current_personality(self, state: dict) -> str:
        return str(
            state.get("personality")
            or self.settings.get("default_personality")
            or "normal"
        )

    def open_chat_dialog(self) -> None:
        if self.chat_dialog_instance is not None:
            self.chat_dialog_instance.set_fallback_only(bool(self.settings.get("fallback_only", False)))
            self.chat_dialog_instance.raise_()
            self.chat_dialog_instance.activateWindow()
            return

        dialog = ChatDialog(
            self.pet_name,
            fallback_only=bool(self.settings.get("fallback_only", False)),
            parent=self,
        )
        self.chat_dialog_instance = dialog
        dialog.message_submitted.connect(self._send_chat_message)
        dialog.destroyed.connect(lambda: setattr(self, "chat_dialog_instance", None))
        try:
            for row in reversed(self.db.get_recent_chat_messages(limit=20)):
                dialog.add_message(
                    str(row.get("role", "")),
                    str(row.get("content", "")),
                    str(row.get("created_at", "")),
                )
        except Exception as exc:  # noqa: BLE001 - chat history is optional UI sugar
            self.error_logger.error(f"chat history load failed: {type(exc).__name__}: {exc}")
        dialog.show()

    def _send_chat_message(self, user_message: str) -> None:
        user_message = user_message.strip()
        if not user_message:
            return

        self.db.save_chat_message("user", user_message)
        self.state_manager.update_by_chat()
        self.show_bubble(f"你：{user_message}")
        if self.chat_dialog_instance is not None:
            self.chat_dialog_instance.add_message("user", user_message)
            self.chat_dialog_instance.set_typing(True)

        activity = get_current_activity()
        recent_summary = summarize_recent_events(self.db.get_recent_events())
        prompt = build_chat_prompt(
            user_message=user_message,
            app_category=activity["app_category"],
            pet_state=self.state_manager.get_state_dict(),
            recent_events_summary=recent_summary,
            long_term_memories=self.db.get_high_value_memories(),
            personality_context=self._personality_prompt_context(),
        )
        self._run_llm(
            prompt,
            self._handle_chat_reply,
            max_tokens=240,
            fallback_category="ignored",
        )

    def generate_auto_comment(self) -> None:
        if self.is_exiting:
            return
        if self.comment_in_flight:
            return
        self.comment_in_flight = True

        activity = get_current_activity()
        app_category = activity["app_category"]
        self.pending_auto_comment_category = app_category
        self.state_manager.update_by_activity(app_category, datetime.now())
        self.db.save_activity_event(
            active_app=activity["active_app"],
            app_category=app_category,
            sanitized_title=activity["window_title"],
        )
        self._update_personality(
            "activity_category",
            {"app_category": app_category},
        )

        recent_summary = summarize_recent_events(self.db.get_recent_events())
        prompt = build_auto_comment_prompt(
            app_category=app_category,
            pet_state=self.state_manager.get_state_dict(),
            recent_events_summary=recent_summary,
            long_term_memories=self.db.get_high_value_memories(),
            personality_context=self._personality_prompt_context(),
        )
        self._run_llm(
            prompt,
            self._handle_auto_comment,
            max_tokens=120,
            fallback_category="proactive_roast",
        )

    def write_today_diary(self) -> None:
        if self.is_exiting:
            return
        if self.diary_in_flight:
            self.show_bubble("日记正在生成中。别催，墨水也会有脾气。")
            return
        self.diary_in_flight = True
        self.show_bubble("正在写今日记...")
        state = self.state_manager.get_state_dict()
        prompt = build_diary_prompt(
            today_events=self.db.get_today_events(),
            today_chats=self.db.get_recent_chat_messages(),
            pet_state=state,
            recent_proactive_comments=self.db.get_recent_proactive_comments(),
            long_term_memories=self.db.get_high_value_memories(),
            personality_context=self._personality_prompt_context(),
        )
        self._run_llm(
            prompt,
            self._handle_diary_reply,
            max_tokens=800,
            fallback_category="ignored",
        )

    def _run_llm(
        self,
        prompt: str,
        callback,
        max_tokens: int,
        fallback_category: str,
    ) -> None:
        if self.is_exiting:
            return
        if bool(self.settings.get("fallback_only", False)):
            # Route through the client so the LLMResult is built in one place
            # (logs "fallback_only enabled, skip api request", makes no request).
            personality = self._current_personality(self.state_manager.get_state_dict())
            result = self.llm_client.generate_pet_reply(
                prompt,
                max_tokens=max_tokens,
                personality=personality,
                fallback_category=fallback_category,
                fallback_only=True,
            )
            QTimer.singleShot(0, lambda: callback(result))
            return
        thread = QThread(self)
        personality = str(self.state_manager.get_state_dict().get("personality", "normal"))
        worker = ReplyWorker(
            self.llm_client,
            prompt,
            max_tokens,
            personality,
            fallback_category,
        )
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.finished.connect(callback)
        worker.finished.connect(thread.quit)
        worker.finished.connect(lambda: self._cleanup_worker(worker))
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(lambda: self._cleanup_thread(thread))
        self.active_threads.append(thread)
        self.active_workers.append(worker)
        thread.start()

    def _react_to_llm_result(self, result: LLMResult, context: str) -> None:
        """Drive a behavior decision from the structured LLMResult."""
        decision = self.behavior_engine.decide_from_llm_result(result, context)
        event_type = self.behavior_engine.event_type_for_result(result)
        self.apply_behavior_decision(decision, show_speech=False, event_type=event_type)
        self._update_personality(self._personality_event_from_llm_result(result))

    @Slot(object)
    def _handle_chat_reply(self, result: LLMResult) -> None:
        if self.is_exiting:
            return
        self._react_to_llm_result(result, "chat")
        self.db.save_chat_message("assistant", result.content)
        if self.chat_dialog_instance is not None:
            self.chat_dialog_instance.add_message("assistant", result.content)
            self.chat_dialog_instance.set_typing(False)
        self._try_update_long_term_memory("chat")
        self.show_bubble(result.content)
        self._check_achievements("chat_completed")

    @Slot(object)
    def _handle_auto_comment(self, result: LLMResult) -> None:
        self.comment_in_flight = False
        if self.is_exiting:
            return
        self._react_to_llm_result(result, "auto_comment")
        state = self.state_manager.get_state_dict()
        self.db.save_proactive_comment(
            result.content,
            self.pending_auto_comment_category,
            self._current_personality(state),
        )
        self.show_bubble(result.content)
        self._check_achievements("auto_comment")

    @Slot(object)
    def _handle_diary_reply(self, result: LLMResult) -> None:
        self.diary_in_flight = False
        if self.is_exiting:
            return
        state = self.state_manager.get_state_dict()
        content = result.content
        # A real API failure (not fallback_only / missing_api_key) → build a
        # richer local diary instead of storing the short fallback line.
        if not (result.ok and result.source == "api"):
            self._react_to_llm_result(result, "diary")
            state = self.state_manager.get_state_dict()
            if result.error_type not in ("fallback_only", "missing_api_key"):
                content = self._build_fallback_diary(result.content, state)
        else:
            self._react_to_llm_result(result, "diary")
        self.db.save_diary_entry(content, state)
        self.db.save_diary(date.today().isoformat(), content)
        self._try_update_long_term_memory("diary", content, state)
        self.show_bubble("今日记写好了。别问，问就是我文采过载。")
        self._check_achievements("diary_generated")

    def _try_update_long_term_memory(
        self,
        source: str,
        content: str = "",
        state: dict | None = None,
    ) -> None:
        try:
            if not bool(self.settings.get("memory_enabled", True)):
                return
            if source == "chat":
                self.memory_summarizer.maybe_summarize_recent_chat()
            elif source == "diary":
                self.memory_summarizer.summarize_diary(
                    content,
                    state or self.state_manager.get_state_dict(),
                )
                self.memory_summarizer.summarize_activity_pattern()
                self.memory_summarizer.summarize_interactions()
                self.memory_summarizer.maintain_memories()
        except Exception as exc:
            print(f"[MemorySummarizer] skipped: {type(exc).__name__}: {exc}")
            self.error_logger.error(f"memory summarizer skipped: {type(exc).__name__}: {exc}")

    def _on_achievement_unlocked_generate_memory(self, achievement_id: str, title: str) -> None:
        """Generate a memory for an achievement unlock. Deduplicated internally."""
        if not bool(self.settings.get("memory_enabled", True)):
            return
        try:
            self.memory_policy.add_memory_safely(
                memory_type="achievement",
                content=f"解锁成就: {title}",
                importance=60,
                source_type="achievement",
                source_id=achievement_id,
            )
        except Exception as exc:
            self.error_logger.error(f"achievement memory failed: {type(exc).__name__}: {exc}")

    def _build_fallback_diary(self, reason: str, state: dict) -> str:
        categories = [item.get("app_category", "unknown") for item in self.db.get_today_events()]
        unique_categories = ", ".join(dict.fromkeys(categories)) or "unknown"
        return (
            f"{date.today().isoformat()}，{self.pet_name} 本地日记："
            f"今天观测到的应用分类有 {unique_categories}。"
            f"状态为 hunger={state.get('hunger')}、mood={state.get('mood')}、"
            f"intimacy={state.get('intimacy')}、madness={state.get('madness')}，"
            f"人格是 {state.get('personality')}。"
            f"云端日记没写成，原因摘要：{reason[:60]}。"
            "但本兽依然记录：宿主还没彻底报废，明天继续盯。"
        )

    def _save_current_position(self) -> None:
        save_window_position(self.x(), self.y())

    def _cleanup_thread(self, thread: QThread) -> None:
        if thread in self.active_threads:
            self.active_threads.remove(thread)
        thread.deleteLater()
        if self.is_exiting:
            self._quit_when_threads_done()

    def _cleanup_worker(self, worker: ReplyWorker) -> None:
        if worker in self.active_workers:
            self.active_workers.remove(worker)

    def exit_app(self) -> None:
        if self.is_exiting:
            return
        self.is_exiting = True
        self.app_logger.info("application exiting")
        self._save_current_position()
        if hasattr(self, "comment_timer"):
            self.comment_timer.stop()
        if hasattr(self, "behavior_timer"):
            self.behavior_timer.stop()
        if hasattr(self, "action_manager"):
            self.action_manager.stop(restore=False)

        self.close_button.setEnabled(False)
        self.show_bubble("正在退出...")
        if self.tray_icon:
            self.tray_icon.hide()

        if self.active_threads:
            for thread in list(self.active_threads):
                thread.requestInterruption()
                thread.quit()
            QTimer.singleShot(1500, self._force_quit_if_needed)
            self._quit_when_threads_done()
            return

        self._quit_now()

    def closeEvent(self, event) -> None:
        self._save_current_position()
        super().closeEvent(event)

    def _quit_when_threads_done(self) -> None:
        if self.is_exiting and not self.active_threads:
            self._quit_now()

    def _force_quit_if_needed(self) -> None:
        for thread in list(self.active_threads):
            if thread.isRunning():
                thread.terminate()
                thread.wait(500)
        self.active_threads.clear()
        self.active_workers.clear()
        self._quit_now()

    def _quit_now(self) -> None:
        app = QApplication.instance()
        if app:
            app.quit()
        else:
            self.close()
