"""Local Montreal Forced Aligner discovery."""

from __future__ import annotations

import platform
import shutil
from dataclasses import dataclass
from pathlib import Path

from ffmpeg.ffmpeg_runner import PROJECT_ROOT


MFA_EXECUTABLE_NAMES = ("mfa.exe", "mfa")
MFA_MODEL_EXTENSIONS = {".zip"}
MFA_MODEL_MARKERS = {"meta.yaml", "final.mdl", "phones.txt"}


@dataclass(frozen=True)
class MfaDependencyStatus:
    mfa_path: str | None
    acoustic_model_path: str | None

    @property
    def ready(self) -> bool:
        return bool(self.mfa_path and self.acoustic_model_path)

    @property
    def missing_labels(self) -> list[str]:
        missing: list[str] = []
        if not self.mfa_path:
            missing.append("MFA executable")
        if not self.acoustic_model_path:
            missing.append("MFA acoustic model")
        return missing


def find_mfa_executable() -> str | None:
    search_roots = [
        PROJECT_ROOT / ".tools" / "mfa",
        PROJECT_ROOT / ".tools" / "mfa" / "bin",
        PROJECT_ROOT / ".tools" / "mfa" / "Scripts",
    ]
    names = MFA_EXECUTABLE_NAMES if platform.system() == "Windows" else tuple(name for name in MFA_EXECUTABLE_NAMES if not name.endswith(".exe"))
    for root in search_roots:
        for name in names:
            candidate = root / name
            if candidate.exists():
                return str(candidate)
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def find_mfa_acoustic_model() -> str | None:
    roots = [
        PROJECT_ROOT / "models" / "mfa",
        PROJECT_ROOT / ".tools" / "mfa" / "models",
    ]
    candidates: list[Path] = []
    for root in roots:
        if not root.exists():
            continue
        candidates.extend(path for path in root.rglob("*") if _looks_like_acoustic_model(path))
    if not candidates:
        return None
    candidates.sort(key=lambda path: (path.name.lower(), len(str(path))))
    return str(candidates[0])


def mfa_status() -> MfaDependencyStatus:
    return MfaDependencyStatus(
        mfa_path=find_mfa_executable(),
        acoustic_model_path=find_mfa_acoustic_model(),
    )


def _looks_like_acoustic_model(path: Path) -> bool:
    if path.is_file() and path.suffix.lower() in MFA_MODEL_EXTENSIONS:
        return True
    if path.is_dir():
        child_names = {child.name for child in path.iterdir()}
        return bool(child_names & MFA_MODEL_MARKERS)
    return False

