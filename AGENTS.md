# QuickFixPhonemeAlignment Agent Guide

This folder is a standalone local-only QuickFix app for transcript-first word and phoneme alignment.

## Security Rules

- Do not upload user media, transcripts, lexicons, or alignment results.
- Do not send media or transcripts to remote APIs.
- Do not overwrite original files.
- Keep generated outputs inside `QuickFixPhonemeAlignment` next to each input audio file.
- Do not commit `.venv/`, `.tools/`, generated media, generated alignment outputs, logs, or caches.
- This app does not use Ollama.

## Run

### Windows

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\agent-bootstrap.ps1 -Yes
.\Run QuickFixPhonemeAlignment Windows.cmd
```

### Linux/macOS

```sh
chmod +x ./agent-bootstrap.sh "./Run QuickFixPhonemeAlignment Linux.sh" "./Run QuickFixPhonemeAlignment macOS.command"
./agent-bootstrap.sh --yes
./"Run QuickFixPhonemeAlignment Linux.sh"
```

On macOS, use the matching `.command` launcher.

## Development Notes

- GUI framework: PySide6.
- Main entry point: `main.py`.
- Import and safe output paths live in `ingest/file_utils.py`.
- Transcript parsing and token normalization live in `ingest/transcripts.py`.
- Default Whisper model setup lives in `transcribe/model_setup.py`.
- Local Whisper preset discovery lives in `transcribe/dependencies.py`.
- Pronunciation dictionary and G2P fallback logic live in `lexicon/pronunciation.py`.
- Alignment engines live in `align/`.
- MFA preset discovery lives in `align/mfa_dependencies.py`.
- Exporters live in `exporters/`.
- Review UI lives in `ui/alignment_window.py`, `ui/review_panel.py`, and `ui/waveform_widget.py`.

## Expected Behaviour

After bootstrap, the app launches with a drag-and-drop corpus GUI. Users can drop audio and transcript files or folders, see missing dependencies immediately, run local draft alignment, edit word/phone intervals in the review UI, and export TextGrid, JSON, RTF, and CSV files.

Alignment targeting options include specific-word alignment, phonemes in selected words or all words, sentence-initial/medial/final filters, and following-phoneme filters typed as IPA or keyboard letters.

Setup should check/download the preset local Whisper model into `models/ggml-base.bin`, install MFA locally under `.tools/mfa/env` with micromamba when needed, set MFA's root to `.tools/mfa/root`, and download the default `english_us_arpa` MFA acoustic model and dictionary for Full MFA mode.
