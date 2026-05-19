# Publishing QuickFixPhonemeAlignment To GitHub

GitHub browser uploads are limited to small individual files, and this app intentionally creates local dependencies that are too large for normal source upload:

- `.venv/`
- `.tools/`
- downloaded Whisper models such as `models/ggml-base.bin`
- MFA environments and acoustic models
- generated output folders named `QuickFixPhonemeAlignment`

Do not upload those files to the repository. They are recreated by setup scripts.

## Recommended Upload

Create a clean source copy:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\prepare-github-source.ps1
```

Upload the generated `QuickFixPhonemeAlignment-GitHubSource-...` folder to GitHub, or initialize Git from inside that generated folder.

## Why Not Git LFS?

Git LFS is useful for project-owned large assets, but this app's large files are install-time dependencies. Keeping them out of GitHub makes the repository smaller and easier to clone.

Use GitHub Releases or a separate installer only if you want to distribute a prebuilt bundle with FFmpeg, Whisper models, MFA, and Python dependencies already included.

