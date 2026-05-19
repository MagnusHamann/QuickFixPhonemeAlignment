"""RTF export helpers for reviewed alignment summaries."""

from __future__ import annotations

from pathlib import Path

from alignment.models import AlignmentResult


def _escape_code_unit(unit: int) -> str:
    signed = unit if unit < 32768 else unit - 65536
    return f"\\u{signed}?"


def rtf_escape(text: str) -> str:
    parts: list[str] = []
    for char in text:
        if char == "\\":
            parts.append("\\\\")
        elif char == "{":
            parts.append("\\{")
        elif char == "}":
            parts.append("\\}")
        elif char == "\n":
            parts.append("\\par\n")
        elif ord(char) < 128:
            parts.append(char)
        else:
            encoded = char.encode("utf-16le")
            units = [encoded[index] + (encoded[index + 1] << 8) for index in range(0, len(encoded), 2)]
            parts.extend(_escape_code_unit(unit) for unit in units)
    return "".join(parts)


def write_rtf(path: Path, result: AlignmentResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = alignment_lines(result)
    body = "\\par\n".join(rtf_escape(line) for line in lines)
    content = (
        "{\\rtf1\\ansi\\deff0\n"
        "{\\fonttbl{\\f0 Calibri;}}\n"
        "\\fs22\n"
        f"\\b Alignment: {rtf_escape(result.recording_id)}\\b0\\par\n"
        "\\par\n"
        f"{body}\n"
        "}\n"
    )
    path.write_text(content, encoding="utf-8")


def alignment_lines(result: AlignmentResult) -> list[str]:
    lines = [
        f"Audio: {result.audio_path}",
        f"Transcript: {result.transcript_path}",
        f"Duration: {result.duration_ms} ms",
        f"Flags: {', '.join(result.flags) if result.flags else 'none'}",
        "",
    ]
    for word in result.words:
        phones = " ".join(f"{phone.symbol}[{phone.start_ms}-{phone.end_ms}]" for phone in word.phones)
        flags = f" flags={','.join(word.flags)}" if word.flags else ""
        lines.append(f"{word.text} [{word.start_ms}-{word.end_ms}]{flags}: {phones}")
    return lines

