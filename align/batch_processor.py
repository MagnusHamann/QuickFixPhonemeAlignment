"""Sequential local alignment worker."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from align.draft_aligner import DraftAlignmentEngine
from align.mfa_aligner import MfaAlignmentEngine
from align.targeting import apply_alignment_scope
from alignment.models import AlignmentOptions, CorpusItem, validate_intervals
from exporters.bundle import write_alignment_bundle
from ffmpeg.ffmpeg_runner import FFmpegRunner
from ingest.transcripts import read_transcript, tokenize_transcript, transcript_preview
from lexicon.pronunciation import PronunciationResolver


class AlignmentBatchProcessor(QObject):
    """Runs transcript-first local draft alignment and export."""

    log_message = Signal(str)
    progress_changed = Signal(int)
    status_changed = Signal(str)
    result_ready = Signal(object, object)
    finished = Signal(int, int)

    def __init__(self, items: list[CorpusItem], options: AlignmentOptions, runner: FFmpegRunner) -> None:
        super().__init__()
        self.items = items
        self.options = options
        self.runner = runner
        self.engine = DraftAlignmentEngine()
        self.mfa_engine = MfaAlignmentEngine()
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    @Slot()
    def run(self) -> None:
        try:
            self.options.validate()
        except Exception as exc:
            self.log_message.emit(f"Invalid alignment options: {exc}")
            self.finished.emit(0, len(self.items))
            return

        alignable = [item for item in self.items if item.can_align]
        skipped = len(self.items) - len(alignable)
        if skipped:
            self.log_message.emit(f"Skipping {skipped} non-alignable import row(s).")
        if not alignable:
            self.finished.emit(0, len(self.items))
            return

        dictionary_path = Path(self.options.dictionary_path).expanduser() if self.options.dictionary_path.strip() else None
        try:
            resolver = PronunciationResolver(dictionary_path=dictionary_path, use_g2p=self.options.g2p_unknowns)
        except Exception as exc:
            self.log_message.emit(f"Could not load pronunciation dictionary: {exc}")
            self.finished.emit(0, len(alignable))
            return

        completed = 0
        failed = 0
        total = len(alignable)

        for index, item in enumerate(alignable, start=1):
            if self._cancelled:
                self.log_message.emit("Alignment cancelled.")
                break

            assert item.audio_path is not None
            assert item.transcript_path is not None
            item.status = "Aligning"
            self.status_changed.emit(f"Aligning {index} of {total}: {item.audio_path.name}")
            self.log_message.emit("")
            self.log_message.emit(f"Processing: {item.audio_path}")
            self.log_message.emit(f"Transcript: {item.transcript_path}")

            try:
                transcript_text = read_transcript(item.transcript_path)
                tokens = tokenize_transcript(transcript_text, lowercase=self.options.lowercase)
                if not tokens:
                    raise RuntimeError("Transcript did not contain alignment-ready tokens.")
                self.log_message.emit(f"Tokens: {len(tokens)} ({transcript_preview(tokens)})")

                if self.options.alignment_backend == "mfa":
                    result = self.mfa_engine.align(item, self.options, self.log_message.emit)
                else:
                    pronunciations = resolver.resolve(tokens)
                    unresolved = [entry.token.text for entry in pronunciations if entry.source == "unresolved"]
                    generated = [entry.token.text for entry in pronunciations if entry.source == "g2p"]
                    if unresolved:
                        self.log_message.emit(f"Missing pronunciations: {', '.join(unresolved[:20])}")
                    if generated:
                        self.log_message.emit(f"Generated local G2P pronunciations: {', '.join(generated[:20])}")
                    result = self.engine.align(item.audio_path, item.transcript_path, pronunciations, self.runner)
                result.metadata["local_presets"] = {
                    "whisper_executable": self.options.whisper_executable,
                    "whisper_model_path": self.options.whisper_model_path,
                    "alignment_backend": self.options.alignment_backend,
                    "mfa_executable": self.options.mfa_executable,
                    "mfa_acoustic_model_path": self.options.mfa_acoustic_model_path,
                    "mfa_dictionary_path": self.options.mfa_dictionary_path,
                }
                if self.options.mfa_executable and self.options.mfa_acoustic_model_path:
                    result.flags.append("mfa_preset_available")
                result = apply_alignment_scope(result, self.options)
                interval_issues = validate_intervals(result)
                if interval_issues:
                    result.flags.extend(f"review:{issue}" for issue in interval_issues)
                    self.log_message.emit(f"Review issues: {', '.join(interval_issues)}")

                created = write_alignment_bundle(result, self.options)
                for path in created:
                    self.log_message.emit(f"Created: {path}")

                item.status = "Aligned"
                self.result_ready.emit(item, result)
                completed += 1
            except Exception as exc:
                item.status = "Failed"
                failed += 1
                self.log_message.emit(f"Failed: {exc}")

            self.progress_changed.emit(int((index / total) * 100))

        if not self._cancelled:
            self.progress_changed.emit(100)
        self.finished.emit(completed, failed)
