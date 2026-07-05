
"""V0.8 weekly report dialog."""

from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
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

from ui.theme import apply_dialog_theme, badge, section_title


class ReportDialog(QDialog):
    def __init__(self, db, report_manager, title_manager, settings, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self.report_manager = report_manager
        self.title_manager = title_manager
        self.settings = settings or {}
        self.current_report_id: int | None = None
        self.report_list: list[dict] = []

        self.setWindowTitle("\u89c2\u5bdf\u62a5\u544a")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setMinimumSize(720, 520)
        apply_dialog_theme(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)
        root.addWidget(section_title("观察报告", "基于脱敏聚合统计生成。它看起来像审计，其实更像乱码兽的周记。"))

        # Toolbar
        toolbar = QHBoxLayout()
        self.week_combo = QComboBox()
        self._populate_weeks()
        toolbar.addWidget(QLabel("\u5468\u671f\uff1a"))
        toolbar.addWidget(self.week_combo)
        self.generate_button = QPushButton("\u751f\u6210\u672c\u5468\u62a5\u544a")
        self.generate_button.setObjectName("primaryButton")
        toolbar.addWidget(self.generate_button)
        toolbar.addStretch(1)
        root.addLayout(toolbar)

        # Action buttons
        action_bar = QHBoxLayout()
        self.refresh_button = QPushButton("\u5237\u65b0")
        self.copy_button = QPushButton("\u590d\u5236")
        self.export_md_button = QPushButton("\u5bfc\u51fa Markdown")
        self.export_txt_button = QPushButton("\u5bfc\u51fa TXT")
        self.delete_button = QPushButton("\u5220\u9664")
        self.delete_button.setObjectName("dangerButton")
        action_bar.addWidget(self.refresh_button)
        action_bar.addWidget(self.copy_button)
        action_bar.addWidget(self.export_md_button)
        action_bar.addWidget(self.export_txt_button)
        action_bar.addStretch(1)
        action_bar.addWidget(self.delete_button)
        root.addLayout(action_bar)

        # Content area
        content_layout = QHBoxLayout()
        self.history_list = QListWidget()
        self.history_list.setMinimumWidth(220)
        self.history_list.setMaximumWidth(280)
        self.report_text = QTextEdit()
        self.report_text.setReadOnly(True)
        content_layout.addWidget(self.history_list)
        content_layout.addWidget(self.report_text, stretch=1)
        root.addLayout(content_layout)

        # Title status bar
        status_layout = QHBoxLayout()
        self.title_status = QLabel("")
        status_layout.addWidget(self.title_status)
        status_layout.addStretch(1)
        root.addLayout(status_layout)

        # Connections
        self.generate_button.clicked.connect(self.on_generate)
        self.refresh_button.clicked.connect(self.refresh_history)
        self.copy_button.clicked.connect(self.on_copy)
        self.export_md_button.clicked.connect(self.on_export_md)
        self.export_txt_button.clicked.connect(self.on_export_txt)
        self.delete_button.clicked.connect(self.on_delete)
        self.history_list.currentRowChanged.connect(self.on_select_report)
        self.week_combo.currentIndexChanged.connect(self.on_week_changed)

        self.refresh_history()
        if self.report_list:
            self.history_list.setCurrentRow(0)

    def _populate_weeks(self) -> None:
        self.week_combo.clear()
        today = date.today()
        for i in range(12):
            end_dt = today - timedelta(weeks=i)
            start_dt = end_dt - timedelta(days=end_dt.weekday())
            label = f"{start_dt.isoformat()} ~ {end_dt.isoformat()}"
            self.week_combo.addItem(label, (start_dt.isoformat(), end_dt.isoformat()))

    def refresh_history(self) -> None:
        self.report_list = self.report_manager.list_reports(limit=50)
        self.history_list.clear()
        for r in self.report_list:
            label = f"{r.get('period_start', '')} ~ {r.get('period_end', '')}"
            if r.get("title_id"):
                label += f" [{r['title_id']}]"
            item = QListWidgetItem(label)
            self.history_list.addItem(item)

    def on_generate(self) -> None:
        self.generate_button.setEnabled(False)
        self.generate_button.setText("\u751f\u6210\u4e2d...")
        QApplication.processEvents()

        try:
            period_start, period_end = self.week_combo.currentData()
            report = self.report_manager.build_weekly_report(
                period_start=period_start,
                period_end=period_end,
            )
            # Collect stats for saving
            stats = self.report_manager.collect_stats(period_start, period_end)
            report_id = self.report_manager.save_report(report, stats)

            # Record behavior event
            try:
                self.db.save_behavior_event(
                    event_type="report_generated",
                    action_name="notice_user",
                    speech_category="report",
                    reason="weekly_report",
                    state_delta={},
                    state_snapshot=self.db.load_pet_state() or {},
                    metadata={
                        "report_id": report_id,
                        "period_start": period_start,
                        "period_end": period_end,
                    },
                )
            except Exception:
                pass

            # Unlock titles based on stats
            if self.title_manager:
                try:
                    self.title_manager.eval_and_unlock(stats)
                except Exception:
                    pass

            self.refresh_history()
            # Find the newly created report and select it
            for i, r in enumerate(self.report_list):
                if r.get("id") == report_id:
                    self.history_list.setCurrentRow(i)
                    break
            else:
                if self.report_list:
                    self.history_list.setCurrentRow(0)

            self.current_report_id = report_id
        except Exception as exc:
            QMessageBox.warning(self, "\u62a5\u544a\u751f\u6210\u5931\u8d25", f"{type(exc).__name__}: {exc}")
        finally:
            self.generate_button.setEnabled(True)
            self.generate_button.setText("\u751f\u6210\u672c\u5468\u62a5\u544a")

    def on_select_report(self, row: int) -> None:
        if row < 0 or row >= len(self.report_list):
            self.report_text.clear()
            self.current_report_id = None
            return
        report = self.report_list[row]
        self.current_report_id = report.get("id")
        full = self.report_manager.get_report(self.current_report_id)
        if full:
            content = str(full.get("content_markdown", ""))
            title = str(full.get("title", ""))
            display = f"# {title}\n\n{content}"
            self.report_text.setMarkdown(display) if hasattr(self.report_text, 'setMarkdown') else self.report_text.setPlainText(display)
            # Update title status
            tid = full.get("title_id")
            if tid:
                try:
                    title_info = self.db.get_title(tid)
                    if title_info and title_info["unlocked"]:
                        self.title_status.setText(f"\u672c\u5468\u79f0\u53f7\uff1a{title_info['title_name']}")
                    else:
                        self.title_status.setText("")
                except Exception:
                    self.title_status.setText("")
            else:
                self.title_status.setText("")
        else:
            self.report_text.clear()

    def on_copy(self) -> None:
        if not self.current_report_id:
            return
        report = self.report_manager.get_report(self.current_report_id)
        if not report:
            return
        QApplication.clipboard().setText(str(report.get("content_markdown", "")))
        self.report_text.setPlainText("\u5df2\u590d\u5236\u5230\u526a\u8d34\u677f\u3002" if not report.get("content_markdown") else self.report_text.toPlainText())

    def on_export_md(self) -> None:
        if not self.current_report_id:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "\u5bfc\u51fa Markdown \u62a5\u544a",
            "weekly_report.md",
            "Markdown Files (*.md)",
        )
        if not path:
            return
        if self.report_manager.export_report_markdown(self.current_report_id, path):
            QMessageBox.information(self, "\u5bfc\u51fa\u5b8c\u6210", f"\u62a5\u544a\u5df2\u5bfc\u51fa\u5230\uff1a\n{path}")
        else:
            QMessageBox.warning(self, "\u5bfc\u51fa\u5931\u8d25", "\u62a5\u544a\u5bfc\u51fa\u5931\u8d25\uff0c\u8bf7\u68c0\u67e5\u6587\u4ef6\u8def\u5f84\u3002")

    def on_export_txt(self) -> None:
        if not self.current_report_id:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "\u5bfc\u51fa TXT \u62a5\u544a",
            "weekly_report.txt",
            "Text Files (*.txt)",
        )
        if not path:
            return
        if self.report_manager.export_report_txt(self.current_report_id, path):
            QMessageBox.information(self, "\u5bfc\u51fa\u5b8c\u6210", f"\u62a5\u544a\u5df2\u5bfc\u51fa\u5230\uff1a\n{path}")
        else:
            QMessageBox.warning(self, "\u5bfc\u51fa\u5931\u8d25", "\u62a5\u544a\u5bfc\u51fa\u5931\u8d25\uff0c\u8bf7\u68c0\u67e5\u6587\u4ef6\u8def\u5f84\u3002")

    def on_delete(self) -> None:
        if not self.current_report_id:
            return
        reply = QMessageBox.question(
            self, "\u5220\u9664\u62a5\u544a",
            "\u786e\u5b9a\u5220\u9664\u8fd9\u4efd\u62a5\u544a\u5417\uff1f",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.report_manager.delete_report(self.current_report_id)
        self.current_report_id = None
        self.report_text.clear()
        self.refresh_history()

    def on_week_changed(self) -> None:
        pass
