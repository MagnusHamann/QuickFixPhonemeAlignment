"""File discovery and safe output paths for QuickFixPhonemeAlignment."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from alignment.models import CorpusItem


SUPPORTED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".mp4", ".webm"}
SUPPORTED_TRANSCRIPT_EXTENSIONS = {".txt", ".lab", ".json", ".textgrid"}
SUPPORTED_LEXICON_EXTENSIONS = {".dict", ".dic", ".lex", ".lexicon", ".tsv", ".csv"}
OUTPUT_FOLDER_NAME = "QuickFixPhonemeAlignment"


@dataclass(frozen=True)
class CorpusDiscovery:
    items: list[CorpusItem]
    lexicon_paths: list[Path]
    ignored_paths: list[Path]


def is_supported_audio(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS


def is_supported_transcript(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_TRANSCRIPT_EXTENSIONS


def is_supported_lexicon(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_LEXICON_EXTENSIONS


def collect_supported_files(paths: list[Path]) -> tuple[list[Path], list[Path]]:
    files: list[Path] = []
    ignored: list[Path] = []
    for path in paths:
        expanded = path.expanduser()
        if expanded.is_file():
            if _is_supported_file(expanded):
                files.append(expanded)
            else:
                ignored.append(expanded)
            continue
        if expanded.is_dir():
            for child in sorted(expanded.rglob("*")):
                if not child.is_file():
                    continue
                if OUTPUT_FOLDER_NAME in child.parts or ".venv" in child.parts or ".tools" in child.parts:
                    continue
                if _is_supported_file(child):
                    files.append(child)
                else:
                    ignored.append(child)
            continue
        raise ValueError(f"Path not found: {path}")
    return files, ignored


def discover_corpus(paths: list[Path]) -> CorpusDiscovery:
    files, ignored = collect_supported_files(paths)
    audio_by_stem: dict[str, list[Path]] = {}
    transcript_by_stem: dict[str, list[Path]] = {}
    lexicons: list[Path] = []

    for file_path in files:
        key = file_path.stem.lower()
        if is_supported_audio(file_path):
            audio_by_stem.setdefault(key, []).append(file_path)
        elif is_supported_transcript(file_path):
            transcript_by_stem.setdefault(key, []).append(file_path)
        elif is_supported_lexicon(file_path):
            lexicons.append(file_path)

    items: list[CorpusItem] = []
    used_transcripts: set[Path] = set()

    for stem in sorted(audio_by_stem):
        for audio_path in sorted(audio_by_stem[stem]):
            transcript_path = _best_transcript_match(audio_path, transcript_by_stem.get(stem, []))
            flags: list[str] = []
            kind = "audio + transcript" if transcript_path else "audio only"
            if transcript_path:
                used_transcripts.add(transcript_path)
            else:
                flags.append("no transcript available")
            items.append(CorpusItem(audio_path=audio_path, transcript_path=transcript_path, kind=kind, flags=flags))

    for stem in sorted(transcript_by_stem):
        for transcript_path in sorted(transcript_by_stem[stem]):
            if transcript_path not in used_transcripts:
                items.append(
                    CorpusItem(
                        transcript_path=transcript_path,
                        kind="transcript only",
                        flags=["missing audio"],
                    )
                )

    for lexicon_path in sorted(lexicons):
        items.append(CorpusItem(lexicon_path=lexicon_path, kind="dictionary / lexicon asset"))

    return CorpusDiscovery(items=items, lexicon_paths=sorted(lexicons), ignored_paths=ignored)


def human_size(size_bytes: int) -> str:
    amount = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return f"{amount:.1f} {unit}" if unit != "B" else f"{int(amount)} B"
        amount /= 1024
    return f"{size_bytes} B"


def output_directory_for(input_file: Path) -> Path:
    return input_file.parent / OUTPUT_FOLDER_NAME


def unique_output_path(input_file: Path, suffix: str, extension: str) -> Path:
    output_dir = output_directory_for(input_file)
    output_dir.mkdir(parents=True, exist_ok=True)
    candidate = output_dir / f"{input_file.stem}_{suffix}{extension}"
    if not candidate.exists():
        return candidate

    for index in range(2, 10000):
        numbered = output_dir / f"{input_file.stem}_{suffix}_{index}{extension}"
        if not numbered.exists():
            return numbered

    raise FileExistsError(f"Could not create a unique output name for {input_file.name}")


def _is_supported_file(path: Path) -> bool:
    return is_supported_audio(path) or is_supported_transcript(path) or is_supported_lexicon(path)


def _best_transcript_match(audio_path: Path, candidates: list[Path]) -> Path | None:
    if not candidates:
        return None
    preferred_order = [".lab", ".txt", ".json", ".textgrid"]
    by_suffix = {candidate.suffix.lower(): candidate for candidate in sorted(candidates)}
    for suffix in preferred_order:
        if suffix in by_suffix:
            return by_suffix[suffix]
    return sorted(candidates)[0]

