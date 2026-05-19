"""Main window for QuickFixPhonemeAlignment."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Qt, Slot
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from align.batch_processor import AlignmentBatchProcessor
from alignment.models import AlignmentResult, CorpusItem
from exporters.bundle import write_alignment_bundle
from ffmpeg.ffmpeg_runner import FFmpegRunner, find_ffmpeg_tools
from ingest.file_utils import discover_corpus, human_size
from ui.alignment_options_panel import AlignmentOptionsPanel
from ui.drag_drop_widget import DragDropWidget
from ui.review_panel import ReviewPanel


class AlignmentWindow(QMainWindow):
    """Top-level UI for local phoneme alignment."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("QuickFixPhonemeAlignment")
        self.records: list[CorpusItem] = []
        self.results: dict[Path, AlignmentResult] = {}
        self.worker_thread: QThread | None = None
        self.worker: AlignmentBatchProcessor | None = None
        self.runner = FFmpegRunner()

        self.drop_zone = DragDropWidget(
            "Drop audio, transcripts, folders, or lexicons here\nSupported: WAV, MP3, M4A, MP4, WEBM + TXT, LAB, JSON, TextGrid"
        )
        self.table = QTableWidget(0, 6)
        self.options_panel = AlignmentOptionsPanel()
        self.review_panel = ReviewPanel()
        self.start_button = QPushButton("Start Alignment")
        self.cancel_button = QPushButton("Cancel")
        self.progress = QProgressBar()
        self.log = QPlainTextEdit()
        self.status = QStatusBar()

        self._build_ui()
        self._wire_events()
        self._check_ffmpeg()

    def _build_ui(self) -> None:
        add_files = QAction("Add files", self)
        add_folder = QAction("Add folder", self)
        clear = QAction("Clear list", self)
        self.toolbar = self.addToolBar("Files")
        self.toolbar.addAction(add_files)
        self.toolbar.addAction(add_folder)
        self.toolbar.addAction(clear)
        add_files.triggered.connect(self.choose_files)
        add_folder.triggered.connect(self.choose_folder)
        clear.triggered.connect(self.clear_files)

        self.table.setHorizontalHeaderLabels(["Item", "Type", "Transcript", "Status", "Size", "Notes"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setAlternatingRowColors(True)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(self.drop_zone)
        left_layout.addWidget(QLabel("Corpus import"))
        left_layout.addWidget(self.table)

        import_splitter = QSplitter(Qt.Horizontal)
        import_splitter.addWidget(left)
        import_splitter.addWidget(self.options_panel)
        import_splitter.setStretchFactor(0, 4)
        import_splitter.setStretchFactor(1, 1)

        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)
        self.cancel_button.setEnabled(False)
        self.progress.setRange(0, 100)

        bottom_buttons = QHBoxLayout()
        bottom_buttons.addWidget(self.start_button)
        bottom_buttons.addWidget(self.cancel_button)
        bottom_buttons.addWidget(self.progress)

        log_widget = QWidget()
        log_layout = QVBoxLayout(log_widget)
        log_layout.setContentsMargins(0, 0, 0, 0)
        log_layout.addWidget(QLabel("Processing log"))
        log_layout.addWidget(self.log)

        lower_splitter = QSplitter(Qt.Horizontal)
        lower_splitter.addWidget(self.review_panel)
        lower_splitter.addWidget(log_widget)
        lower_splitter.setStretchFactor(0, 3)
        lower_splitter.setStretchFactor(1, 1)

        root_splitter = QSplitter(Qt.Vertical)
        root_splitter.addWidget(import_splitter)
        root_splitter.addWidget(lower_splitter)
        root_splitter.setStretchFactor(0, 2)
        root_splitter.setStretchFactor(1, 3)

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.addWidget(root_splitter, stretch=1)
        root_layout.addLayout(bottom_buttons)

        self.setCentralWidget(root)
        self.setStatusBar(self.status)
        self.status.showMessage("Ready")

        self.setStyleSheet(
            """
            QPushButton {
                min-height: 30px;
                padding: 6px 12px;
            }
            QPushButton#Primary {
                font-weight: 600;
            }
            QPlainTextEdit {
                background: #101827;
                color: #d7e1f0;
                font-family: Consolas, Menlo, monospace;
            }
            """
        )
        self.start_button.setObjectName("Primary")

    def _wire_events(self) -> None:
        self.drop_zone.paths_dropped.connect(self.add_paths)
        self.start_button.clicked.connect(self.start_alignment)
        self.cancel_button.clicked.connect(self.cancel_alignment)
        self.table.currentCellChanged.connect(self.table_selection_changed)
        self.review_panel.export_requested.connect(self.save_reviewed_exports)

    def _check_ffmpeg(self) -> None:
        ffmpeg, ffprobe = find_ffmpeg_tools()
        if not ffmpeg or not ffprobe:
            self.status.showMessage("FFmpeg not found; WAV header and estimated duration fallback enabled")
            self.log.appendPlainText("FFmpeg/FFprobe not found. Non-WAV durations may be estimated.")
            return
        self.runner.ffmpeg_path = ffmpeg
        self.runner.ffprobe_path = ffprobe
        self.status.showMessage(f"Using FFmpeg: {ffmpeg}")

    @Slot()
    def choose_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Choose corpus files",
            "",
            "Corpus files (*.wav *.mp3 *.m4a *.mp4 *.webm *.txt *.lab *.json *.TextGrid *.dict *.dic *.lex *.lexicon *.tsv *.csv)",
        )
        if paths:
            self.add_paths(paths)

    @Slot()
    def choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose a folder")
        if folder:
            self.add_paths([folder])

    @Slot(list)
    def add_paths(self, raw_paths: list[str]) -> None:
        try:
            discovery = discover_corpus([Path(path) for path in raw_paths])
        except ValueError as exc:
            QMessageBox.warning(self, "Input problem", str(exc))
            return

        if not discovery.items:
            QMessageBox.information(self, "No corpus files", "No supported corpus files were found.")
            return

        existing = {self._record_key(record) for record in self.records}
        added = 0
        for item in discovery.items:
            key = self._record_key(item)
            if key in existing:
                continue
            self.records.append(item)
            existing.add(key)
            added += 1

        if discovery.lexicon_paths:
            self.options_panel.set_dictionary_path(discovery.lexicon_paths[0])
        if discovery.ignored_paths:
            self.log.appendPlainText(f"Ignored {len(discovery.ignored_paths)} unsupported file(s).")

        self.refresh_table()
        self.status.showMessage(f"Added {added} row(s). {len(self.records)} total.")

    def refresh_table(self) -> None:
        self.table.setRowCount(len(self.records))
        for row, record in enumerate(self.records):
            size = ""
            path = record.audio_path or record.transcript_path or record.lexicon_path
            if path and path.exists():
                size = human_size(path.stat().st_size)
            values = [
                record.display_name,
                record.kind,
                record.transcript_path.name if record.transcript_path else "",
                record.status,
                size,
                ", ".join(record.dependency_notes()),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if path:
                    item.setToolTip(str(path))
                self.table.setItem(row, column, item)

    @Slot()
    def clear_files(self) -> None:
        self.records.clear()
        self.results.clear()
        self.refresh_table()
        self.review_panel.set_result(None)
        self.status.showMessage("Corpus list cleared")

    @Slot()
    def start_alignment(self) -> None:
        if not self.records:
            QMessageBox.information(self, "No files", "Drop or choose at least one corpus file first.")
            return
        alignable = [record for record in self.records if record.can_align]
        if not alignable:
            QMessageBox.information(self, "Nothing alignable", "Add audio with a matching transcript before alignment.")
            return

        options = self.options_panel.selected_options()
        try:
            options.validate()
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid options", str(exc))
            return

        self.log.clear()
        self.progress.setValue(0)
        self.start_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.status.showMessage("Aligning...")

        self.worker_thread = QThread(self)
        self.worker = AlignmentBatchProcessor(self.records, options, self.runner)
        self.worker.moveToThread(self.worker_thread)

        self.worker_thread.started.connect(self.worker.run)
        self.worker.log_message.connect(self.append_log)
        self.worker.progress_changed.connect(self.progress.setValue)
        self.worker.status_changed.connect(self.status.showMessage)
        self.worker.result_ready.connect(self.alignment_result_ready)
        self.worker.finished.connect(self.alignment_finished)
        self.worker.finished.connect(self.worker_thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker_thread.finished.connect(self.worker_thread.deleteLater)
        self.worker_thread.start()

    @Slot()
    def cancel_alignment(self) -> None:
        if self.worker:
            self.worker.cancel()
            self.append_log("Cancellation requested. Current local record will finish or stop before the next record.")

    @Slot(str)
    def append_log(self, message: str) -> None:
        self.log.appendPlainText(message)

    @Slot(object, object)
    def alignment_result_ready(self, item: CorpusItem, result: AlignmentResult) -> None:
        if item.audio_path:
            self.results[item.audio_path.resolve()] = result
        self.refresh_table()
        current_row = self.table.currentRow()
        if current_row < 0 or self.records[current_row] is item:
            self.review_panel.set_result(result)

    @Slot(int, int)
    def alignment_finished(self, completed: int, failed: int) -> None:
        self.start_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.worker = None
        self.worker_thread = None
        self.refresh_table()
        self.status.showMessage(f"Done. Completed: {completed}. Failed: {failed}.")
        QMessageBox.information(self, "Alignment complete", f"Completed: {completed}\nFailed: {failed}")

    @Slot(int, int, int, int)
    def table_selection_changed(self, current_row: int, current_column: int, previous_row: int, previous_column: int) -> None:
        if current_row < 0 or current_row >= len(self.records):
            self.review_panel.set_result(None)
            return
        record = self.records[current_row]
        if record.audio_path:
            self.review_panel.set_result(self.results.get(record.audio_path.resolve()))
        else:
            self.review_panel.set_result(None)

    @Slot(object)
    def save_reviewed_exports(self, result: AlignmentResult) -> None:
        options = self.options_panel.selected_options()
        try:
            created = write_alignment_bundle(result, options)
        except Exception as exc:
            QMessageBox.warning(self, "Export failed", str(exc))
            return
        for path in created:
            self.log.appendPlainText(f"Created reviewed export: {path}")
        QMessageBox.information(self, "Reviewed exports saved", f"Created {len(created)} export file(s).")

    def _record_key(self, record: CorpusItem) -> tuple[str, str, str]:
        return (
            str(record.audio_path.resolve()) if record.audio_path else "",
            str(record.transcript_path.resolve()) if record.transcript_path else "",
            str(record.lexicon_path.resolve()) if record.lexicon_path else "",
        )

