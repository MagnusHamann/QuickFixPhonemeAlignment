"""Alignment target and linguistic-context filtering."""

from __future__ import annotations

import re

from alignment.models import AlignmentOptions, AlignmentResult, WordInterval
from lexicon.pronunciation import normalize_lookup_key


IPA_PHONE_ALIASES = {
    "ʃ": "SH",
    "ʒ": "ZH",
    "θ": "TH",
    "ð": "DH",
    "ŋ": "NG",
    "ɹ": "R",
    "ɚ": "ER",
    "ɝ": "ER",
    "ə": "AH",
    "ɑ": "AA",
    "æ": "AE",
    "ʌ": "AH",
    "ɔ": "AO",
    "ɛ": "EH",
    "ɪ": "IH",
    "i": "IY",
    "ʊ": "UH",
    "u": "UW",
    "tʃ": "CH",
    "dʒ": "JH",
}

KEYBOARD_PHONE_ALIASES = {
    "sh": "SH",
    "zh": "ZH",
    "th": "TH",
    "dh": "DH",
    "ng": "NG",
    "ch": "CH",
    "jh": "JH",
    "j": "JH",
    "y": "Y",
    "r": "R",
}


def apply_alignment_scope(result: AlignmentResult, options: AlignmentOptions) -> AlignmentResult:
    """Apply word, position, and following-phone targeting to a result."""
    target_indices = _matching_word_indices(result, options)
    has_scope = _has_scope_filter(options)
    result.metadata["scope"] = {
        "mode": options.alignment_mode,
        "target_word": options.target_word.strip(),
        "position_filter": options.position_filter,
        "following_phoneme": options.following_phoneme.strip(),
    }

    if options.alignment_mode == "specific_word":
        result.words = [word for index, word in enumerate(result.words) if index in target_indices]
        result.flags.append("scope:specific_word")
        if not result.words:
            result.flags.append("no_scope_matches")
        return result

    result.flags.append("scope:phonemes_in_words")
    if not has_scope:
        return result

    for index, word in enumerate(result.words):
        if index in target_indices:
            word.flags = _append_once(word.flags, "scope_match")
            continue
        word.phones = []
        word.flags = _append_once(word.flags, "phones_out_of_scope")
    if not target_indices:
        result.flags.append("no_scope_matches")
    return result


def normalize_phone_symbol(value: str) -> str:
    raw = value.strip().strip("/[]").strip()
    compact = re.sub(r"\s+", "", raw)
    lowered = compact.lower()
    if lowered in IPA_PHONE_ALIASES:
        return IPA_PHONE_ALIASES[lowered]
    if lowered in KEYBOARD_PHONE_ALIASES:
        return KEYBOARD_PHONE_ALIASES[lowered]
    return re.sub(r"[^A-Z]", "", compact.upper())


def _matching_word_indices(result: AlignmentResult, options: AlignmentOptions) -> set[int]:
    return {
        index
        for index, word in enumerate(result.words)
        if _matches_target_word(word, options.target_word)
        and _matches_position(word, options.position_filter)
        and _matches_following_phone(result.words, index, options.following_phoneme)
    }


def _matches_target_word(word: WordInterval, target_word: str) -> bool:
    target = normalize_lookup_key(target_word)
    if not target:
        return True
    return normalize_lookup_key(word.text) == target


def _matches_position(word: WordInterval, position_filter: str) -> bool:
    if position_filter == "any":
        return True
    return position_filter in word.flags


def _matches_following_phone(words: list[WordInterval], index: int, following_phoneme: str) -> bool:
    requested = [normalize_phone_symbol(part) for part in re.split(r"[,;]+", following_phoneme) if part.strip()]
    requested = [phone for phone in requested if phone]
    if not requested:
        return True
    previous = _previous_phone(words, index)
    if not previous:
        return False
    return normalize_phone_symbol(previous) in requested


def _previous_phone(words: list[WordInterval], index: int) -> str | None:
    if index <= 0:
        return None
    for word in reversed(words[:index]):
        if word.phones:
            return word.phones[-1].symbol
    return None


def _has_scope_filter(options: AlignmentOptions) -> bool:
    return bool(options.target_word.strip() or options.following_phoneme.strip() or options.position_filter != "any")


def _append_once(values: list[str], value: str) -> list[str]:
    if value in values:
        return values
    return [*values, value]

