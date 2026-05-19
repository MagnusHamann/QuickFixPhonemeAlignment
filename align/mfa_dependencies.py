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
MFA_TOOLS_DIR = PROJECT_ROOT / ".tools" / "mfa"
MFA_ENV_DIR = MFA_TOOLS_DIR / "env"
MFA_ROOT_DIR = MFA_TOOLS_DIR / "root"
DEFAULT_MFA_ACOUSTIC_MODEL = "english_us_arpa"
DEFAULT_MFA_DICTIONARY_MODEL = "english_us_arpa"


@dataclass(frozen=True)
class MfaDependencyStatus:
    mfa_path: str | None
    acoustic_model_path: str | None
    dictionary_path: str | None

    @property
    def ready(self) -> bool:
        return bool(self.mfa_path and self.acoustic_model_path and self.dictionary_path)

    @property
    def missing_labels(self) -> list[str]:
        missing: list[str] = []
        if not self.mfa_path:
            missing.append("MFA executable")
        if not self.acoustic_model_path:
            missing.append("MFA acoustic model")
        if not self.dictionary_path:
            missing.append("MFA dictionary")
        return missing


def find_mfa_executable() -> str | None:
    search_roots = [
        MFA_ENV_DIR / "Scripts",
        MFA_ENV_DIR / "bin",
        MFA_TOOLS_DIR,
        MFA_TOOLS_DIR / "bin",
        MFA_TOOLS_DIR / "Scripts",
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
    if _saved_mfa_model_exists("acoustic", DEFAULT_MFA_ACOUSTIC_MODEL):
        return DEFAULT_MFA_ACOUSTIC_MODEL
    roots = [
        PROJECT_ROOT / "models" / "mfa",
        MFA_TOOLS_DIR / "models",
        MFA_ROOT_DIR / "pretrained_models" / "acoustic",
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


def find_mfa_dictionary_model() -> str | None:
    if _saved_mfa_model_exists("dictionary", DEFAULT_MFA_DICTIONARY_MODEL):
        return DEFAULT_MFA_DICTIONARY_MODEL
    roots = [
        PROJECT_ROOT / "models" / "mfa" / "dictionaries",
        MFA_TOOLS_DIR / "models" / "dictionaries",
        MFA_ROOT_DIR / "pretrained_models" / "dictionary",
    ]
    candidates: list[Path] = []
    for root in roots:
        if not root.exists():
            continue
        candidates.extend(
            path
            for path in root.rglob("*")
            if path.is_file() and path.suffix.lower() in {".dict", ".txt", ".yaml", ".yml", ".zip"}
        )
    if not candidates:
        return None
    candidates.sort(key=lambda path: (path.name.lower(), len(str(path))))
    return str(candidates[0])


def mfa_status() -> MfaDependencyStatus:
    return MfaDependencyStatus(
        mfa_path=find_mfa_executable(),
        acoustic_model_path=find_mfa_acoustic_model(),
        dictionary_path=find_mfa_dictionary_model(),
    )


def _looks_like_acoustic_model(path: Path) -> bool:
    if path.is_file() and path.suffix.lower() in MFA_MODEL_EXTENSIONS:
        return True
    if path.is_dir():
        child_names = {child.name for child in path.iterdir()}
        return bool(child_names & MFA_MODEL_MARKERS)
    return False


def _saved_mfa_model_exists(model_type: str, model_name: str) -> bool:
    root = MFA_ROOT_DIR / "pretrained_models" / model_type
    if not root.exists():
        return False
    patterns = (f"{model_name}.zip", model_name)
    return any((root / pattern).exists() for pattern in patterns)
