# QuickFixPhonemeAlignment

QuickFixPhonemeAlignment is a local desktop app for transcript-first corpus alignment. It groups audio with matching transcripts, resolves pronunciations, creates reviewable word and phoneme intervals, and exports the reviewed result for downstream tools.

The first version includes a built-in local draft aligner so a user can immediately drop in audio and text and receive editable word and phoneme timings. Draft timings are flagged for review. The alignment engine is isolated in `align/` so a stricter forced aligner can be added later without changing the import, review, or export workflow.

## Features

- Drag-and-drop files or folders.
- Classifies audio, transcripts, transcript-only records, and lexicon assets.
- Groups audio with same-stem transcripts.
- Preset local Whisper model setup matching the QuickFixTranscription default model workflow.
- Full MFA mode with local micromamba-based install into `.tools/mfa`, plus default MFA acoustic/dictionary model setup.
- Reads `.txt`, `.lab`, simple JSON transcript files, and TextGrid text labels.
- Normalizes transcript text into alignment-ready tokens.
- Resolves pronunciations from a local dictionary and optional local G2P fallback.
- Produces nested word and phoneme intervals.
- Targeting options for a specific word, phonemes in selected words or all words, sentence-initial/medial/final contexts, and following-phoneme contexts typed as IPA or keyboard letters.
- Flags missing transcripts, missing pronunciations, estimated duration, and draft timing.
- Editable QuickFix review UI with waveform/ruler, word tier, phone tier, split/merge controls, and save/export.
- Exports Praat TextGrid, JSON, RTF, and CSV summary files.

## Processing Privacy Rule

QuickFixPhonemeAlignment may use network access during explicit setup/update to install general dependencies, but corpus processing itself must remain local.

The app must not upload or transmit:

- media files
- transcript text
- pronunciation dictionaries
- filenames
- alignment results
- review corrections

No cloud transcription, hosted forced alignment, OpenAI API, or remote G2P fallback is allowed.

## Install And Run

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

On macOS, after `chmod +x`, you can also double-click:

```text
Run QuickFixPhonemeAlignment macOS.command
```

## Manual Python Run

```sh
python3 -m venv .venv
. ./.venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

On Windows:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\main.py
```

## Local Presets

Setup checks/downloads the default local Whisper model into:

```text
models/ggml-base.bin
```

The app also auto-detects local Whisper assets from:

```text
.tools/whisper/
.tools/whisper/Release/
.tools/whisper/bin/
.tools/whisper/build/bin/
.tools/whisper/build/bin/Release/
models/
.tools/models/
.tools/whisper/models/
```

For MFA, the app checks:

```text
.tools/mfa/
.tools/mfa/bin/
.tools/mfa/Scripts/
.tools/mfa/env/
.tools/mfa/models/
.tools/mfa/root/
models/mfa/
```

During setup, the app attempts to install Montreal Forced Aligner into `.tools/mfa/env` using a local micromamba binary, then downloads the default `english_us_arpa` acoustic model and dictionary with MFA's own model manager. It sets `MFA_ROOT_DIR` to `.tools/mfa/root`, so saved MFA models stay inside the app folder. The app can also use manually selected paths in the Local presets panel.

## Input Matching

The app matches audio and transcript files by filename stem:

```text
sample_001.wav
sample_001.txt
```

Supported audio/video extensions:

```text
.wav .mp3 .m4a .mp4 .webm
```

Supported transcript extensions:

```text
.txt .lab .json .textgrid
```

Supported lexicon extensions:

```text
.dict .dic .lex .lexicon .tsv .csv
```

## Output Rules

The app never overwrites original files.

All outputs are saved into a subfolder inside the input audio file's parent folder:

```text
QuickFixPhonemeAlignment
```

If a filename already exists, the app adds a number instead of overwriting it.

## Current Alignment Engine

This first shareable build uses a local draft alignment engine:

1. Probe the audio duration locally with FFprobe, or WAV metadata if FFprobe is unavailable.
2. Normalize and tokenize the transcript.
3. Resolve pronunciations from a local lexicon or local G2P fallback.
4. Allocate word and phone intervals across the recording.
5. Apply any word, sentence-position, or following-phoneme targeting filters.
6. Mark draft timings and generated pronunciations for manual review.

For stricter alignment, choose **Full MFA forced alignment** in the Local presets panel. Draft mode remains available when MFA has not been installed yet.
