"""Data models for QuickFixPhonemeAlignment."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class CorpusItem:
    """One imported corpus row."""

    audio_path: Path | None = None
    transcript_path: Path | None = None
    lexicon_path: Path | None = None
    kind: str = ""
    status: str = "Queued"
    flags: list[str] = field(default_factory=list)

    @property
    def recording_id(self) -> str:
        if self.audio_path:
            return self.audio_path.stem
        if self.transcript_path:
            return self.transcript_path.stem
        if self.lexicon_path:
            return self.lexicon_path.stem
        return "untitled"

    @property
    def display_name(self) -> str:
        if self.audio_path:
            return self.audio_path.name
        if self.transcript_path:
            return self.transcript_path.name
        if self.lexicon_path:
            return self.lexicon_path.name
        return self.recording_id

    @property
    def can_align(self) -> bool:
        return self.audio_path is not None and self.transcript_path is not None

    def dependency_notes(self) -> list[str]:
        notes = list(self.flags)
        if self.audio_path and not self.transcript_path:
            notes.append("no transcript available")
        if self.transcript_path and not self.audio_path:
            notes.append("transcript only")
        if self.lexicon_path:
            notes.append("lexicon asset")
        return notes


@dataclass(frozen=True)
class Token:
    text: str
    original: str
    index: int
    flags: tuple[str, ...] = ()
    positions: tuple[str, ...] = ()


@dataclass
class PhoneInterval:
    symbol: str
    start_ms: int
    end_ms: int
    confidence: float | None = None
    flags: list[str] = field(default_factory=list)

    @property
    def duration_ms(self) -> int:
        return max(0, self.end_ms - self.start_ms)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "symbol": self.symbol,
            "start_ms": self.start_ms,
            "end_ms": self.end_ms,
        }
        if self.confidence is not None:
            data["confidence"] = self.confidence
        if self.flags:
            data["flags"] = list(self.flags)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PhoneInterval":
        return cls(
            symbol=str(data.get("symbol", "")),
            start_ms=int(data.get("start_ms", 0)),
            end_ms=int(data.get("end_ms", 0)),
            confidence=data.get("confidence"),
            flags=list(data.get("flags", [])),
        )


@dataclass
class WordInterval:
    text: str
    start_ms: int
    end_ms: int
    phones: list[PhoneInterval] = field(default_factory=list)
    confidence: float | None = None
    flags: list[str] = field(default_factory=list)

    @property
    def duration_ms(self) -> int:
        return max(0, self.end_ms - self.start_ms)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "text": self.text,
            "start_ms": self.start_ms,
            "end_ms": self.end_ms,
            "phones": [phone.to_dict() for phone in self.phones],
        }
        if self.confidence is not None:
            data["confidence"] = self.confidence
        if self.flags:
            data["flags"] = list(self.flags)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WordInterval":
        return cls(
            text=str(data.get("text", "")),
            start_ms=int(data.get("start_ms", 0)),
            end_ms=int(data.get("end_ms", 0)),
            phones=[PhoneInterval.from_dict(phone) for phone in data.get("phones", [])],
            confidence=data.get("confidence"),
            flags=list(data.get("flags", [])),
        )


@dataclass
class AlignmentResult:
    recording_id: str
    audio_path: Path
    transcript_path: Path
    duration_ms: int
    words: list[WordInterval] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def phone_count(self) -> int:
        return sum(len(word.phones) for word in self.words)

    def to_dict(self) -> dict[str, Any]:
        return {
            "recording_id": self.recording_id,
            "audio_path": str(self.audio_path),
            "transcript_path": str(self.transcript_path),
            "duration_ms": self.duration_ms,
            "flags": list(self.flags),
            "metadata": dict(self.metadata),
            "words": [word.to_dict() for word in self.words],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AlignmentResult":
        return cls(
            recording_id=str(data.get("recording_id", "")),
            audio_path=Path(str(data.get("audio_path", ""))),
            transcript_path=Path(str(data.get("transcript_path", ""))),
            duration_ms=int(data.get("duration_ms", 0)),
            flags=list(data.get("flags", [])),
            metadata=dict(data.get("metadata", {})),
            words=[WordInterval.from_dict(word) for word in data.get("words", [])],
        )


@dataclass(frozen=True)
class AlignmentOptions:
    dictionary_path: str = ""
    whisper_executable: str = ""
    whisper_model_path: str = ""
    alignment_backend: str = "draft"
    mfa_executable: str = ""
    mfa_acoustic_model_path: str = ""
    mfa_dictionary_path: str = ""
    lowercase: bool = True
    g2p_unknowns: bool = True
    alignment_mode: str = "phonemes_in_words"
    target_word: str = ""
    position_filter: str = "any"
    following_phoneme: str = ""
    export_textgrid: bool = True
    export_json: bool = True
    export_rtf: bool = True
    export_csv: bool = True

    def validate(self) -> None:
        valid_backends = {"draft", "mfa"}
        valid_modes = {"specific_word", "phonemes_in_words"}
        valid_positions = {"any", "sentence_initial", "sentence_medial", "sentence_final"}
        if self.alignment_backend not in valid_backends:
            raise ValueError("Choose a valid alignment backend.")
        if self.alignment_mode not in valid_modes:
            raise ValueError("Choose a valid alignment mode.")
        if self.alignment_backend == "mfa":
            if not self.mfa_executable.strip():
                raise ValueError("Choose or install the local MFA executable for Full MFA mode.")
            if not self.mfa_acoustic_model_path.strip():
                raise ValueError("Choose or install an MFA acoustic model for Full MFA mode.")
            if not (self.mfa_dictionary_path.strip() or self.dictionary_path.strip()):
                raise ValueError("Choose or install an MFA dictionary for Full MFA mode.")
        if self.alignment_mode == "specific_word" and not self.target_word.strip():
            raise ValueError("Enter a word for Align specific word.")
        if self.position_filter not in valid_positions:
            raise ValueError("Choose a valid linguistic position filter.")
        if self.dictionary_path.strip() and not Path(self.dictionary_path).expanduser().exists():
            raise ValueError("The selected pronunciation dictionary was not found.")
        if not any((self.export_textgrid, self.export_json, self.export_rtf, self.export_csv)):
            raise ValueError("Select at least one export format.")


def validate_intervals(result: AlignmentResult) -> list[str]:
    """Return review issues for impossible or overlapping spans."""
    issues: list[str] = []
    previous_end = 0
    for index, word in enumerate(result.words, start=1):
        if word.end_ms < word.start_ms:
            issues.append(f"word {index} goes backward")
        if word.start_ms < previous_end:
            issues.append(f"word {index} overlaps the previous word")
        previous_end = max(previous_end, word.end_ms)

        phone_previous_end = word.start_ms
        for phone_index, phone in enumerate(word.phones, start=1):
            if phone.end_ms < phone.start_ms:
                issues.append(f"phone {phone_index} in word {index} goes backward")
            if phone.start_ms < phone_previous_end:
                issues.append(f"phone {phone_index} in word {index} overlaps the previous phone")
            if phone.start_ms < word.start_ms or phone.end_ms > word.end_ms:
                issues.append(f"phone {phone_index} in word {index} falls outside its word")
            phone_previous_end = max(phone_previous_end, phone.end_ms)
    return issues
