"""JSON export helpers."""

from __future__ import annotations

import json
from pathlib import Path

from alignment.models import AlignmentResult


def write_json(path: Path, result: AlignmentResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")

