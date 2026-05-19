"""Local pronunciation resolution."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

from alignment.models import Token


BUILTIN_LEXICON = {
    "a": ["AH"],
    "again": ["AH", "G", "EH", "N"],
    "alignment": ["AH", "L", "AY", "N", "M", "AH", "N", "T"],
    "and": ["AE", "N", "D"],
    "audio": ["AO", "D", "IY", "OW"],
    "corpus": ["K", "AO", "R", "P", "AH", "S"],
    "file": ["F", "AY", "L"],
    "hello": ["HH", "AH", "L", "OW"],
    "is": ["IH", "Z"],
    "quick": ["K", "W", "IH", "K"],
    "quickfix": ["K", "W", "IH", "K", "F", "IH", "K", "S"],
    "sample": ["S", "AE", "M", "P", "AH", "L"],
    "test": ["T", "EH", "S", "T"],
    "the": ["DH", "AH"],
    "this": ["DH", "IH", "S"],
    "transcript": ["T", "R", "AE", "N", "S", "K", "R", "IH", "P", "T"],
    "word": ["W", "ER", "D"],
    "world": ["W", "ER", "L", "D"],
}

LETTER_PHONES = {
    "b": "B",
    "c": "K",
    "d": "D",
    "f": "F",
    "g": "G",
    "h": "HH",
    "j": "JH",
    "k": "K",
    "l": "L",
    "m": "M",
    "n": "N",
    "p": "P",
    "q": "K",
    "r": "R",
    "s": "S",
    "t": "T",
    "v": "V",
    "w": "W",
    "x": "K S",
    "y": "Y",
    "z": "Z",
}

DIGRAPH_PHONES = {
    "ch": "CH",
    "ck": "K",
    "ng": "NG",
    "ph": "F",
    "qu": "K W",
    "sh": "SH",
    "th": "TH",
    "wh": "W",
}

VOWEL_GROUP_PHONES = {
    "air": "EH R",
    "ar": "AA R",
    "ear": "IY R",
    "ee": "IY",
    "ea": "IY",
    "ai": "EY",
    "ay": "EY",
    "oa": "OW",
    "oo": "UW",
    "ou": "AW",
    "ow": "AW",
    "oi": "OY",
    "oy": "OY",
    "er": "ER",
    "ir": "ER",
    "ur": "ER",
    "a": "AE",
    "e": "EH",
    "i": "IH",
    "o": "OW",
    "u": "AH",
}


@dataclass(frozen=True)
class PronunciationEntry:
    token: Token
    phones: list[str]
    source: str
    flags: tuple[str, ...] = ()


class PronunciationResolver:
    """Resolve tokens against a local dictionary with optional local G2P fallback."""

    def __init__(self, dictionary_path: Path | None = None, use_g2p: bool = True) -> None:
        self.dictionary_path = dictionary_path
        self.use_g2p = use_g2p
        self.entries: dict[str, list[str]] = dict(BUILTIN_LEXICON)
        if dictionary_path:
            self.entries.update(load_pronunciation_dictionary(dictionary_path))

    def resolve(self, tokens: list[Token]) -> list[PronunciationEntry]:
        resolved: list[PronunciationEntry] = []
        for token in tokens:
            lookup_key = normalize_lookup_key(token.text)
            flags = list(token.flags)
            if lookup_key in self.entries:
                resolved.append(PronunciationEntry(token=token, phones=self.entries[lookup_key], source="dictionary", flags=tuple(flags)))
                continue
            if self.use_g2p:
                flags.append("generated_pronunciation")
                resolved.append(PronunciationEntry(token=token, phones=guess_pronunciation(lookup_key), source="g2p", flags=tuple(flags)))
                continue
            flags.append("missing_pronunciation")
            resolved.append(PronunciationEntry(token=token, phones=["UNK"], source="unresolved", flags=tuple(flags)))
        return resolved


def normalize_lookup_key(word: str) -> str:
    return re.sub(r"[^a-z0-9]", "", word.lower())


def load_pronunciation_dictionary(path: Path) -> dict[str, list[str]]:
    if path.suffix.lower() in {".csv", ".tsv"}:
        return _load_delimited_dictionary(path)
    return _load_plain_dictionary(path)


def guess_pronunciation(word: str) -> list[str]:
    phones: list[str] = []
    index = 0
    while index < len(word):
        matched = False
        for size in (3, 2):
            group = word[index : index + size]
            if group in VOWEL_GROUP_PHONES:
                phones.extend(VOWEL_GROUP_PHONES[group].split())
                index += size
                matched = True
                break
            if group in DIGRAPH_PHONES:
                phones.extend(DIGRAPH_PHONES[group].split())
                index += size
                matched = True
                break
        if matched:
            continue

        char = word[index]
        if char in VOWEL_GROUP_PHONES:
            phones.extend(VOWEL_GROUP_PHONES[char].split())
        elif char in LETTER_PHONES:
            phones.extend(LETTER_PHONES[char].split())
        elif char.isdigit():
            phones.append("SPN")
        index += 1
    return phones or ["SPN"]


def _load_plain_dictionary(path: Path) -> dict[str, list[str]]:
    entries: dict[str, list[str]] = {}
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        parts = re.split(r"\s+", line)
        if len(parts) < 2:
            continue
        word = _strip_variant_marker(parts[0])
        phones = [phone for phone in parts[1:] if phone]
        key = normalize_lookup_key(word)
        if key and phones:
            entries[key] = phones
    return entries


def _load_delimited_dictionary(path: Path) -> dict[str, list[str]]:
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    entries: dict[str, list[str]] = {}
    with path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
        reader = csv.reader(handle, delimiter=delimiter)
        for row in reader:
            if len(row) < 2:
                continue
            word = _strip_variant_marker(row[0].strip())
            phones_text = " ".join(cell.strip() for cell in row[1:] if cell.strip())
            phones = re.split(r"\s+", phones_text.strip())
            key = normalize_lookup_key(word)
            if key and phones:
                entries[key] = phones
    return entries


def _strip_variant_marker(word: str) -> str:
    return re.sub(r"\(\d+\)$", "", word)

