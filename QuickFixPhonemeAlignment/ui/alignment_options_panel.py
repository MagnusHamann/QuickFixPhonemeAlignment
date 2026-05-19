"""Options panel for QuickFixPhonemeAlignment."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from alignment.models import AlignmentOptions
from ffmpeg.ffmpeg_runner import find_ffmpeg_tools


class AlignmentOptionsPanel(QWidget):
    """Collects local alignment settings."""

    options_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)

        self.dictionary_path = QLineEdit()
        self.dictionary_path.setPlaceholderText("Optional pronunciation dictionary")
        self.dictionary_browse = QPushButton("Browse")

        self.lowercase = QCheckBox("Lowercase transcript tokens")
        self.lowercase.setChecked(True)
        self.g2p_unknowns = QCheckBox("Generate local pronunciations for unknown words")
        self.g2p_unknowns.setChecked(True)

        self.alignment_mode = QComboBox()
        self.alignment_mode.addItem("Align phonemes in selected words (or all if no word is specified)", "phonemes_in_words")
        self.alignment_mode.addItem("Align specific word", "specific_word")
        self.target_word = QLineEdit()
        self.target_word.setPlaceholderText("Optional word, e.g. hello")
        self.position_filter = QComboBox()
        self.position_filter.addItem("Any sentence position", "any")
        self.position_filter.addItem("Sentence initial only", "sentence_initial")
        self.position_filter.addItem("Sentence medial only", "sentence_medial")
        self.position_filter.addItem("Sentence final only", "sentence_final")
        self.following_phoneme = QLineEdit()
        self.following_phoneme.setPlaceholderText("Optional IPA or letters, e.g. s, sh, tʃ, /ŋ/")

        self.export_textgrid = QCheckBox("TextGrid")
        self.export_json = QCheckBox("JSON")
        self.export_rtf = QCheckBox("RTF")
        self.export_csv = QCheckBox("CSV summary")
        for checkbox in (self.export_textgrid, self.export_json, self.export_rtf, self.export_csv):
            checkbox.setChecked(True)

        self.refresh_dependencies = QPushButton("Refresh local check")

        self._build_layout()
        self._wire_events()
        self.refresh_dependency_status()

    def _build_layout(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        status_group = QGroupBox("Local setup")
        status_layout = QVBoxLayout(status_group)
        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.refresh_dependencies)

        lexicon_group = QGroupBox("Pronunciation")
        lexicon_layout = QFormLayout(lexicon_group)
        dictionary_row = QHBoxLayout()
        dictionary_row.addWidget(self.dictionary_path)
        dictionary_row.addWidget(self.dictionary_browse)
        lexicon_layout.addRow("Dictionary", dictionary_row)
        lexicon_layout.addRow(self.lowercase)
        lexicon_layout.addRow(self.g2p_unknowns)

        target_group = QGroupBox("Alignment target")
        target_layout = QFormLayout(target_group)
        target_layout.addRow("Mode", self.alignment_mode)
        target_layout.addRow("Word", self.target_word)
        target_layout.addRow("Position", self.position_filter)
        target_layout.addRow("Following phoneme", self.following_phoneme)

        output_group = QGroupBox("Exports")
        output_layout = QVBoxLayout(output_group)
        output_layout.addWidget(self.export_textgrid)
        output_layout.addWidget(self.export_json)
        output_layout.addWidget(self.export_rtf)
        output_layout.addWidget(self.export_csv)

        for button in (self.dictionary_browse, self.refresh_dependencies):
            button.setCursor(Qt.PointingHandCursor)

        layout.addWidget(status_group)
        layout.addWidget(lexicon_group)
        layout.addWidget(target_group)
        layout.addWidget(output_group)
        layout.addStretch(1)

    def _wire_events(self) -> None:
        self.dictionary_browse.clicked.connect(self.choose_dictionary)
        self.refresh_dependencies.clicked.connect(self.refresh_dependency_status)
        self.dictionary_path.textChanged.connect(self.options_changed)
        self.target_word.textChanged.connect(self.options_changed)
        self.following_phoneme.textChanged.connect(self.options_changed)
        self.alignment_mode.currentIndexChanged.connect(self.options_changed)
        self.position_filter.currentIndexChanged.connect(self.options_changed)
        for checkbox in (
            self.lowercase,
            self.g2p_unknowns,
            self.export_textgrid,
            self.export_json,
            self.export_rtf,
            self.export_csv,
        ):
            checkbox.toggled.connect(self.options_changed)

    def refresh_dependency_status(self) -> None:
        ffmpeg, ffprobe = find_ffmpeg_tools()
        if ffmpeg and ffprobe:
            self.status_label.setText(f"Ready: FFmpeg and FFprobe found at {ffmpeg}")
        else:
            self.status_label.setText("FFmpeg/FFprobe not found. WAV files still use header duration; other audio durations may be estimated.")

    def choose_dictionary(self) -> None:
        current = self.dictionary_path.text().strip()
        start_dir = str(Path(current).parent) if current else ""
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Choose pronunciation dictionary",
            start_dir,
            "Lexicon files (*.dict *.dic *.lex *.lexicon *.tsv *.csv);;All files (*)",
        )
        if path:
            self.dictionary_path.setText(path)

    def set_dictionary_path(self, path: Path) -> None:
        if not self.dictionary_path.text().strip():
            self.dictionary_path.setText(str(path))

    def selected_options(self) -> AlignmentOptions:
        return AlignmentOptions(
            dictionary_path=self.dictionary_path.text().strip(),
            lowercase=self.lowercase.isChecked(),
            g2p_unknowns=self.g2p_unknowns.isChecked(),
            alignment_mode=str(self.alignment_mode.currentData() or "phonemes_in_words"),
            target_word=self.target_word.text().strip(),
            position_filter=str(self.position_filter.currentData() or "any"),
            following_phoneme=self.following_phoneme.text().strip(),
            export_textgrid=self.export_textgrid.isChecked(),
            export_json=self.export_json.isChecked(),
            export_rtf=self.export_rtf.isChecked(),
            export_csv=self.export_csv.isChecked(),
        )
