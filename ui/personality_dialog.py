from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)


from ui.theme import apply_dialog_theme, badge, card, section_title


TRAIT_LABELS = {
    "sarcasm": "毒舌度",
    "chuunibyou": "中二度",
    "clinginess": "黏人度",
    "coldness": "冷淡度",
    "kindness": "温柔度",
    "chaos": "混乱度",
}


class PersonalityDialog(QDialog):
    def __init__(self, personality_manager: Any, parent=None) -> None:
        super().__init__(parent)
        self.personality_manager = personality_manager
        self.setWindowTitle("人格档案")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setMinimumWidth(500)
        apply_dialog_theme(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addWidget(section_title("人格档案", "完全本地运行。成就和互动会轻微污染它的说话方式，这很科学。"))

        self.summary_label = QLabel("")
        self.summary_label.setWordWrap(True)
        self.summary_label.setStyleSheet("font-size: 14px; font-weight: 700;")
        layout.addWidget(self.summary_label)

        profile_card = card()
        self.form = QFormLayout(profile_card)
        self.form.setContentsMargins(14, 14, 14, 14)
        self.form.setSpacing(8)
        layout.addWidget(profile_card)

        self.value_labels: dict[str, QLabel] = {}
        for key, label in (
            ("speech_style", "说话风格"),
            ("favorite_app_category", "喜欢的软件类别"),
            ("hated_app_category", "讨厌的软件类别"),
            ("seed_preview", "人格种子预览"),
            ("secret_trait_hint", "隐藏特质"),
            ("updated_at", "最后更新时间"),
        ):
            value = QLabel("")
            value.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.value_labels[key] = value
            self.form.addRow(label, value)

        self.trait_bars: dict[str, QProgressBar] = {}
        for key, label in TRAIT_LABELS.items():
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setTextVisible(True)
            self.trait_bars[key] = bar
            self.form.addRow(label, bar)

        note = QLabel("已解锁成就会轻微影响人格成长。人格系统完全本地运行。")
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.refresh)
        close = QPushButton("关闭")
        close.clicked.connect(self.close)
        buttons.addWidget(refresh)
        buttons.addWidget(close)
        layout.addLayout(buttons)

        self.refresh()

    def refresh(self) -> None:
        data = self.personality_manager.get_display_profile()
        self.summary_label.setText(str(data.get("summary", "")))
        for key, label in self.value_labels.items():
            label.setText(str(data.get(key, "unknown")))
        for key, bar in self.trait_bars.items():
            try:
                value = int(data.get(key, 0))
            except (TypeError, ValueError):
                value = 0
            bar.setValue(max(0, min(100, value)))
