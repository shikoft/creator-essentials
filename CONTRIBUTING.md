# Contributing

Thank you for trying Creator Essentials. Bug reports with minimal synthetic inputs and reproducible commands are especially useful.

## Development checks

Run from the repository root with Python 3.9+; Creator Video QA also needs FFmpeg and ffprobe, Release Preflight requires Git.

```sh
python frontend-form-qa/tests/smoke.py
python -m unittest discover -s release-preflight/tests -v
python creator-video-qa/tests/smoke.py
python subtitle-timing-qa/tests/smoke.py
```

Check each tool's README for supported inputs and limitations. Do not substitute a test count for evidence of application security or success. Never commit private media, credentials, real personal records, or generated test artifacts from another user's project.

For a bug, describe the expected behavior, actual behavior, tool version, operating system, Python version, and a synthetic minimal input. For a feature, explain the problem first.

All current skills are MIT-licensed. Contributions should be compatible with that license. No payment or donation is required to open an issue or use the code.
