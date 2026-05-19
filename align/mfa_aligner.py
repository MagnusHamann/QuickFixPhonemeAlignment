"""Full Montreal Forced Aligner backend."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Callable

from alignment.models import AlignmentOptions, AlignmentResult, CorpusItem
from align.mfa_dependencies import MFA_ROOT_DIR
from align.textgrid_parser import parse_mfa_textgrid
from ingest.file_utils import output_directory_for
from ingest.transcripts import read_transcript


class MfaAlignmentEngine:
    """Run local MFA and convert its TextGrid output."""

    name = "mfa"

    def align(
        self,
        item: CorpusItem,
        options: AlignmentOptions,
        log: Callable[[str], None],
    ) -> AlignmentResult:
        if not item.audio_path or not item.transcript_path:
            raise RuntimeError("MFA alignment requires audio and transcript paths.")

        output_root = output_directory_for(item.audio_path)
        work_root = output_root / ".mfa_work" / item.recording_id
        corpus_dir = work_root / "corpus"
        export_dir = work_root / "aligned"
        if work_root.exists():
            shutil.rmtree(work_root, ignore_errors=True)
        corpus_dir.mkdir(parents=True, exist_ok=True)
        export_dir.mkdir(parents=True, exist_ok=True)

        audio_copy = corpus_dir / item.audio_path.name
        transcript_lab = corpus_dir / f"{item.audio_path.stem}.lab"
        shutil.copy2(item.audio_path, audio_copy)
        transcript_lab.write_text(_lab_text(item.transcript_path), encoding="utf-8")

        dictionary = options.mfa_dictionary_path.strip() or options.dictionary_path.strip()
        acoustic = options.mfa_acoustic_model_path.strip()
        command = [
            options.mfa_executable,
            "align",
            str(corpus_dir),
            dictionary,
            acoustic,
            str(export_dir),
            "--clean",
            "--overwrite",
        ]
        env = os.environ.copy()
        env["MFA_ROOT_DIR"] = str(MFA_ROOT_DIR)
        log("Running MFA: " + subprocess.list2cmdline(command))
        completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env)
        for line in completed.stdout.splitlines():
            if line.strip():
                log(line.rstrip())
        if completed.returncode != 0:
            raise RuntimeError(f"MFA exited with code {completed.returncode}.")

        textgrid = _find_textgrid(export_dir, item.audio_path.stem)
        if not textgrid:
            raise RuntimeError("MFA completed, but no TextGrid output was found.")
        result = parse_mfa_textgrid(textgrid, item.audio_path, item.transcript_path, item.recording_id)
        result.metadata["mfa_textgrid"] = str(textgrid)
        result.metadata["mfa_root_dir"] = str(MFA_ROOT_DIR)
        return result


def _lab_text(transcript_path: Path) -> str:
    return " ".join(read_transcript(transcript_path).split())


def _find_textgrid(folder: Path, stem: str) -> Path | None:
    exact_names = [f"{stem}.TextGrid", f"{stem}.textgrid"]
    for name in exact_names:
        candidate = folder / name
        if candidate.exists():
            return candidate
    candidates = sorted(folder.rglob("*.TextGrid")) + sorted(folder.rglob("*.textgrid"))
    return candidates[0] if candidates else None

