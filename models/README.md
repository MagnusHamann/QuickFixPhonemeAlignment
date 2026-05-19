# Local Models

QuickFixPhonemeAlignment looks here for local model files.

## Whisper

The setup helper downloads the same preset local Whisper model style used by QuickFixTranscription:

```text
models/ggml-base.bin
```

You can also place other local Whisper `.bin` or `.gguf` files here. Do not commit model binaries; they are large local dependencies.

## MFA

Place Montreal Forced Aligner acoustic models in:

```text
models/mfa/
```

See [mfa/README.md](mfa/README.md).

