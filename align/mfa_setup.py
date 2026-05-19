"""Setup helper for local Montreal Forced Aligner installation and presets."""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import sys
import tarfile
import urllib.error
import urllib.request
import zipfile
import subprocess
from pathlib import Path
from typing import Callable

from align.mfa_dependencies import (
    DEFAULT_MFA_ACOUSTIC_MODEL,
    DEFAULT_MFA_DICTIONARY_MODEL,
    MFA_ENV_DIR,
    MFA_ROOT_DIR,
    MFA_TOOLS_DIR,
    find_mfa_executable,
    mfa_status,
)


MICROMAMBA_DIR = MFA_TOOLS_DIR / "micromamba"


def micromamba_platform() -> str:
    system = platform.system()
    machine = platform.machine().lower()
    if system == "Windows":
        return "win-64"
    if system == "Darwin":
        return "osx-arm64" if machine in {"arm64", "aarch64"} else "osx-64"
    if system == "Linux":
        return "linux-aarch64" if machine in {"aarch64", "arm64"} else "linux-64"
    raise RuntimeError(f"Unsupported platform for micromamba: {system} {machine}")


def micromamba_executable_path() -> Path:
    if platform.system() == "Windows":
        return MICROMAMBA_DIR / "Library" / "bin" / "micromamba.exe"
    return MICROMAMBA_DIR / "bin" / "micromamba"


def install_micromamba(progress: Callable[[str], None] = print) -> Path | None:
    existing = shutil.which("micromamba")
    if existing:
        return Path(existing)
    target = micromamba_executable_path()
    if target.exists():
        return target

    platform_name = micromamba_platform()
    url = f"https://micro.mamba.pm/api/micromamba/{platform_name}/latest"
    MFA_TOOLS_DIR.mkdir(parents=True, exist_ok=True)
    archive = MFA_TOOLS_DIR / "micromamba.tar.bz2"
    progress(f"Downloading micromamba for {platform_name}.")
    progress(f"Source: {url}")
    progress(f"Destination: {archive}")
    try:
        with urllib.request.urlopen(url, timeout=60) as response, archive.open("wb") as output:
            shutil.copyfileobj(response, output)
    except (OSError, urllib.error.URLError) as exc:
        archive.unlink(missing_ok=True)
        progress(f"Micromamba download failed: {exc}")
        return None

    try:
        with tarfile.open(archive, "r:bz2") as handle:
            handle.extractall(MICROMAMBA_DIR)
    except tarfile.TarError:
        with zipfile.ZipFile(archive) as handle:
            handle.extractall(MICROMAMBA_DIR)
    archive.unlink(missing_ok=True)
    if not target.exists():
        progress("Micromamba archive did not contain the expected executable.")
        return None
    target.chmod(target.stat().st_mode | 0o111)
    return target


def install_mfa(progress: Callable[[str], None] = print) -> Path | None:
    existing = find_mfa_executable()
    if existing:
        progress(f"MFA executable already available: {existing}")
        return Path(existing)

    micromamba = install_micromamba(progress)
    if not micromamba:
        return None

    progress(f"Installing Montreal Forced Aligner into {MFA_ENV_DIR}")
    command = [
        str(micromamba),
        "create",
        "-y",
        "-p",
        str(MFA_ENV_DIR),
        "-c",
        "conda-forge",
        "montreal-forced-aligner",
        "kalpy",
        "kaldi=*=cpu*",
    ]
    env = os.environ.copy()
    env["MAMBA_ROOT_PREFIX"] = str(MFA_TOOLS_DIR / "micromamba-root")
    if not _run(command, progress, env=env):
        return None
    installed = find_mfa_executable()
    if installed:
        progress(f"MFA ready: {installed}")
        return Path(installed)
    progress("MFA install completed, but the executable was not found.")
    return None


def download_default_mfa_models(progress: Callable[[str], None] = print) -> bool:
    mfa = find_mfa_executable()
    if not mfa:
        progress("Cannot download MFA models before MFA is installed.")
        return False

    MFA_ROOT_DIR.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["MFA_ROOT_DIR"] = str(MFA_ROOT_DIR)
    commands = [
        [mfa, "model", "download", "acoustic", DEFAULT_MFA_ACOUSTIC_MODEL],
        [mfa, "model", "download", "dictionary", DEFAULT_MFA_DICTIONARY_MODEL],
    ]
    ok = True
    for command in commands:
        progress("Running: " + subprocess.list2cmdline(command))
        if not _run(command, progress, env=env):
            ok = False
    return ok


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install/check local Montreal Forced Aligner presets.")
    parser.add_argument("--yes", action="store_true", help="Accepted for setup-script compatibility.")
    parser.add_argument("--check-only", action="store_true", help="Only inspect existing local MFA assets.")
    parser.add_argument("--strict", action="store_true", help="Return non-zero when MFA is not ready.")
    args = parser.parse_args(argv)

    status = mfa_status()
    if status.ready:
        print(f"MFA ready: {status.mfa_path}")
        print(f"MFA acoustic model: {status.acoustic_model_path}")
        print(f"MFA dictionary: {status.dictionary_path}")
        return 0

    if not args.check_only:
        install_mfa()
        download_default_mfa_models()
        status = mfa_status()
        if status.ready:
            print(f"MFA ready: {status.mfa_path}")
            print(f"MFA acoustic model: {status.acoustic_model_path}")
            print(f"MFA dictionary: {status.dictionary_path}")
            return 0

    print("MFA preset not fully available yet.")
    print("Install will try to place MFA in .tools/mfa/env using micromamba.")
    print("MFA models are stored with MFA_ROOT_DIR under .tools/mfa/root.")
    print("The app will continue with its local draft aligner until MFA is available.")
    return 1 if args.strict else 0


def _run(command: list[str], progress: Callable[[str], None], env: dict[str, str] | None = None) -> bool:
    completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env)
    for line in completed.stdout.splitlines():
        if line.strip():
            progress(line.rstrip())
    if completed.returncode != 0:
        progress(f"Command failed with exit code {completed.returncode}.")
        return False
    return True


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
