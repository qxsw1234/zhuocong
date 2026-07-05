from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QGroupBox, QFormLayout,
)

from rebirth_manager import RebirthManager, get_stage_description
from ui.theme import COLORS, apply_dialog_theme, badge, section_title


class RebirthDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.rebirth_manager = RebirthManager(db)
        self.setWindowTitle('轮回状态')
        self.setMinimumSize(520, 480)
        self.setAttribute(Qt.WA_DeleteOnClose)
        apply_dialog_theme(self)
        self._build_ui()
        self._refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addWidget(section_title('生命档案', 'quiet / fading / decaying / archived / reborn 都会在这里留下痕迹。'))
        self.current_group = QGroupBox('当前世代')
        current_layout = QFormLayout(self.current_group)
        self.stage_label = QLabel('')
        self.gen_label = QLabel('')
        self.created_label = QLabel('')
        self.last_interaction_label = QLabel('')
        self.inactive_days_label = QLabel('')
        self.status_desc_label = QLabel('')
        self.status_desc_label.setWordWrap(True)
        current_layout.addRow('生命周期阶段:', self.stage_label)
        current_layout.addRow('世代:', self.gen_label)
        current_layout.addRow('创建时间:', self.created_label)
        current_layout.addRow('最近互动:', self.last_interaction_label)
        current_layout.addRow('未互动天数:', self.inactive_days_label)
        current_layout.addRow('状态说明:', self.status_desc_label)
        layout.addWidget(self.current_group)

        self.old_group = QGroupBox('旧世代列表')
        old_layout = QVBoxLayout(self.old_group)
        self.lives_table = QTableWidget()
        self.lives_table.setColumnCount(4)
        self.lives_table.setHorizontalHeaderLabels(['世代', '状态', '归档时间', '原因'])
        self.lives_table.horizontalHeader().setStretchLastSection(True)
        self.lives_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.lives_table.setEditTriggers(QTableWidget.NoEditTriggers)
        old_layout.addWidget(self.lives_table)
        layout.addWidget(self.old_group)

        btn_layout = QHBoxLayout()
        self.refresh_btn = QPushButton('检查衰退状态')
        self.refresh_btn.setObjectName("primaryButton")
        self.refresh_btn.clicked.connect(self._refresh)
        btn_layout.addWidget(self.refresh_btn)
        self.rebirth_btn = QPushButton('手动测试重生')
        self.rebirth_btn.setObjectName("dangerButton")
        self.rebirth_btn.clicked.connect(self._manual_rebirth)
        btn_layout.addWidget(self.rebirth_btn)
        self.fragments_btn = QPushButton('记忆碎片')
        self.fragments_btn.clicked.connect(self._open_fragments)
        btn_layout.addWidget(self.fragments_btn)
        layout.addLayout(btn_layout)

        self.status_hint = QLabel('')
        self.status_hint.setWordWrap(True)
        self.status_hint.setStyleSheet(f'color: {COLORS["muted"]};')
        layout.addWidget(self.status_hint)

    def _refresh(self):
        try:
            life = self.rebirth_manager.get_current_life()
            if life:
                stage = str(life.get('status', 'normal'))
                gen = str(life.get('generation', '?'))
                created = str(life.get('created_at', ''))[:16]
                self.stage_label.setText(stage)
                tone = 'danger' if stage in ('decaying', 'archived') else ('yellow' if stage == 'fading' else 'green')
                self.stage_label.setStyleSheet(f'color: {COLORS.get(tone, COLORS["green"])}; font-weight: 800;')
                self.gen_label.setText(gen)
                self.created_label.setText(created)
                last_time = self.db.get_last_interaction_time()
                inactive_days = self.rebirth_manager.calculate_inactive_days()
                self.last_interaction_label.setText(str(last_time)[:16] if last_time else '无记录')
                self.inactive_days_label.setText(f'{inactive_days} 天')
                self.status_desc_label.setText(get_stage_description(stage))
            else:
                self.stage_label.setText('无活跃世代')
                self.gen_label.setText('-')
                self.created_label.setText('-')

            lives = self.rebirth_manager.list_lives()
            archived = [l for l in lives if l.get('status') == 'archived']
            self.lives_table.setRowCount(len(archived))
            for i, l in enumerate(archived):
                self.lives_table.setItem(i, 0, QTableWidgetItem(str(l.get('generation', '?'))))
                self.lives_table.setItem(i, 1, QTableWidgetItem(str(l.get('status', ''))))
                self.lives_table.setItem(i, 2, QTableWidgetItem(str(l.get('archived_at', ''))[:16]))
                self.lives_table.setItem(i, 3, QTableWidgetItem(str(l.get('archived_reason', ''))))
            self.lives_table.resizeColumnsToContents()
        except Exception as exc:
            self.status_hint.setText(f'刷新失败: {exc}')

    def _manual_rebirth(self):
        msg = '确定要手动测试重生吗？\n\n这不会删除旧记忆，只会封存当前世代并创建新世代。'
        reply = QMessageBox.question(self, '确认重生', msg, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.rebirth_manager.rebirth_if_needed(force=True)
                self.status_hint.setText('重生已完成。旧世代已封存，新世代已创建。')
                self._refresh()
            except Exception as exc:
                self.status_hint.setText(f'重生失败: {exc}')

    def _open_fragments(self):
        from ui.memory_fragments_dialog import MemoryFragmentsDialog
        dialog = MemoryFragmentsDialog(self.db, parent=self)
        dialog.exec()
        self._refresh()
