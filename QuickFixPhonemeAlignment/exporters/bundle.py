"""Write selected alignment export formats."""

from __future__ import annotations

from pathlib import Path

from alignment.models import AlignmentOptions, AlignmentResult
from exporters.csv_exporter import write_csv
from exporters.json_exporter import write_json
from exporters.rtf_exporter import write_rtf
from exporters.textgrid import write_textgrid
from ingest.file_utils import unique_output_path


def write_alignment_bundle(result: AlignmentResult, options: AlignmentOptions) -> list[Path]:
    created: list[Path] = []
    audio = result.audio_path
    if options.export_textgrid:
        path = unique_output_path(audio, "alignment", ".TextGrid")
        write_textgrid(path, result)
        created.append(path)
    if options.export_json:
        path = unique_output_path(audio, "alignment", ".json")
        write_json(path, result)
        created.append(path)
    if options.export_rtf:
        path = unique_output_path(audio, "alignment", ".rtf")
        write_rtf(path, result)
        created.append(path)
    if options.export_csv:
        path = unique_output_path(audio, "alignment_summary", ".csv")
        write_csv(path, result)
        created.append(path)
    return created

