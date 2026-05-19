"""Transcript parsing, normalization, and tokenization."""

from __future__ import annotations

import json
import re
from pathlib import Path

from alignment.models import Token


TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?")
TEXTGRID_TEXT_RE = re.compile(r'text\s*=\s*"(.*)"')
EMPTY_TEXTGRID_LABELS = {"", "<sil>", "sil", "sp", "spn", "noise", "[noise]"}
NUMBER_WORDS = {
    "0": "zero",
    "1": "one",
    "2": "two",
    "3": "three",
    "4": "four",
    "5": "five",
    "6": "six",
    "7": "seven",
    "8": "eight",
    "9": "nine",
    "10": "ten",
    "11": "eleven",
    "12": "twelve",
    "13": "thirteen",
    "14": "fourteen",
    "15": "fifteen",
    "16": "sixteen",
    "17": "seventeen",
    "18": "eighteen",
    "19": "nineteen",
    "20": "twenty",
}


def read_transcript(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".txt", ".lab"}:
        return path.read_text(encoding="utf-8", errors="replace")
    if suffix == ".json":
        return _read_json_transcript(path)
    if suffix == ".textgrid":
        return _read_textgrid_transcript(path)
    raise ValueError(f"Unsupported transcript format: {path.suffix}")


def tokenize_transcript(text: str, lowercase: bool = True) -> list[Token]:
    normalized = _normalize_spaces(text)
    if lowercase:
        normalized = normalized.lower()
    matches = list(TOKEN_RE.finditer(normalized))
    tokens: list[Token] = []
    next_starts_sentence = True
    for match_index, match in enumerate(matches):
        original = match.group(0)
        token_text = _normalize_token(original)
        flags: list[str] = []
        positions: list[str] = []
        if "'" in original:
            flags.append("apostrophe_removed")
        if any(char.isdigit() for char in original):
            flags.append("number_normalized" if original in NUMBER_WORDS else "contains_digit")
        next_start = matches[match_index + 1].start() if match_index + 1 < len(matches) else len(normalized)
        after_token = normalized[match.end() : next_start]
        sentence_final = match_index == len(matches) - 1 or bool(re.search(r"[.!?]+", after_token))
        if next_starts_sentence:
            positions.append("sentence_initial")
        if sentence_final:
            positions.append("sentence_final")
        if not next_starts_sentence and not sentence_final:
            positions.append("sentence_medial")
        next_starts_sentence = sentence_final
        if token_text:
            tokens.append(
                Token(
                    text=token_text,
                    original=original,
                    index=len(tokens),
                    flags=tuple(flags),
                    positions=tuple(positions),
                )
            )
    return tokens


def transcript_preview(tokens: list[Token], limit: int = 18) -> str:
    words = [token.text for token in tokens[:limit]]
    suffix = " ..." if len(tokens) > limit else ""
    return " ".join(words) + suffix


def _normalize_spaces(text: str) -> str:
    text = text.replace("\r", " ").replace("\n", " ")
    text = text.replace("-", " ")
    return re.sub(r"\s+", " ", text).strip()


def _normalize_token(token: str) -> str:
    if token in NUMBER_WORDS:
        return NUMBER_WORDS[token]
    return token.replace("'", "")


def _read_json_transcript(path: Path) -> str:
    data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    chunks: list[str] = []
    _collect_text(data, chunks)
    return " ".join(chunks)


def _collect_text(value, chunks: list[str]) -> None:
    if isinstance(value, dict):
        if isinstance(value.get("text"), str):
            chunks.append(value["text"])
            return
        for key in ("segments", "transcription", "words", "items"):
            if key in value:
                _collect_text(value[key], chunks)
        return
    if isinstance(value, list):
        for item in value:
            _collect_text(item, chunks)


def _read_textgrid_transcript(path: Path) -> str:
    labels: list[str] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = TEXTGRID_TEXT_RE.search(line.strip())
        if not match:
            continue
        label = match.group(1).replace('""', '"').strip()
        if label.lower() not in EMPTY_TEXTGRID_LABELS:
            labels.append(label)
    return " ".join(labels)
