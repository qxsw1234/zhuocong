from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ui.theme import COLORS, apply_dialog_theme, badge, card, section_title


class AchievementsDialog(QDialog):
    """Local achievement page. Masks still-locked hidden achievements."""

    def __init__(self, manager: Any, parent=None) -> None:
        super().__init__(parent)
        self.manager = manager
        self.setWindowTitle("成就档案")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(720, 560)
        apply_dialog_theme(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.addWidget(section_title("成就档案", "已解锁的会亮起来，没解锁的继续装神秘。"), stretch=1)
        self.header_badge = badge("0/0", "cyan")
        header.addWidget(self.header_badge)
        root.addLayout(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.content = QWidget()
        self.grid = QGridLayout(self.content)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(12)
        self.scroll.setWidget(self.content)
        root.addWidget(self.scroll, stretch=1)

        button_row = QHBoxLayout()
        button_row.addStretch(1)
        refresh_button = QPushButton("刷新")
        refresh_button.setObjectName("primaryButton")
        refresh_button.clicked.connect(self.refresh)
        button_row.addWidget(refresh_button)
        root.addLayout(button_row)

        self.refresh()

    def refresh(self) -> None:
        try:
            self.manager.evaluate_all()
        except Exception:  # noqa: BLE001 - UI must never crash on evaluation
            pass

        try:
            rows = self.manager.get_visible_for_ui()
            counts = self.manager.get_counts()
        except Exception:  # noqa: BLE001
            rows = []
            counts = {"total": 0, "unlocked": 0, "hidden": 0}

        self.header_badge.setText(
            f"已解锁 {counts.get('unlocked', 0)} / {counts.get('total', 0)}"
        )
        self._clear_grid()
        if not rows:
            empty = QLabel("暂无成就记录。乱码兽说这叫可塑性很强。")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet(f"color: {COLORS['muted']}; padding: 28px;")
            self.grid.addWidget(empty, 0, 0)
            return

        for index, row in enumerate(rows):
            self.grid.addWidget(self._achievement_card(row), index // 2, index % 2)
        self.grid.setRowStretch((len(rows) + 1) // 2, 1)

    def _achievement_card(self, row: dict[str, Any]) -> QFrame:
        unlocked = bool(row.get("unlocked"))
        masked = bool(row.get("masked"))
        frame = card()
        frame.setMinimumHeight(150)
        if not unlocked:
            frame.setStyleSheet(
                f"QFrame {{ background: rgba(21, 26, 38, 185);"
                f"border: 1px solid rgba(145, 161, 183, 45); border-radius: 10px; }}"
            )
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(8)

        top = QHBoxLayout()
        icon = "◆" if masked else ("★" if unlocked else "◇")
        top.addWidget(QLabel(icon))
        title = QLabel(str(row.get("title", "")))
        title.setWordWrap(True)
        title.setStyleSheet("font-weight: 850; font-size: 15px;")
        top.addWidget(title, stretch=1)
        top.addWidget(badge("已解锁" if unlocked else "未解锁", "green" if unlocked else "purple"))
        layout.addLayout(top)

        desc = QLabel(str(row.get("description") or row.get("condition_text", "")))
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {COLORS['muted']};")
        layout.addWidget(desc)

        current = int(row.get("current_value", 0) or 0)
        target = max(1, int(row.get("target_value", 1) or 1))
        progress = QProgressBar()
        progress.setRange(0, target)
        progress.setValue(min(current, target))
        progress.setFormat("隐藏" if masked else f"{current}/{target}")
        layout.addWidget(progress)

        footer = QLabel(str(row.get("unlocked_at") or "等待触发"))
        footer.setStyleSheet(f"color: {COLORS['subtle']}; font-size: 11px;")
        layout.addWidget(footer)
        return frame

    def _clear_grid(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
