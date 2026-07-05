from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from memory_db import MemoryDB
from settings_store import get_setting
from ui.theme import apply_dialog_theme, section_title

MEMORY_TYPES = [
    "",
    "habit",
    "preference",
    "relationship",
    "event",
    "diary_summary",
    "achievement",
    "personality",
    "system",
]


class MemoryDialog(QDialog):
    """Memory management dialog for viewing, filtering, pinning, archiving,
    deleting, clearing, and exporting long-term memories."""

    def __init__(self, db: MemoryDB, settings: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self.settings = settings
        self.setWindowTitle("\u8bb0\u5fc6\u7ba1\u7406")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(820, 520)
        apply_dialog_theme(self)

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)
        root.addWidget(section_title("长期记忆", "本地记忆管理。固定、归档、删除都只作用于本地数据库。"))

        # Stats bar
        stats_layout = QHBoxLayout()
        self.total_label = QLabel("\u603b\u8bb0\u5fc6\u6570: 0")
        self.active_label = QLabel("\u6d3b\u8dc3: 0")
        self.archived_label = QLabel("\u5f52\u6863: 0")
        self.pinned_label = QLabel("\u56fa\u5b9a: 0")
        self.status_label = QLabel("")
        stats_layout.addWidget(self.total_label)
        stats_layout.addWidget(self.active_label)
        stats_layout.addWidget(self.archived_label)
        stats_layout.addWidget(self.pinned_label)
        stats_layout.addWidget(self.status_label)
        stats_layout.addStretch()
        root.addLayout(stats_layout)

        # Filter bar
        filter_layout = QHBoxLayout()
        self.filter_type_combo = QComboBox()
        for mt in MEMORY_TYPES:
            self.filter_type_combo.addItem(mt if mt else "\u5168\u90e8")
        self.filter_type_combo.currentIndexChanged.connect(self.refresh)
        filter_layout.addWidget(QLabel("\u7c7b\u578b:"))
        filter_layout.addWidget(self.filter_type_combo)

        self.filter_pinned_cb = QCheckBox("\u53ea\u663e\u793a\u56fa\u5b9a")
        self.filter_pinned_cb.stateChanged.connect(self.refresh)
        filter_layout.addWidget(self.filter_pinned_cb)

        self.filter_archived_cb = QCheckBox("\u53ea\u663e\u793a\u5f52\u6863")
        self.filter_archived_cb.stateChanged.connect(self.refresh)
        filter_layout.addWidget(self.filter_archived_cb)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("\u641c\u7d22\u5173\u952e\u8bcd...")
        self.search_input.textChanged.connect(self.refresh)
        filter_layout.addWidget(self.search_input)
        root.addLayout(filter_layout)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(["ID", "\u7c7b\u578b", "\u91cd\u8981\u5ea6", "\u56fa\u5b9a", "\u5f52\u6863", "\u5185\u5bb9\u6458\u8981", "\u66f4\u65b0\u65f6\u95f4"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.Stretch)
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        root.addWidget(self.table)

        # Action buttons
        btn_layout = QHBoxLayout()

        self.refresh_btn = QPushButton("\u5237\u65b0")
        self.refresh_btn.setObjectName("primaryButton")
        self.refresh_btn.clicked.connect(self.refresh)
        btn_layout.addWidget(self.refresh_btn)

        self.pin_btn = QPushButton("\u56fa\u5b9a/\u53d6\u6d88\u56fa\u5b9a")
        self.pin_btn.clicked.connect(self._toggle_pin)
        btn_layout.addWidget(self.pin_btn)

        self.archive_btn = QPushButton("\u5f52\u6863/\u53d6\u6d88\u5f52\u6863")
        self.archive_btn.clicked.connect(self._toggle_archive)
        btn_layout.addWidget(self.archive_btn)

        self.delete_btn = QPushButton("\u5220\u9664\u9009\u4e2d")
        self.delete_btn.setObjectName("dangerButton")
        self.delete_btn.clicked.connect(self._delete_selected)
        btn_layout.addWidget(self.delete_btn)

        self.export_md_btn = QPushButton("\u5bfc\u51fa Markdown")
        self.export_md_btn.clicked.connect(lambda: self._export("md"))
        btn_layout.addWidget(self.export_md_btn)

        self.export_txt_btn = QPushButton("\u5bfc\u51fa TXT")
        self.export_txt_btn.clicked.connect(lambda: self._export("txt"))
        btn_layout.addWidget(self.export_txt_btn)

        self.clear_btn = QPushButton("\u6e05\u7a7a\u672a\u56fa\u5b9a")
        self.clear_btn.setObjectName("dangerButton")
        self.clear_btn.clicked.connect(self._clear_non_pinned)
        btn_layout.addWidget(self.clear_btn)

        root.addLayout(btn_layout)

    def refresh(self) -> None:
        """Refresh the table and stats from the database."""
        try:
            stats = self.db.get_memory_stats()
        except Exception:
            stats = {"total": 0, "active": 0, "archived": 0, "pinned": 0}

        self.total_label.setText(f"\u603b\u8bb0\u5fc6\u6570: {stats.get('total', 0)}")
        self.active_label.setText(f"\u6d3b\u8dc3: {stats.get('active', 0)}")
        self.archived_label.setText(f"\u5f52\u6863: {stats.get('archived', 0)}")
        self.pinned_label.setText(f"\u56fa\u5b9a: {stats.get('pinned', 0)}")

        memory_enabled = bool(self.settings.get("memory_enabled", True))
        self.status_label.setText(
            "\u8bb0\u5fc6\u751f\u6210\u5df2\u6682\u505c" if not memory_enabled else "\u8bb0\u5fc6\u5df2\u542f\u7528"
        )
        if not memory_enabled:
            self.status_label.setStyleSheet("color: orange;")
        else:
            self.status_label.setStyleSheet("")

        try:
            all_memories = self.db.list_long_term_memories(include_archived=True, limit=None)
        except Exception:
            all_memories = []

        filtered = self._filter_memories(all_memories)

        self.table.setRowCount(0)
        for row_idx, mem in enumerate(filtered):
            self.table.insertRow(row_idx)
            mid = int(mem.get("id", 0))
            self.table.setItem(row_idx, 0, QTableWidgetItem(str(mid)))
            self.table.setItem(row_idx, 1, QTableWidgetItem(str(mem.get("memory_type", ""))))
            imp = int(mem.get("importance", 0))
            imp_item = QTableWidgetItem(str(imp))
            if imp >= 70:
                imp_item.setForeground(Qt.red)
            elif imp >= 50:
                imp_item.setForeground(Qt.darkYellow)
            self.table.setItem(row_idx, 2, imp_item)
            self.table.setItem(row_idx, 3, QTableWidgetItem("\u2611" if mem.get("pinned") else "\u2610"))
            self.table.setItem(row_idx, 4, QTableWidgetItem("\u2611" if mem.get("archived") else "\u2610"))
            content = str(mem.get("content", ""))[:80]
            self.table.setItem(row_idx, 5, QTableWidgetItem(content))
            self.table.setItem(row_idx, 6, QTableWidgetItem(str(mem.get("updated_at", ""))[:19]))

    def _filter_memories(self, memories: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Apply current filter settings to a list of memories."""
        result = memories[:]

        # Type filter
        type_filter = self.filter_type_combo.currentText()
        if type_filter and type_filter in MEMORY_TYPES:
            result = [m for m in result if m.get("memory_type") == type_filter]

        # Pinned filter
        if self.filter_pinned_cb.isChecked():
            result = [m for m in result if m.get("pinned")]

        # Archived filter
        if self.filter_archived_cb.isChecked():
            result = [m for m in result if m.get("archived")]

        # Search filter
        keyword = self.search_input.text().strip()
        if keyword:
            keyword_lower = keyword.lower()
            result = [
                m
                for m in result
                if keyword_lower in str(m.get("content", "")).lower()
                or keyword_lower in str(m.get("memory_type", "")).lower()
            ]

        return result

    def _selected_ids(self) -> list[int]:
        """Get IDs of selected rows."""
        rows = set()
        for item in self.table.selectedItems():
            rows.add(item.row())
        ids = []
        for row in sorted(rows):
            item = self.table.item(row, 0)
            if item:
                try:
                    ids.append(int(item.text()))
                except ValueError:
                    pass
        return ids

    def _toggle_pin(self) -> None:
        ids = self._selected_ids()
        if not ids:
            QMessageBox.information(self, "\u63d0\u793a", "\u8bf7\u5148\u9009\u62e9\u8bb0\u5fc6")
            return
        for mid in ids:
            try:
                row = self.db.list_long_term_memories(include_archived=True, limit=None)
                mem = next((m for m in row if int(m["id"]) == mid), None)
                if mem:
                    new_pinned = not mem.get("pinned")
                    self.db.pin_long_term_memory(mid, new_pinned)
                    self.db.save_behavior_event(
                        event_type="memory_pinned",
                        action_name="idle",
                        speech_category="ignored",
                        reason=f"memory_pinned id={mid}",
                        state_delta={},
                        state_snapshot={},
                    )
            except Exception as exc:
                print(f"[MemoryDialog] pin failed: {exc}")
        self.refresh()

    def _toggle_archive(self) -> None:
        ids = self._selected_ids()
        if not ids:
            QMessageBox.information(self, "\u63d0\u793a", "\u8bf7\u5148\u9009\u62e9\u8bb0\u5fc6")
            return
        for mid in ids:
            try:
                row = self.db.list_long_term_memories(include_archived=True, limit=None)
                mem = next((m for m in row if int(m["id"]) == mid), None)
                if mem:
                    new_archived = not mem.get("archived")
                    self.db.archive_long_term_memory(mid, new_archived)
                    self.db.save_behavior_event(
                        event_type="memory_archived",
                        action_name="idle",
                        speech_category="ignored",
                        reason=f"memory_archived id={mid}",
                        state_delta={},
                        state_snapshot={},
                    )
            except Exception as exc:
                print(f"[MemoryDialog] archive failed: {exc}")
        self.refresh()

    def _delete_selected(self) -> None:
        ids = self._selected_ids()
        if not ids:
            QMessageBox.information(self, "\u63d0\u793a", "\u8bf7\u5148\u9009\u62e9\u8bb0\u5fc6")
            return
        reply = QMessageBox.question(
            self,
            "\u786e\u8ba4\u5220\u9664",
            f"\u786e\u5b9a\u5220\u9664 {len(ids)} \u6761\u8bb0\u5fc6\u5417\uff1f",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        for mid in ids:
            try:
                self.db.delete_long_term_memory(mid)
                self.db.save_behavior_event(
                    event_type="memory_deleted",
                    action_name="idle",
                    speech_category="ignored",
                    reason=f"memory_deleted id={mid}",
                    state_delta={},
                    state_snapshot={},
                )
            except Exception as exc:
                print(f"[MemoryDialog] delete failed: {exc}")
        self.refresh()

    def _clear_non_pinned(self) -> None:
        reply = QMessageBox.question(
            self,
            "\u786e\u8ba4\u6e05\u7a7a",
            "\u786e\u5b9a\u6e05\u7a7a\u6240\u6709\u672a\u56fa\u5b9a\u8bb0\u5fc6\u5417\uff1f\u6b64\u64cd\u4f5c\u4e0d\u53ef\u64a4\u9500\u3002",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        try:
            count = self.db.clear_long_term_memories(include_pinned=False)
            QMessageBox.information(self, "\u5df2\u6e05\u7a7a", f"\u5df2\u6e05\u9664 {count} \u6761\u672a\u56fa\u5b9a\u8bb0\u5fc6")
        except Exception as exc:
            print(f"[MemoryDialog] clear failed: {exc}")
            QMessageBox.warning(self, "\u9519\u8bef", f"\u6e05\u7a7a\u5931\u8d25: {exc}")
        self.refresh()

    def _export(self, fmt: str) -> None:
        """Export memories to Markdown or TXT."""
        try:
            memories = self.db.export_long_term_memories(include_archived=True)
        except Exception as exc:
            QMessageBox.warning(self, "\u9519\u8bef", f"\u5bfc\u51fa\u5931\u8d25: {exc}")
            return

        if not memories:
            QMessageBox.information(self, "\u63d0\u793a", "\u6ca1\u6709\u53ef\u5bfc\u51fa\u7684\u8bb0\u5fc6")
            return

        ext = "md" if fmt == "md" else "txt"
        filter_str = "Markdown (*.md)" if fmt == "md" else "Text (*.txt)"
        file_path, _ = QFileDialog.getSaveFileName(
            self, f"\u5bfc\u51fa\u8bb0\u5fc6 ({fmt.upper()})", f"memories.{ext}", filter_str
        )
        if not file_path:
            return

        try:
            if fmt == "md":
                self._write_markdown(file_path, memories)
            else:
                self._write_text(file_path, memories)
            QMessageBox.information(self, "\u5bfc\u51fa\u6210\u529f", f"\u5df2\u5bfc\u51fa\u81f3: {file_path}")
        except Exception as exc:
            QMessageBox.warning(self, "\u9519\u8bef", f"\u5199\u5165\u6587\u4ef6\u5931\u8d25: {exc}")

    @staticmethod
    def _write_markdown(file_path: str, memories: list[dict[str, Any]]) -> None:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write("# \u8bb0\u5fc6\u5bfc\u51fa\n\n")
            f.write(f"\u5171 {len(memories)} \u6761\u8bb0\u5fc6\n\n")
            f.write("| ID | \u7c7b\u578b | \u91cd\u8981\u5ea6 | \u56fa\u5b9a | \u5f52\u6863 | \u5185\u5bb9 | \u66f4\u65b0\u65f6\u95f4 |\n")
            f.write("|---|---|---|---|---|---|---|\n")
            for mem in memories:
                f.write(
                    f"| {mem['id']} | {mem['type']} | {mem['importance']} "
                    f"| {'\u2611' if mem['pinned'] else ''} "
                    f"| {'\u2611' if mem['archived'] else ''} "
                    f"| {mem['content']} | {mem['updated_at'][:19]} |\n"
                )

    @staticmethod
    def _write_text(file_path: str, memories: list[dict[str, Any]]) -> None:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(f"\u8bb0\u5fc6\u5bfc\u51fa - \u5171 {len(memories)} \u6761\n")
            f.write("=" * 60 + "\n\n")
            for i, mem in enumerate(memories, 1):
                f.write(f"{i}. [ID: {mem['id']}] [{mem['type']}] ")
                f.write(f"\u91cd\u8981\u5ea6={mem['importance']} ")
                if mem['pinned']:
                    f.write("[\u56fa\u5b9a] ")
                if mem['archived']:
                    f.write("[\u5f52\u6863] ")
                f.write("\n")
                f.write(f"   \u5185\u5bb9: {mem['content']}\n")
                f.write(f"   \u66f4\u65b0: {mem['updated_at'][:19]}\n\n")
