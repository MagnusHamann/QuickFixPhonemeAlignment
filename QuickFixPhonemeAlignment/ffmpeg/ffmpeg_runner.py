"""FFmpeg discovery and probing."""

from __future__ import annotations

import json
import platform
import shutil
import subprocess
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def find_local_windows_tool(name: str) -> str | None:
    if platform.system() != "Windows":
        return None
    candidate = PROJECT_ROOT / ".tools" / "ffmpeg" / "bin" / f"{name}.exe"
    return str(candidate) if candidate.exists() else None


def find_ffmpeg_tools() -> tuple[str | None, str | None]:
    ffmpeg = find_local_windows_tool("ffmpeg") or shutil.which("ffmpeg")
    ffprobe = find_local_windows_tool("ffprobe") or shutil.which("ffprobe")
    return ffmpeg, ffprobe


class FFmpegRunner:
    """Small wrapper around FFprobe subprocess calls."""

    def __init__(self) -> None:
        self.ffmpeg_path, self.ffprobe_path = find_ffmpeg_tools()

    @property
    def ready(self) -> bool:
        return bool(self.ffmpeg_path and self.ffprobe_path)

    def probe(self, path: Path) -> dict:
        if not self.ffprobe_path:
            raise RuntimeError("FFprobe was not found.")
        command = [
            self.ffprobe_path,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ]
        completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip() or "FFprobe failed.")
        parsed = json.loads(completed.stdout)
        audio_stream = next((stream for stream in parsed.get("streams", []) if stream.get("codec_type") == "audio"), {})
        duration = parsed.get("format", {}).get("duration") or audio_stream.get("duration")
        return {"duration": float(duration) if duration else None}

