from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QGridLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)

from memory_db import MemoryDB
from ui.theme import apply_dialog_theme, badge, card, section_title


class StatsDialog(QDialog):
    def __init__(self, db: MemoryDB, pet_state: dict, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self.pet_state = pet_state
        self.setWindowTitle("活动统计")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(560, 560)
        apply_dialog_theme(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)
        root.addWidget(section_title("桌面观测记录", "只展示脱敏分类统计。乱码兽没有偷看正文，它只是有点爱记账。"))

        self.kpi_grid = QGridLayout()
        self.kpi_grid.setSpacing(10)
        root.addLayout(self.kpi_grid)

        self.state_card = card()
        self.state_form = QFormLayout(self.state_card)
        self.state_form.setContentsMargins(14, 14, 14, 14)
        self.state_form.setSpacing(9)
        root.addWidget(self.state_card)

        self.category_text = QTextEdit()
        self.category_text.setReadOnly(True)
        root.addWidget(QLabel("今日活动分类"))
        root.addWidget(self.category_text, stretch=1)

        refresh_button = QPushButton("刷新")
        refresh_button.setObjectName("primaryButton")
        refresh_button.clicked.connect(self.refresh)
        root.addWidget(refresh_button, alignment=Qt.AlignRight)
        self.refresh()

    def refresh(self) -> None:
        self._clear_layout(self.kpi_grid)
        while self.state_form.rowCount():
            self.state_form.removeRow(0)

        summary = self.db.get_today_summary()
        try:
            achievement_counts = self.db.count_achievements()
        except Exception:  # noqa: BLE001 - stats page must not crash
            achievement_counts = {"unlocked": 0, "total": 0}
        try:
            memory_stats = self.db.get_memory_stats()
        except Exception:
            memory_stats = {"total": 0, "active": 0, "archived": 0, "pinned": 0}
        from settings_store import get_setting

        memory_enabled = get_setting("memory_enabled", True)

        kpis = [
            ("聊天", summary.get("chat_count", 0), "cyan"),
            ("吐槽", summary.get("roast_count", 0), "pink"),
            ("互动", summary.get("interaction_count", 0), "green"),
            ("日记", summary.get("diary_count", 0), "yellow"),
            ("成就", f"{achievement_counts.get('unlocked', 0)}/{achievement_counts.get('total', 0)}", "purple"),
            ("记忆", memory_stats.get("total", 0), "cyan"),
        ]
        for index, (title, value, tone) in enumerate(kpis):
            self.kpi_grid.addWidget(self._kpi_card(title, str(value), tone), index // 3, index % 3)

        state_rows = [
            ("日期", summary.get("date", "")),
            ("最常见活动分类", summary.get("top_activity_category", "unknown")),
            ("记忆状态", "已暂停" if not memory_enabled else "已启用"),
            ("活跃记忆", memory_stats.get("active", 0)),
            ("固定记忆", memory_stats.get("pinned", 0)),
            ("归档记忆", memory_stats.get("archived", 0)),
            ("当前人格", self.pet_state.get("personality", "normal")),
        ]
        for label, value in state_rows:
            value_label = QLabel(str(value))
            value_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.state_form.addRow(label, value_label)

        for label, key in (("饥饿", "hunger"), ("心情", "mood"), ("亲密", "intimacy"), ("发疯", "madness")):
            bar = QProgressBar()
            value = max(0, min(100, int(self.pet_state.get(key, 0) or 0)))
            bar.setRange(0, 100)
            bar.setValue(value)
            bar.setFormat(f"{value}/100")
            self.state_form.addRow(label, bar)

        counts = summary.get("activity_category_counts", [])
        if not counts:
            self.category_text.setPlainText("暂无活动分类记录。它今天可能在假装离线。")
            return
        self.category_text.setPlainText(
            "\n".join(
                f"{item.get('app_category', 'unknown')}: {item.get('count', 0)}"
                for item in counts
            )
        )

    @staticmethod
    def _kpi_card(title: str, value: str, tone: str) -> QLabel:
        item = badge(f"{title}\n{value}", tone)
        item.setMinimumHeight(58)
        return item

    @staticmethod
    def _clear_layout(layout: QGridLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
