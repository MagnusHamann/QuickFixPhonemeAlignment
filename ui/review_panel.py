"""Editable alignment review panel."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from alignment.models import AlignmentResult, PhoneInterval, WordInterval, validate_intervals
from ui.waveform_widget import WaveformWidget


class ReviewPanel(QWidget):
    """Shows and edits one alignment result."""

    export_requested = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.result: AlignmentResult | None = None
        self.current_word_index = 0
        self._loading = False

        self.summary = QLabel("No alignment selected")
        self.summary.setWordWrap(True)
        self.waveform = WaveformWidget()

        self.word_table = QTableWidget(0, 5)
        self.phone_table = QTableWidget(0, 5)
        self.split_word_button = QPushButton("Split Word")
        self.merge_word_button = QPushButton("Merge Word")
        self.split_phone_button = QPushButton("Split Phone")
        self.merge_phone_button = QPushButton("Merge Phone")
        self.rerun_word_button = QPushButton("Rerun Word")
        self.save_button = QPushButton("Save Reviewed Exports")

        self._build_ui()
        self._wire_events()
        self._update_buttons()

    def _build_ui(self) -> None:
        self.word_table.setHorizontalHeaderLabels(["Word", "Start ms", "End ms", "Confidence", "Flags"])
        self.phone_table.setHorizontalHeaderLabels(["Phone", "Start ms", "End ms", "Confidence", "Flags"])
        for table in (self.word_table, self.phone_table):
            table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
            table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
            table.setSelectionBehavior(QTableWidget.SelectRows)
            table.setAlternatingRowColors(True)

        word_controls = QHBoxLayout()
        word_controls.addWidget(self.split_word_button)
        word_controls.addWidget(self.merge_word_button)
        word_controls.addStretch(1)

        phone_controls = QHBoxLayout()
        phone_controls.addWidget(self.split_phone_button)
        phone_controls.addWidget(self.merge_phone_button)
        phone_controls.addWidget(self.rerun_word_button)
        phone_controls.addStretch(1)

        words_widget = QWidget()
        words_layout = QVBoxLayout(words_widget)
        words_layout.setContentsMargins(0, 0, 0, 0)
        words_layout.addWidget(QLabel("Word tier"))
        words_layout.addWidget(self.word_table)
        words_layout.addLayout(word_controls)

        phones_widget = QWidget()
        phones_layout = QVBoxLayout(phones_widget)
        phones_layout.setContentsMargins(0, 0, 0, 0)
        phones_layout.addWidget(QLabel("Phoneme tier"))
        phones_layout.addWidget(self.phone_table)
        phones_layout.addLayout(phone_controls)

        tables = QSplitter(Qt.Horizontal)
        tables.addWidget(words_widget)
        tables.addWidget(phones_widget)
        tables.setStretchFactor(0, 1)
        tables.setStretchFactor(1, 1)

        bottom = QHBoxLayout()
        bottom.addWidget(self.save_button)
        bottom.addStretch(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.summary)
        layout.addWidget(self.waveform)
        layout.addWidget(tables, stretch=1)
        layout.addLayout(bottom)

    def _wire_events(self) -> None:
        self.word_table.currentCellChanged.connect(self._word_selection_changed)
        self.word_table.itemChanged.connect(self._word_item_changed)
        self.phone_table.itemChanged.connect(self._phone_item_changed)
        self.waveform.result_changed.connect(self._waveform_changed)
        self.split_word_button.clicked.connect(self.split_selected_word)
        self.merge_word_button.clicked.connect(self.merge_selected_word)
        self.split_phone_button.clicked.connect(self.split_selected_phone)
        self.merge_phone_button.clicked.connect(self.merge_selected_phone)
        self.rerun_word_button.clicked.connect(self.rerun_selected_word)
        self.save_button.clicked.connect(self.save_exports)

    def set_result(self, result: AlignmentResult | None) -> None:
        self.result = result
        self.current_word_index = 0
        self.waveform.set_result(result)
        self.refresh()

    def refresh(self) -> None:
        self._loading = True
        try:
            self._refresh_summary()
            self._refresh_words()
            self._refresh_phones()
        finally:
            self._loading = False
        self._update_buttons()

    def _refresh_summary(self) -> None:
        if not self.result:
            self.summary.setText("No alignment selected")
            return
        issues = validate_intervals(self.result)
        issue_text = f" Review issues: {', '.join(issues)}." if issues else ""
        flag_text = f" Flags: {', '.join(self.result.flags)}." if self.result.flags else ""
        self.summary.setText(
            f"{self.result.recording_id}: {len(self.result.words)} words, {self.result.phone_count} phones, "
            f"{self.result.duration_ms} ms.{flag_text}{issue_text}"
        )

    def _refresh_words(self) -> None:
        self.word_table.setRowCount(0 if not self.result else len(self.result.words))
        if not self.result:
            return
        for row, word in enumerate(self.result.words):
            values = [
                word.text,
                str(word.start_ms),
                str(word.end_ms),
                "" if word.confidence is None else f"{word.confidence:.2f}",
                ", ".join(word.flags),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (3, 4):
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.word_table.setItem(row, column, item)
        if self.result.words:
            self.current_word_index = min(self.current_word_index, len(self.result.words) - 1)
            self.word_table.selectRow(self.current_word_index)

    def _refresh_phones(self) -> None:
        self.phone_table.setRowCount(0)
        word = self._current_word()
        if not word:
            return
        self.phone_table.setRowCount(len(word.phones))
        for row, phone in enumerate(word.phones):
            values = [
                phone.symbol,
                str(phone.start_ms),
                str(phone.end_ms),
                "" if phone.confidence is None else f"{phone.confidence:.2f}",
                ", ".join(phone.flags),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (3, 4):
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.phone_table.setItem(row, column, item)
        if word.phones:
            self.phone_table.selectRow(0)

    def _word_selection_changed(self, current_row: int, current_column: int, previous_row: int, previous_column: int) -> None:
        if self._loading or not self.result or current_row < 0:
            return
        self.current_word_index = min(current_row, len(self.result.words) - 1)
        self._loading = True
        try:
            self._refresh_phones()
        finally:
            self._loading = False
        self._update_buttons()

    def _word_item_changed(self, item: QTableWidgetItem) -> None:
        if self._loading or not self.result:
            return
        row = item.row()
        if row < 0 or row >= len(self.result.words):
            return
        word = self.result.words[row]
        try:
            if item.column() == 0:
                word.text = item.text().strip() or word.text
            elif item.column() == 1:
                word.start_ms = int(item.text())
            elif item.column() == 2:
                word.end_ms = int(item.text())
        except ValueError:
            QMessageBox.warning(self, "Invalid value", "Start and end times must be integer milliseconds.")
        self.waveform.update()
        self.refresh()

    def _phone_item_changed(self, item: QTableWidgetItem) -> None:
        if self._loading:
            return
        word = self._current_word()
        if not word or item.row() < 0 or item.row() >= len(word.phones):
            return
        phone = word.phones[item.row()]
        try:
            if item.column() == 0:
                phone.symbol = item.text().strip() or phone.symbol
            elif item.column() == 1:
                phone.start_ms = int(item.text())
            elif item.column() == 2:
                phone.end_ms = int(item.text())
        except ValueError:
            QMessageBox.warning(self, "Invalid value", "Start and end times must be integer milliseconds.")
        self.waveform.update()
        self.refresh()

    def _waveform_changed(self) -> None:
        if self._loading:
            return
        self.refresh()

    def split_selected_word(self) -> None:
        if not self.result:
            return
        row = self.word_table.currentRow()
        if row < 0 or row >= len(self.result.words):
            return
        word = self.result.words[row]
        if word.duration_ms < 2:
            return
        original_end = word.end_ms
        midpoint = word.start_ms + word.duration_ms // 2
        first_phones = word.phones[: max(1, len(word.phones) // 2)]
        second_phones = word.phones[len(first_phones) :]
        word.end_ms = midpoint
        word.phones = first_phones
        new_word = WordInterval(
            text=f"{word.text}_2",
            start_ms=midpoint,
            end_ms=original_end,
            phones=second_phones,
            confidence=word.confidence,
            flags=[*word.flags, "manual_split"],
        )
        new_word.end_ms = self.result.words[row + 1].start_ms if row + 1 < len(self.result.words) else self.result.duration_ms
        if not new_word.phones:
            new_word.phones = [PhoneInterval("SPN", new_word.start_ms, new_word.end_ms, flags=["manual_split"])]
        _redistribute_phones(word)
        _redistribute_phones(new_word)
        self.result.words.insert(row + 1, new_word)
        self.current_word_index = row
        self.waveform.update()
        self.refresh()

    def merge_selected_word(self) -> None:
        if not self.result:
            return
        row = self.word_table.currentRow()
        if row < 0 or row + 1 >= len(self.result.words):
            return
        word = self.result.words[row]
        next_word = self.result.words.pop(row + 1)
        word.text = f"{word.text}_{next_word.text}"
        word.end_ms = next_word.end_ms
        word.phones.extend(next_word.phones)
        word.flags = sorted(set([*word.flags, *next_word.flags, "manual_merge"]))
        self.current_word_index = row
        self.waveform.update()
        self.refresh()

    def split_selected_phone(self) -> None:
        word = self._current_word()
        if not word:
            return
        row = self.phone_table.currentRow()
        if row < 0 or row >= len(word.phones):
            return
        phone = word.phones[row]
        if phone.duration_ms < 2:
            return
        midpoint = phone.start_ms + phone.duration_ms // 2
        new_phone = PhoneInterval(
            symbol=f"{phone.symbol}_2",
            start_ms=midpoint,
            end_ms=phone.end_ms,
            confidence=phone.confidence,
            flags=[*phone.flags, "manual_split"],
        )
        phone.end_ms = midpoint
        phone.flags = sorted(set([*phone.flags, "manual_split"]))
        word.phones.insert(row + 1, new_phone)
        self.waveform.update()
        self.refresh()

    def merge_selected_phone(self) -> None:
        word = self._current_word()
        if not word:
            return
        row = self.phone_table.currentRow()
        if row < 0 or row + 1 >= len(word.phones):
            return
        phone = word.phones[row]
        next_phone = word.phones.pop(row + 1)
        phone.symbol = f"{phone.symbol}+{next_phone.symbol}"
        phone.end_ms = next_phone.end_ms
        phone.flags = sorted(set([*phone.flags, *next_phone.flags, "manual_merge"]))
        self.waveform.update()
        self.refresh()

    def rerun_selected_word(self) -> None:
        word = self._current_word()
        if not word:
            return
        _redistribute_phones(word)
        word.flags = sorted(set([*word.flags, "word_rerun"]))
        self.waveform.update()
        self.refresh()

    def save_exports(self) -> None:
        if self.result:
            self.export_requested.emit(self.result)

    def _current_word(self):
        if not self.result or not self.result.words:
            return None
        self.current_word_index = max(0, min(self.current_word_index, len(self.result.words) - 1))
        return self.result.words[self.current_word_index]

    def _update_buttons(self) -> None:
        has_result = self.result is not None and bool(self.result.words)
        word = self._current_word()
        has_phones = bool(word and word.phones)
        for button in (
            self.split_word_button,
            self.merge_word_button,
            self.split_phone_button,
            self.merge_phone_button,
            self.rerun_word_button,
            self.save_button,
        ):
            button.setEnabled(has_result)
        self.split_phone_button.setEnabled(has_phones)
        self.merge_phone_button.setEnabled(has_phones and len(word.phones) > 1 if word else False)


def _redistribute_phones(word) -> None:
    if not word.phones:
        return
    duration = max(1, word.end_ms - word.start_ms)
    cursor = word.start_ms
    for index, phone in enumerate(word.phones, start=1):
        phone.start_ms = cursor
        phone.end_ms = word.end_ms if index == len(word.phones) else word.start_ms + int(round(duration * index / len(word.phones)))
        cursor = phone.end_ms
