"""Built-in local draft alignment engine."""

from __future__ import annotations

import contextlib
import wave
from dataclasses import dataclass
from pathlib import Path

from alignment.models import AlignmentResult, PhoneInterval, WordInterval
from lexicon.pronunciation import PronunciationEntry


@dataclass(frozen=True)
class DurationInfo:
    duration_ms: int
    flags: tuple[str, ...] = ()


class DraftAlignmentEngine:
    """Create reviewable alignment intervals without uploading media."""

    name = "draft-local"

    def align(
        self,
        audio_path: Path,
        transcript_path: Path,
        pronunciations: list[PronunciationEntry],
        runner,
    ) -> AlignmentResult:
        duration = audio_duration(audio_path, runner, pronunciations)
        words = _allocate_words(duration.duration_ms, pronunciations)
        flags = ["draft_alignment_engine", "manual_review_required", *duration.flags]
        return AlignmentResult(
            recording_id=audio_path.stem,
            audio_path=audio_path,
            transcript_path=transcript_path,
            duration_ms=duration.duration_ms,
            words=words,
            flags=flags,
            metadata={"engine": self.name},
        )


def audio_duration(audio_path: Path, runner, pronunciations: list[PronunciationEntry]) -> DurationInfo:
    if runner and getattr(runner, "ready", False):
        try:
            probed = runner.probe(audio_path)
            seconds = probed.get("duration")
            if seconds:
                return DurationInfo(max(1, int(round(seconds * 1000))))
        except Exception:
            pass

    if audio_path.suffix.lower() == ".wav":
        with contextlib.suppress(Exception):
            with wave.open(str(audio_path), "rb") as handle:
                frames = handle.getnframes()
                rate = handle.getframerate()
                if rate:
                    return DurationInfo(max(1, int(round((frames / rate) * 1000))), ("duration_from_wav_header",))

    units = sum(max(1, len(entry.phones)) for entry in pronunciations)
    estimated = max(1000, units * 95)
    return DurationInfo(estimated, ("duration_estimated",))


def _allocate_words(duration_ms: int, pronunciations: list[PronunciationEntry]) -> list[WordInterval]:
    if not pronunciations:
        return []

    units = [max(1, len(entry.phones)) for entry in pronunciations]
    total_units = sum(units)
    words: list[WordInterval] = []
    cursor = 0
    cumulative = 0

    for index, (entry, unit_count) in enumerate(zip(pronunciations, units), start=1):
        cumulative += unit_count
        end_ms = duration_ms if index == len(pronunciations) else int(round((duration_ms * cumulative) / total_units))
        if end_ms <= cursor:
            end_ms = cursor + 1
        phones = _allocate_phones(cursor, end_ms, entry)
        word_flags = ["draft_timing", *entry.flags, *entry.token.positions]
        confidence = _entry_confidence(entry)
        words.append(
            WordInterval(
                text=entry.token.text,
                start_ms=cursor,
                end_ms=end_ms,
                phones=phones,
                confidence=confidence,
                flags=word_flags,
            )
        )
        cursor = end_ms
    return words


def _allocate_phones(start_ms: int, end_ms: int, entry: PronunciationEntry) -> list[PhoneInterval]:
    phones = entry.phones or ["SPN"]
    duration = max(1, end_ms - start_ms)
    intervals: list[PhoneInterval] = []
    cursor = start_ms
    for index, phone in enumerate(phones, start=1):
        phone_end = end_ms if index == len(phones) else start_ms + int(round((duration * index) / len(phones)))
        if phone_end <= cursor:
            phone_end = cursor + 1
        intervals.append(
            PhoneInterval(
                symbol=phone,
                start_ms=cursor,
                end_ms=phone_end,
                confidence=_entry_confidence(entry),
                flags=["draft_timing", entry.source],
            )
        )
        cursor = phone_end
    return intervals


def _entry_confidence(entry: PronunciationEntry) -> float:
    if entry.source == "dictionary":
        return 0.58
    if entry.source == "g2p":
        return 0.42
    return 0.12
