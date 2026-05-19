"""Parse MFA TextGrid output into app alignment models."""

from __future__ import annotations

import re
from pathlib import Path

from alignment.models import AlignmentResult, PhoneInterval, WordInterval


ITEM_RE = re.compile(r"item \[\d+\]:")
INTERVAL_RE = re.compile(r"intervals \[\d+\]:")
VALUE_RE = re.compile(r"([A-Za-z_]+)\s*=\s*(.*)")


def parse_mfa_textgrid(path: Path, audio_path: Path, transcript_path: Path, recording_id: str) -> AlignmentResult:
    tiers = _parse_textgrid_tiers(path)
    word_items = _intervals_from_tier(tiers, "words") or _intervals_from_tier(tiers, "word")
    phone_items = _intervals_from_tier(tiers, "phones") or _intervals_from_tier(tiers, "phone")

    words: list[WordInterval] = []
    for start_ms, end_ms, label in word_items:
        if not label:
            continue
        words.append(WordInterval(text=label, start_ms=start_ms, end_ms=end_ms, confidence=0.85, flags=["mfa_timing"]))

    for start_ms, end_ms, label in phone_items:
        if not label:
            continue
        phone = PhoneInterval(symbol=label, start_ms=start_ms, end_ms=end_ms, confidence=0.85, flags=["mfa_timing"])
        word = _container_word(words, start_ms, end_ms)
        if word:
            word.phones.append(phone)

    duration_ms = 0
    if words:
        duration_ms = max(word.end_ms for word in words)
    if phone_items:
        duration_ms = max(duration_ms, max(end for _, end, _ in phone_items))

    return AlignmentResult(
        recording_id=recording_id,
        audio_path=audio_path,
        transcript_path=transcript_path,
        duration_ms=duration_ms,
        words=words,
        flags=["mfa_alignment_engine"],
        metadata={"engine": "mfa"},
    )


def _parse_textgrid_tiers(path: Path) -> dict[str, list[tuple[int, int, str]]]:
    tiers: dict[str, list[tuple[int, int, str]]] = {}
    current_tier: str | None = None
    current_interval: dict[str, str] | None = None

    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if ITEM_RE.match(line):
            if current_tier and current_interval:
                _append_interval(tiers, current_tier, current_interval)
            current_tier = None
            current_interval = None
            continue
        if INTERVAL_RE.match(line):
            if current_tier and current_interval:
                _append_interval(tiers, current_tier, current_interval)
            current_interval = {}
            continue
        match = VALUE_RE.match(line)
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        if key == "name":
            current_tier = _unquote(value).lower()
            tiers.setdefault(current_tier, [])
        elif current_interval is not None and key in {"xmin", "xmax", "text"}:
            current_interval[key] = value

    if current_tier and current_interval:
        _append_interval(tiers, current_tier, current_interval)
    return tiers


def _append_interval(tiers: dict[str, list[tuple[int, int, str]]], tier: str, values: dict[str, str]) -> None:
    if not {"xmin", "xmax", "text"} <= set(values):
        return
    start_ms = int(round(float(values["xmin"]) * 1000))
    end_ms = int(round(float(values["xmax"]) * 1000))
    label = _unquote(values["text"]).strip()
    tiers.setdefault(tier, []).append((start_ms, end_ms, label))


def _intervals_from_tier(tiers: dict[str, list[tuple[int, int, str]]], name: str) -> list[tuple[int, int, str]]:
    for tier_name, intervals in tiers.items():
        if name in tier_name:
            return intervals
    return []


def _unquote(value: str) -> str:
    if value.startswith('"') and value.endswith('"'):
        value = value[1:-1]
    return value.replace('""', '"')


def _container_word(words: list[WordInterval], start_ms: int, end_ms: int) -> WordInterval | None:
    midpoint = start_ms + ((end_ms - start_ms) // 2)
    for word in words:
        if word.start_ms <= midpoint <= word.end_ms:
            return word
    return None

