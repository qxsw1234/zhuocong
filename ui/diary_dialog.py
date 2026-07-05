from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDateEdit,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)

from memory_db import MemoryDB
from ui.theme import apply_dialog_theme, section_title


class DiaryDialog(QDialog):
    def __init__(self, db: MemoryDB, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self.entries: list[dict] = []
        self.setWindowTitle("桌宠日记")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(720, 460)
        apply_dialog_theme(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)
        root.addWidget(section_title("观察日记", "乱码兽写下来的桌面观察记录。导出按钮很克制，内容才是重点。"))

        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("日期筛选"))
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        toolbar.addWidget(self.date_edit)

        self.filter_button = QPushButton("筛选")
        self.clear_button = QPushButton("全部")
        self.delete_button = QPushButton("删除")
        self.export_button = QPushButton("导出 txt")
        toolbar.addWidget(self.filter_button)
        toolbar.addWidget(self.clear_button)
        toolbar.addStretch(1)
        toolbar.addWidget(self.delete_button)
        toolbar.addWidget(self.export_button)
        root.addLayout(toolbar)

        content_layout = QHBoxLayout()
        self.list_widget = QListWidget()
        self.list_widget.setMinimumWidth(230)
        self.detail_text = QTextEdit()
        self.detail_text.setReadOnly(True)
        content_layout.addWidget(self.list_widget)
        content_layout.addWidget(self.detail_text, stretch=1)
        root.addLayout(content_layout)

        self.filter_button.clicked.connect(self.load_filtered)
        self.clear_button.clicked.connect(self.load_all)
        self.delete_button.clicked.connect(self.delete_selected)
        self.export_button.clicked.connect(self.export_entries)
        self.list_widget.currentRowChanged.connect(self.show_selected_entry)

        # Export sub-menu buttons
        self.export_single_md_btn = QPushButton("导出单篇 MD")
        self.export_weekly_md_btn = QPushButton("按周导出 MD")
        self.export_monthly_md_btn = QPushButton("按月导出 MD")
        toolbar2 = QHBoxLayout()
        toolbar2.addWidget(self.export_single_md_btn)
        toolbar2.addWidget(self.export_weekly_md_btn)
        toolbar2.addWidget(self.export_monthly_md_btn)
        toolbar2.addStretch(1)
        root.addLayout(toolbar2)
        self.export_single_md_btn.clicked.connect(self.export_single_md)
        self.export_weekly_md_btn.clicked.connect(self.export_weekly_md)
        self.export_monthly_md_btn.clicked.connect(self.export_monthly_md)
        self.load_all()

    def load_all(self) -> None:
        self.entries = self.db.get_diary_entries(limit=200)
        self._render_entries()

    def load_filtered(self) -> None:
        diary_date = self.date_edit.date().toString("yyyy-MM-dd")
        self.entries = self.db.get_diary_entries(limit=200, diary_date=diary_date)
        self._render_entries()

    def delete_selected(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.entries):
            return
        entry = self.entries[row]
        reply = QMessageBox.question(
            self,
            "删除日记",
            "确定删除这条日记吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_diary_entry(int(entry["id"]))
        self.load_all()

    def export_entries(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出日记",
            "desktop_pet_diary.txt",
            "Text Files (*.txt);;Markdown Files (*.md)",
        )
        if not path:
            return
        diary_date = None
        if self.entries:
            dates = {entry.get("date") for entry in self.entries}
            if len(dates) == 1:
                diary_date = str(next(iter(dates)))
        self.db.export_diary_entries(Path(path), diary_date=diary_date)
        QMessageBox.information(self, "导出完成", "日记已用 UTF-8 导出。")

    def export_single_md(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.entries):
            QMessageBox.information(self, "无日记", "请先选择一篇日记。")
            return
        entry = self.entries[row]
        path, _ = QFileDialog.getSaveFileName(
            self, "导出单篇 Markdown",
            f"diary_{entry.get('date', 'unknown')}.md",
            "Markdown Files (*.md)",
        )
        if not path:
            return
        success = self.db.export_diary_entries_to_path(
            Path(path), [entry], export_format="markdown",
            title=f"乱码兽观察日记 - {entry.get('date', '')}"
        )
        if success:
            QMessageBox.information(self, "导出完成", f"日记已导出到：\n{path}")
        else:
            QMessageBox.warning(self, "导出失败", "日记导出失败。")

    def export_single_txt(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.entries):
            QMessageBox.information(self, "无日记", "请先选择一篇日记。")
            return
        entry = self.entries[row]
        path, _ = QFileDialog.getSaveFileName(
            self, "导出单篇 TXT",
            f"diary_{entry.get('date', 'unknown')}.txt",
            "Text Files (*.txt)",
        )
        if not path:
            return
        success = self.db.export_diary_entries_to_path(
            Path(path), [entry], export_format="txt",
            title=f"乱码兽观察日记 - {entry.get('date', '')}"
        )
        if success:
            QMessageBox.information(self, "导出完成", f"日记已导出到：\n{path}")
        else:
            QMessageBox.warning(self, "导出失败", "日记导出失败。")

    def export_weekly_md(self) -> None:
        self._export_range("week", "markdown")

    def export_weekly_txt(self) -> None:
        self._export_range("week", "txt")

    def export_monthly_md(self) -> None:
        self._export_range("month", "markdown")

    def export_monthly_txt(self) -> None:
        self._export_range("month", "txt")

    def _export_range(self, range_type: str, export_format: str) -> None:
        from datetime import date, timedelta
        today = date.today()
        if not self.entries:
            # Use the date from the date edit if possible
            ref_date = self.date_edit.date().toPython()
        else:
            dates = sorted({e.get("date", "") for e in self.entries})
            if dates:
                ref_date = date.fromisoformat(dates[-1])
            else:
                ref_date = today

        if range_type == "week":
            start = ref_date - timedelta(days=ref_date.weekday())
            end = ref_date
        else:  # month
            start = ref_date.replace(day=1)
            end = ref_date

        entries = self.db.get_diary_entries_in_range(
            start.isoformat(), end.isoformat()
        )
        if not entries:
            QMessageBox.information(
                self, "无日记",
                f"{start.isoformat()} ~ {end.isoformat()} 没有日记记录。"
            )
            return

        ext = ".md" if export_format == "markdown" else ".txt"
        path, _ = QFileDialog.getSaveFileName(
            self, f"导出按{range_type} {export_format.upper()}",
            f"diary_{range_type}_{start.isoformat()}{ext}",
            f"{'Markdown Files (*.md)' if export_format == 'markdown' else 'Text Files (*.txt)'}",
        )
        if not path:
            return
        success = self.db.export_diary_entries_to_path(
            Path(path), entries, export_format=export_format,
            title=f"乱码兽观察日记 - {start.isoformat()} ~ {end.isoformat()}"
        )
        if success:
            QMessageBox.information(self, "导出完成", f"日记已导出到：\n{path}")
        else:
            QMessageBox.warning(self, "导出失败", "日记导出失败。")

    def show_selected_entry(self, row: int) -> None:
        if row < 0 or row >= len(self.entries):
            self.detail_text.clear()
            return
        entry = self.entries[row]
        self.detail_text.setPlainText(
            "\n".join(
                [
                    f"created_at: {entry.get('created_at', '')}",
                    f"date: {entry.get('date', '')}",
                    f"mood: {entry.get('mood')}",
                    f"intimacy: {entry.get('intimacy')}",
                    f"madness: {entry.get('madness')}",
                    f"personality: {entry.get('personality', 'normal')}",
                    "",
                    str(entry.get("content", "")),
                ]
            )
        )

    def _render_entries(self) -> None:
        self.list_widget.clear()
        if not self.entries:
            self.detail_text.setPlainText("还没有日记。乱码兽把笔叼走了，等你让它写第一篇。")
            return
        for entry in self.entries:
            label = f"{entry.get('created_at', '')}  {entry.get('personality', 'normal')}"
            item = QListWidgetItem(label)
            self.list_widget.addItem(item)
        self.list_widget.setCurrentRow(0)
