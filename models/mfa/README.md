# Local MFA Acoustic Models

Place Montreal Forced Aligner acoustic model files or folders here.

Examples of supported local preset shapes:

```text
models/mfa/english_mfa.zip
models/mfa/english_mfa/
```

QuickFixPhonemeAlignment also checks and/or creates:

```text
.tools/mfa/models/
.tools/mfa/root/
.tools/mfa/env/
```

Setup installs MFA into `.tools/mfa/env` using micromamba and asks MFA to save default models under `.tools/mfa/root` via `MFA_ROOT_DIR`.

Do not commit MFA model archives, extracted model folders, or local MFA environments. They are local dependencies and can be large.
