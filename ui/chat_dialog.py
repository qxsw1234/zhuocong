from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ui.theme import COLORS, apply_dialog_theme, badge, card


class ChatDialog(QDialog):
    message_submitted = Signal(str)

    def __init__(self, pet_name: str, fallback_only: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.pet_name = pet_name or "乱码兽"
        self.setWindowTitle(f"和 {self.pet_name} 聊聊")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setMinimumSize(480, 560)
        apply_dialog_theme(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        avatar = QLabel("👾")
        avatar.setAlignment(Qt.AlignCenter)
        avatar.setFixedSize(42, 42)
        avatar.setStyleSheet(
            f"font-size: 25px; background: {COLORS['card']}; border-radius: 10px;"
            f"border: 1px solid {COLORS['line_strong']};"
        )
        header.addWidget(avatar)
        title_box = QVBoxLayout()
        title = QLabel(self.pet_name)
        title.setStyleSheet("font-size: 18px; font-weight: 850;")
        subtitle = QLabel("正在桌面边缘观察你，偶尔发表不太负责的意见。")
        subtitle.setStyleSheet(f"color: {COLORS['muted']};")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box, stretch=1)
        self.fallback_badge = badge("本地 fallback", "yellow")
        header.addWidget(self.fallback_badge)
        root.addLayout(header)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.messages_widget = QWidget()
        self.messages_layout = QVBoxLayout(self.messages_widget)
        self.messages_layout.setContentsMargins(2, 2, 2, 2)
        self.messages_layout.setSpacing(10)
        self.messages_layout.addStretch(1)
        self.scroll_area.setWidget(self.messages_widget)
        root.addWidget(self.scroll_area, stretch=1)

        self.typing_label = QLabel("")
        self.typing_label.setStyleSheet(f"color: {COLORS['muted']}; padding-left: 4px;")
        root.addWidget(self.typing_label)

        input_card = card()
        input_layout = QHBoxLayout(input_card)
        input_layout.setContentsMargins(10, 10, 10, 10)
        input_layout.setSpacing(8)
        self.input = QLineEdit()
        self.input.setPlaceholderText("把想法丢给乱码兽，它会假装认真处理。")
        self.input.returnPressed.connect(self._submit)
        input_layout.addWidget(self.input, stretch=1)
        self.send_button = QPushButton("发送")
        self.send_button.setObjectName("primaryButton")
        self.send_button.clicked.connect(self._submit)
        input_layout.addWidget(self.send_button)
        root.addWidget(input_card)

        self.set_fallback_only(fallback_only)
        self.show_empty_state()

    def set_fallback_only(self, enabled: bool) -> None:
        self.fallback_badge.setVisible(enabled)

    def show_empty_state(self) -> None:
        if self.messages_layout.count() > 1:
            return
        empty = QLabel("乱码兽正在桌面角落观察你……它看起来有话想说，但又不想先开口。")
        empty.setWordWrap(True)
        empty.setAlignment(Qt.AlignCenter)
        empty.setStyleSheet(
            f"color: {COLORS['muted']}; border: 1px dashed {COLORS['line']};"
            "border-radius: 10px; padding: 22px;"
        )
        empty.setObjectName("emptyState")
        self.messages_layout.insertWidget(0, empty)

    def clear_empty_state(self) -> None:
        for index in range(self.messages_layout.count()):
            item = self.messages_layout.itemAt(index)
            widget = item.widget() if item else None
            if widget and widget.objectName() == "emptyState":
                self.messages_layout.removeWidget(widget)
                widget.deleteLater()
                return

    def add_message(self, role: str, text: str, created_at: str = "") -> None:
        self.clear_empty_state()
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        is_user = role == "user"
        if is_user:
            row.addStretch(1)
        else:
            avatar = QLabel("👾")
            avatar.setFixedSize(28, 28)
            avatar.setAlignment(Qt.AlignCenter)
            avatar.setStyleSheet(f"background: {COLORS['card_soft']}; border-radius: 7px;")
            row.addWidget(avatar, alignment=Qt.AlignTop)

        bubble = QFrame()
        bubble.setMaximumWidth(360)
        tone = "rgba(75, 91, 127, 230)" if is_user else "rgba(24, 31, 44, 235)"
        edge = "rgba(110, 231, 249, 120)" if is_user else "rgba(255, 122, 182, 95)"
        bubble.setStyleSheet(
            f"background: {tone}; border: 1px solid {edge}; border-radius: 12px;"
        )
        bubble_layout = QVBoxLayout(bubble)
        bubble_layout.setContentsMargins(12, 9, 12, 9)
        bubble_layout.setSpacing(4)
        meta = QLabel("你" if is_user else self.pet_name)
        meta.setStyleSheet(f"color: {COLORS['cyan' if is_user else 'pink']}; font-weight: 800;")
        body = QLabel(text.strip() or "……")
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        body.setStyleSheet("line-height: 150%;")
        bubble_layout.addWidget(meta)
        bubble_layout.addWidget(body)
        if created_at:
            time_label = QLabel(created_at[:16])
            time_label.setStyleSheet(f"color: {COLORS['subtle']}; font-size: 11px;")
            bubble_layout.addWidget(time_label)
        row.addWidget(bubble)
        if not is_user:
            row.addStretch(1)
        self.messages_layout.insertLayout(max(0, self.messages_layout.count() - 1), row)
        self._scroll_to_bottom()

    def set_typing(self, enabled: bool) -> None:
        self.typing_label.setText("乱码兽正在组织语言……" if enabled else "")
        self.send_button.setEnabled(not enabled)
        self.input.setEnabled(not enabled)
        if not enabled:
            self.input.setFocus()

    def _submit(self) -> None:
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self.message_submitted.emit(text)

    def _scroll_to_bottom(self) -> None:
        bar = self.scroll_area.verticalScrollBar()
        bar.setValue(bar.maximum())
