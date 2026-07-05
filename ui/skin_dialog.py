from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from skin_manager import SkinManager
from ui.theme import COLORS, apply_dialog_theme, badge, card, section_title


class SkinDialog(QDialog):
    """Dialog to select and preview pet skins."""

    def __init__(self, skin_manager: SkinManager, parent=None) -> None:
        super().__init__(parent)
        self.skin_manager = skin_manager
        self.selected_skin_id: str = skin_manager.skin_id
        self.setWindowTitle("皮肤选择")
        self.setMinimumSize(460, 420)
        self.setAttribute(Qt.WA_DeleteOnClose)
        apply_dialog_theme(self)
        self._build_ui()
        self._populate()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addWidget(section_title("外观皮肤", "emoji 皮肤优先轻量稳定；资源缺失时会自动 fallback，不会让桌宠裸奔。"))

        self.skin_list = QListWidget()
        layout.addWidget(self.skin_list, stretch=1)

        preview_card = card()
        preview_layout = QHBoxLayout(preview_card)
        preview_layout.setContentsMargins(14, 14, 14, 14)
        self.preview_label = QLabel("👾")
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setStyleSheet("font-size: 46px;")
        self.preview_label.setMinimumWidth(90)
        preview_layout.addWidget(self.preview_label)
        self.preview_meta = QLabel("")
        self.preview_meta.setWordWrap(True)
        self.preview_meta.setStyleSheet(f"color: {COLORS['muted']};")
        preview_layout.addWidget(self.preview_meta, stretch=1)
        layout.addWidget(preview_card)

        btn_layout = QHBoxLayout()
        btn_layout.addWidget(badge(f"当前：{self.skin_manager.skin_id}", "cyan"))
        btn_layout.addStretch(1)
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_btn)
        self.select_btn = QPushButton("应用皮肤")
        self.select_btn.setObjectName("primaryButton")
        self.select_btn.clicked.connect(self._apply)
        btn_layout.addWidget(self.select_btn)
        layout.addLayout(btn_layout)

    def _populate(self) -> None:
        self.skin_list.clear()
        skins = self.skin_manager.list_available_skins()
        for sk in skins:
            skin_id = str(sk.get("skin_id", ""))
            name = str(sk.get("name", "?"))
            skin_type = str(sk.get("type", "?"))
            marker = "  ✓" if skin_id == self.skin_manager.skin_id else ""
            item = QListWidgetItem(f"{name}{marker}\n{skin_id} · {skin_type}")
            item.setData(Qt.UserRole, skin_id)
            item.setData(Qt.UserRole + 1, sk)
            self.skin_list.addItem(item)
            if skin_id == self.skin_manager.skin_id:
                self.skin_list.setCurrentItem(item)
        self.skin_list.currentItemChanged.connect(self._on_selection_changed)
        self._update_preview()

    def _on_selection_changed(self, current: QListWidgetItem, previous=None) -> None:
        self._update_preview()

    def _update_preview(self) -> None:
        item = self.skin_list.currentItem()
        if not item:
            return
        skin_id = str(item.data(Qt.UserRole) or "")
        meta = item.data(Qt.UserRole + 1) or {}
        try:
            preview_manager = SkinManager(skin_id)
            preview = preview_manager.get_emoji("idle")
        except Exception:
            preview = self.skin_manager.get_emoji("idle")
        self.preview_label.setText(preview)
        self.preview_meta.setText(
            f"{meta.get('name', skin_id)}\n类型：{meta.get('type', 'emoji')}\n"
            "如果资源缺失，乱码兽会回到安全的 emoji fallback。"
        )

    def _apply(self) -> None:
        item = self.skin_list.currentItem()
        if not item:
            return
        skin_id = str(item.data(Qt.UserRole) or "")
        if skin_id:
            self.selected_skin_id = skin_id
            self.accept()
