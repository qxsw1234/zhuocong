from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from settings_store import (
    DEFAULT_SETTINGS,
    PERSONALITY_OPTIONS,
    PET_SIZE_OPTIONS,
    PROACTIVE_INTERVAL_OPTIONS,
)
from ui.theme import COLORS, apply_dialog_theme, badge, card, section_title


INTERVAL_LABELS = {
    30000: "30 秒",
    60000: "1 分钟",
    300000: "5 分钟",
    600000: "10 分钟",
}

PET_SIZE_LABELS = {
    "small": "小",
    "medium": "中",
    "large": "大",
}

PERSONALITY_LABELS = {
    "normal": "normal 普通",
    "chuunibyou": "chuunibyou 中二",
    "tsundere": "tsundere 傲娇",
    "cold": "cold 冷淡",
    "crazy": "crazy 发疯",
}


class SettingsDialog(QDialog):
    settings_saved = Signal(dict)

    def __init__(self, settings: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.settings = {**DEFAULT_SETTINGS, **settings}
        self._pending_skin_id: str | None = None
        self.setWindowTitle("乱码兽设置")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setMinimumSize(560, 660)
        apply_dialog_theme(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        title = section_title(
            "饲养舱控制台",
            "这些设置保存在本地 data/settings.json，不会写入 .env。关键开关保持直白，不和你玩谜语。",
        )
        header.addWidget(title, stretch=1)
        header.addWidget(badge("本地优先", "green"))
        root.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        self.body_layout = QVBoxLayout(body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(12)
        scroll.setWidget(body)
        root.addWidget(scroll, stretch=1)

        self._build_basic_section()
        self._build_api_section()
        self._build_behavior_section()
        self._build_privacy_section()
        self._build_rebirth_section()
        self._build_appearance_section()
        self.body_layout.addStretch(1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _add_section(self, title: str, note: str) -> QFormLayout:
        frame = card()
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)
        layout.addWidget(section_title(title, note))
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft)
        form.setFormAlignment(Qt.AlignTop)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        layout.addLayout(form)
        self.body_layout.addWidget(frame)
        return form

    @staticmethod
    def _add_setting(form: QFormLayout, title: str, note: str, control: QWidget) -> None:
        label = QLabel(f"{title}\n{note}")
        label.setWordWrap(True)
        label.setStyleSheet(f"color: {COLORS['muted']};")
        control.setMinimumWidth(220)
        form.addRow(label, control)

    def _build_basic_section(self) -> None:
        form = self._add_section("基础设置", "名字、窗口层级和尺寸。这里决定乱码兽蹲在桌面的姿势。")
        self.pet_name_input = QLineEdit(str(self.settings.get("pet_name", "乱码兽")))
        self._add_setting(form, "桌宠名称", "显示在聊天、托盘和提示气泡里。", self.pet_name_input)

        self.always_on_top_checkbox = QCheckBox("保持置顶")
        self.always_on_top_checkbox.setChecked(bool(self.settings.get("always_on_top", True)))
        self._add_setting(form, "置顶显示", "关闭后它会更像普通窗口，存在感会收敛一点。", self.always_on_top_checkbox)

        self.opacity_spin = QDoubleSpinBox()
        self.opacity_spin.setRange(0.7, 1.0)
        self.opacity_spin.setSingleStep(0.05)
        self.opacity_spin.setDecimals(2)
        self.opacity_spin.setValue(float(self.settings.get("opacity", 1.0)))
        self._add_setting(form, "窗口透明度", "保持轻量，不给桌面贴一块硬纸板。", self.opacity_spin)

        self.pet_size_combo = QComboBox()
        for pet_size in PET_SIZE_OPTIONS:
            self.pet_size_combo.addItem(PET_SIZE_LABELS.get(pet_size, pet_size), pet_size)
        self._set_combo_by_data(self.pet_size_combo, self.settings.get("pet_size", "medium"))
        self._add_setting(form, "桌宠大小", "小屏幕建议用小或中。", self.pet_size_combo)

    def _build_api_section(self) -> None:
        form = self._add_section("API / fallback", "这里只控制是否请求 DeepSeek，不会改变 API 密钥存储方式。")
        self.fallback_only_checkbox = QCheckBox("只使用本地 fallback，不调用 DeepSeek")
        self.fallback_only_checkbox.setChecked(bool(self.settings.get("fallback_only", False)))
        self._add_setting(form, "Fallback only", "离线也能吐槽，但语言会更像库存台词。", self.fallback_only_checkbox)

        self.weekly_report_llm_checkbox = QCheckBox("允许周报 LLM 润色（只发送脱敏统计）")
        self.weekly_report_llm_checkbox.setChecked(
            bool(self.settings.get("weekly_report_llm_enabled", True))
        )
        self._add_setting(form, "周报润色", "发送的是聚合统计，不包含窗口正文、聊天正文或浏览器正文。", self.weekly_report_llm_checkbox)

    def _build_behavior_section(self) -> None:
        form = self._add_section("行为与主动吐槽", "让它动起来、说起来，但别太勤快。")
        self.enable_proactive_checkbox = QCheckBox("启用主动吐槽")
        self.enable_proactive_checkbox.setChecked(
            bool(self.settings.get("enable_proactive_comment", True))
        )
        self._add_setting(form, "主动吐槽", "它会根据脱敏后的应用分类偶尔发表意见。", self.enable_proactive_checkbox)

        self.interval_combo = QComboBox()
        for interval in PROACTIVE_INTERVAL_OPTIONS:
            self.interval_combo.addItem(INTERVAL_LABELS.get(interval, str(interval)), interval)
        self._set_combo_by_data(
            self.interval_combo,
            int(self.settings.get("proactive_interval_ms", 300000)),
        )
        self._add_setting(form, "吐槽间隔", "别让它成为桌面闹钟。", self.interval_combo)

        self.behavior_engine_checkbox = QCheckBox("启用行为引擎")
        self.behavior_engine_checkbox.setChecked(
            bool(self.settings.get("enable_behavior_engine", True))
        )
        self._add_setting(form, "行为引擎", "控制跳动、睡觉、发疯等轻量反馈。", self.behavior_engine_checkbox)

        self.personality_growth_checkbox = QCheckBox("启用人格成长")
        self.personality_growth_checkbox.setChecked(
            bool(self.settings.get("personality_growth_enabled", True))
        )
        self._add_setting(form, "人格成长", "成就和互动会轻微影响说话风格。", self.personality_growth_checkbox)

        self.personality_combo = QComboBox()
        for personality in PERSONALITY_OPTIONS:
            self.personality_combo.addItem(
                PERSONALITY_LABELS.get(personality, personality),
                personality,
            )
        self._set_combo_by_data(
            self.personality_combo,
            self.settings.get("default_personality", "normal"),
        )
        self._add_setting(form, "默认人格", "初始语气基调，后续仍可能被本地成长系统污染一点。", self.personality_combo)

    def _build_privacy_section(self) -> None:
        form = self._add_section(
            "隐私与本地数据",
            "不截图，不读取聊天正文，不读取浏览器正文。活动记录只保存脱敏分类和必要统计。",
        )
        self.memory_enabled_checkbox = QCheckBox("启用长期记忆")
        self.memory_enabled_checkbox.setChecked(bool(self.settings.get("memory_enabled", True)))
        self._add_setting(form, "长期记忆", "用于本地总结偏好、成就和日记摘要，可随时关闭。", self.memory_enabled_checkbox)

    def _build_rebirth_section(self) -> None:
        form = self._add_section("轮回系统", "长期未互动后进入衰退、封存、重生。听着吓人，实际不删除旧记忆。")
        self.rebirth_enabled_checkbox = QCheckBox("启用轮回系统")
        self.rebirth_enabled_checkbox.setChecked(bool(self.settings.get("rebirth_enabled", True)))
        self._add_setting(form, "轮回系统", "让生命阶段产生变化，增强陪伴感。", self.rebirth_enabled_checkbox)

        self.decay_reminder_checkbox = QCheckBox("启用衰退提醒")
        self.decay_reminder_checkbox.setChecked(
            bool(self.settings.get("decay_reminder_enabled", True))
        )
        self._add_setting(form, "衰退提醒", "它会用克制文案提示状态变化。", self.decay_reminder_checkbox)

        self.memory_archive_checkbox = QCheckBox("重生时封存旧记忆")
        self.memory_archive_checkbox.setChecked(
            bool(self.settings.get("memory_archive_enabled", True))
        )
        self._add_setting(form, "记忆封存", "旧记忆进入碎片系统，不直接消失。", self.memory_archive_checkbox)

        self.memory_recovery_checkbox = QCheckBox("允许找回记忆任务")
        self.memory_recovery_checkbox.setChecked(
            bool(self.settings.get("memory_recovery_tasks_enabled", True))
        )
        self._add_setting(form, "找回任务", "通过小任务逐步解锁旧世代碎片。", self.memory_recovery_checkbox)

    def _build_appearance_section(self) -> None:
        form = self._add_section("外观与皮肤", "只做轻量视觉反馈，尽量不消耗性能。")
        self.animations_checkbox = QCheckBox("启用动画效果")
        self.animations_checkbox.setChecked(bool(self.settings.get("animations_enabled", True)))
        self._add_setting(form, "动画效果", "跳跃、抖动、呼吸感等动作。", self.animations_checkbox)

        self.interaction_effects_checkbox = QCheckBox("启用互动反馈")
        self.interaction_effects_checkbox.setChecked(
            bool(self.settings.get("interaction_effects_enabled", True))
        )
        self._add_setting(form, "互动反馈", "双击摸头、拖拽搬家时给一点反应。", self.interaction_effects_checkbox)

        self.idle_animation_checkbox = QCheckBox("启用待机动画")
        self.idle_animation_checkbox.setChecked(bool(self.settings.get("idle_animation_enabled", True)))
        self._add_setting(form, "待机动画", "眨眼和轻微状态变化。", self.idle_animation_checkbox)

        skin_row = QFrame()
        skin_layout = QHBoxLayout(skin_row)
        skin_layout.setContentsMargins(0, 0, 0, 0)
        self.skin_label = QLabel(f"当前皮肤：{self.settings.get('skin_id', 'default')}")
        self.open_skin_btn = QPushButton("打开皮肤页")
        self.open_skin_btn.clicked.connect(self._open_skin_dialog)
        skin_layout.addWidget(self.skin_label, stretch=1)
        skin_layout.addWidget(self.open_skin_btn)
        self._add_setting(form, "皮肤", "支持 emoji / image 皮肤，缺资源时自动 fallback。", skin_row)

    def collect_settings(self) -> dict[str, Any]:
        return {
            "pet_name": self.pet_name_input.text().strip(),
            "animations_enabled": self.animations_checkbox.isChecked(),
            "interaction_effects_enabled": self.interaction_effects_checkbox.isChecked(),
            "idle_animation_enabled": self.idle_animation_checkbox.isChecked(),
            "rebirth_enabled": self.rebirth_enabled_checkbox.isChecked(),
            "decay_reminder_enabled": self.decay_reminder_checkbox.isChecked(),
            "memory_archive_enabled": self.memory_archive_checkbox.isChecked(),
            "memory_recovery_tasks_enabled": self.memory_recovery_checkbox.isChecked(),
            "enable_proactive_comment": self.enable_proactive_checkbox.isChecked(),
            "proactive_interval_ms": int(self.interval_combo.currentData()),
            "always_on_top": self.always_on_top_checkbox.isChecked(),
            "opacity": float(self.opacity_spin.value()),
            "pet_size": str(self.pet_size_combo.currentData()),
            "fallback_only": self.fallback_only_checkbox.isChecked(),
            "enable_behavior_engine": self.behavior_engine_checkbox.isChecked(),
            "personality_growth_enabled": self.personality_growth_checkbox.isChecked(),
            "default_personality": str(self.personality_combo.currentData()),
            "memory_enabled": self.memory_enabled_checkbox.isChecked(),
            "weekly_report_llm_enabled": self.weekly_report_llm_checkbox.isChecked(),
        }

    def _open_skin_dialog(self) -> None:
        from logger import get_error_logger
        from skin_manager import SkinManager
        from ui.skin_dialog import SkinDialog

        try:
            mgr = SkinManager(str(self.settings.get("skin_id", "default")))
            dialog = SkinDialog(mgr, self)
            if dialog.exec():
                new_skin = dialog.selected_skin_id
                if new_skin != self.settings.get("skin_id"):
                    self.skin_label.setText(f"当前皮肤：{new_skin}")
                    self._pending_skin_id = new_skin
        except Exception as exc:
            get_error_logger().error(f"skin dialog failed: {type(exc).__name__}: {exc}")

    def accept(self) -> None:
        values = self.collect_settings()
        if self._pending_skin_id:
            values["skin_id"] = self._pending_skin_id
        if not values["pet_name"]:
            QMessageBox.warning(self, "设置错误", "桌宠名称不能为空。")
            return
        self.settings_saved.emit(values)
        super().accept()

    @staticmethod
    def _set_combo_by_data(combo: QComboBox, value: Any) -> None:
        index = combo.findData(value)
        if index < 0:
            index = 0
        combo.setCurrentIndex(index)
