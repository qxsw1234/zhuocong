from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
)

from rebirth_manager import RebirthManager
from ui.theme import apply_dialog_theme, section_title


class MemoryFragmentsDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.rebirth_manager = RebirthManager(db)
        self.setWindowTitle('记忆碎片')
        self.setMinimumSize(600, 400)
        self.setAttribute(Qt.WA_DeleteOnClose)
        apply_dialog_theme(self)
        self._build_ui()
        self._refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addWidget(section_title('故障档案库', '锁定的碎片会保持加密状态；解锁后才展示旧世代摘要。'))
        self.fragments_table = QTableWidget()
        self.fragments_table.setColumnCount(6)
        self.fragments_table.setHorizontalHeaderLabels(['旧世代', '碎片标题', '状态', '对应任务', '解锁时间', '摘要'])
        self.fragments_table.horizontalHeader().setStretchLastSection(True)
        self.fragments_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.fragments_table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.fragments_table)

        btn_layout = QHBoxLayout()
        self.refresh_btn = QPushButton('刷新')
        self.refresh_btn.setObjectName("primaryButton")
        self.refresh_btn.clicked.connect(self._refresh)
        btn_layout.addWidget(self.refresh_btn)
        self.unlock_btn = QPushButton('解锁选中碎片')
        self.unlock_btn.clicked.connect(self._unlock_selected)
        btn_layout.addWidget(self.unlock_btn)
        self.status_label = QLabel('')
        btn_layout.addWidget(self.status_label)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

    def _refresh(self):
        try:
            fragments = self.rebirth_manager.list_memory_fragments()
            lives = {l['life_id']: l for l in self.rebirth_manager.list_lives() if l.get('life_id')}

            self.fragments_table.setRowCount(len(fragments))
            for i, f in enumerate(fragments):
                life = lives.get(str(f.get('life_id', '')), {})
                gen = str(life.get('generation', '?'))
                self.fragments_table.setItem(i, 0, QTableWidgetItem(f'gen{gen}'))
                self.fragments_table.setItem(i, 1, QTableWidgetItem(str(f.get('title', ''))[:60]))

                status = str(f.get('unlock_status', 'locked'))
                status_text = '\U0001f512 \u9501\u5b9a' if status == 'locked' else '\U0001f513 \u5df2\u89e3\u9501'
                self.fragments_table.setItem(i, 2, QTableWidgetItem(status_text))

                task_id = str(f.get('unlock_task_id', ''))[:16] if f.get('unlock_task_id') else '-'
                self.fragments_table.setItem(i, 3, QTableWidgetItem(task_id))

                unlocked_at = str(f.get('unlocked_at', ''))[:16] if f.get('unlocked_at') else '-'
                self.fragments_table.setItem(i, 4, QTableWidgetItem(unlocked_at))

                if status == 'unlocked':
                    summary = str(f.get('content_summary', ''))[:80]
                else:
                    summary = '\U0001f512 \u9501\u5b9a\u4e2d\uff0c\u5b8c\u6210\u4efb\u52a1\u540e\u53ef\u89e3\u9501'
                self.fragments_table.setItem(i, 5, QTableWidgetItem(summary))

            self.fragments_table.resizeColumnsToContents()
        except Exception as exc:
            self.status_label.setText(f'刷新失败: {exc}')

    def _unlock_selected(self):
        selected = self.fragments_table.selectedItems()
        if not selected:
            QMessageBox.information(self, '提示', '请先选择一条碎片')
            return
        row = selected[0].row()
        fragments = self.rebirth_manager.list_memory_fragments()
        if row >= len(fragments):
            return
        fid = str(fragments[row].get('fragment_id', ''))
        if not fid:
            return
        try:
            self.rebirth_manager.unlock_fragment(fid)
            self.status_label.setText('碎片已解锁')
            self._refresh()
        except Exception as exc:
            self.status_label.setText(f'解锁失败: {exc}')
