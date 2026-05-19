"""CSV summary exporter."""

from __future__ import annotations

import csv
from pathlib import Path

from alignment.models import AlignmentResult


def write_csv(path: Path, result: AlignmentResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "recording_id",
                "word",
                "word_start_ms",
                "word_end_ms",
                "phone",
                "phone_start_ms",
                "phone_end_ms",
                "confidence",
                "flags",
            ]
        )
        for word in result.words:
            if not word.phones:
                writer.writerow(
                    [
                        result.recording_id,
                        word.text,
                        word.start_ms,
                        word.end_ms,
                        "",
                        "",
                        "",
                        word.confidence or "",
                        ";".join(word.flags),
                    ]
                )
                continue
            for phone in word.phones:
                writer.writerow(
                    [
                        result.recording_id,
                        word.text,
                        word.start_ms,
                        word.end_ms,
                        phone.symbol,
                        phone.start_ms,
                        phone.end_ms,
                        phone.confidence or word.confidence or "",
                        ";".join([*word.flags, *phone.flags]),
                    ]
                )

