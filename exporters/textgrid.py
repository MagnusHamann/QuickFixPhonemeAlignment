"""Praat TextGrid exporter."""

from __future__ import annotations

from pathlib import Path

from alignment.models import AlignmentResult


def write_textgrid(path: Path, result: AlignmentResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    xmax = _seconds(result.duration_ms)
    word_intervals = [(word.start_ms, word.end_ms, word.text) for word in result.words]
    phone_intervals = [
        (phone.start_ms, phone.end_ms, phone.symbol)
        for word in result.words
        for phone in word.phones
    ]
    lines = [
        'File type = "ooTextFile"',
        'Object class = "TextGrid"',
        "",
        "xmin = 0",
        f"xmax = {xmax:.6f}",
        "tiers? <exists>",
        "size = 2",
        "item []:",
    ]
    lines.extend(_tier_lines(1, "words", result.duration_ms, word_intervals))
    lines.extend(_tier_lines(2, "phones", result.duration_ms, phone_intervals))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _tier_lines(index: int, name: str, duration_ms: int, intervals: list[tuple[int, int, str]]) -> list[str]:
    filled = _with_gaps(duration_ms, intervals)
    lines = [
        f"    item [{index}]:",
        '        class = "IntervalTier"',
        f'        name = "{_escape_textgrid(name)}"',
        "        xmin = 0",
        f"        xmax = {_seconds(duration_ms):.6f}",
        f"        intervals: size = {len(filled)}",
    ]
    for interval_index, (start_ms, end_ms, label) in enumerate(filled, start=1):
        lines.extend(
            [
                f"        intervals [{interval_index}]:",
                f"            xmin = {_seconds(start_ms):.6f}",
                f"            xmax = {_seconds(end_ms):.6f}",
                f'            text = "{_escape_textgrid(label)}"',
            ]
        )
    return lines


def _with_gaps(duration_ms: int, intervals: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    filled: list[tuple[int, int, str]] = []
    cursor = 0
    for raw_start, raw_end, label in sorted(intervals, key=lambda item: (item[0], item[1])):
        start = max(0, min(duration_ms, int(raw_start)))
        end = max(start, min(duration_ms, int(raw_end)))
        if start > cursor:
            filled.append((cursor, start, ""))
        if end > start:
            filled.append((start, end, label))
            cursor = end
    if cursor < duration_ms:
        filled.append((cursor, duration_ms, ""))
    if not filled:
        filled.append((0, max(1, duration_ms), ""))
    return filled


def _seconds(ms: int) -> float:
    return ms / 1000.0


def _escape_textgrid(text: str) -> str:
    return text.replace('"', '""')

