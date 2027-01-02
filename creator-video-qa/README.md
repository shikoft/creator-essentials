# Creator Video QA v1.0.3

Free, offline export checks for Codex, other coding agents, and creators. A single Python helper combines FFmpeg measurements, full decoding, freeze/silence review hints and unlabeled representative images. It never modifies or uploads the input video.

## Why?

A render marked “complete” can still have the wrong dimensions or FPS, missing audio, decoding errors, accidentally frozen moments or long quiet gaps. Checking the **actual file** before publishing helps catch these problems. This tool gives you evidence to inspect, rather than a fabricated quality score.

## Requirements

- Python 3.9 or later (standard library only; no pip packages).
- FFmpeg and ffprobe in your PATH, with the standard `freezedetect`, `silencedetect`, `scale`, `tile` filters and a JPEG encoder. Most regular FFmpeg builds include them. Use the official [FFmpeg download page](https://ffmpeg.org/download.html) for installation options for your OS.
- A self-contained local video you have permission to inspect. No online URLs or playlists. Detected container must be MOV/MP4, Matroska/WebM, AVI, MPEG-TS/PS, FLV, ASF, or Ogg. This allowlist limits demuxers; it is not a security sandbox for hostile media. Other containers should be converted using trusted software first. No API key, account, Internet access, or subscription required.

Check your setup in a terminal:

```bash
python --version
ffmpeg -version
ffprobe -version
```

If your OS uses `python3`, use that command instead. On Windows add the directory containing `ffmpeg.exe` and `ffprobe.exe` to PATH, then reopen your terminal.

## Use it without an agent

Keep the folder structure, open a terminal in `creator-video-qa`, and run:

```bash
python scripts/video_qa.py "my-video.mp4" --out "my-video-qa"
```

Use a **new** output directory each time. If omitted, it defaults to a new folder named `my-video.qa` next to the video. File names with spaces work when quoted.

Example: verify a 720p landscape video exported at 24 FPS with an audio track:

```bash
python scripts/video_qa.py "my-video.mp4" --out "qa-01" --expect-width 1280 --expect-height 720 --expect-fps 24 --require-audio
```

Example: 720×1280 vertical short, 23 seconds, with six clean samples:

```bash
python scripts/video_qa.py "short.mp4" --out "qa-short" --expect-width 720 --expect-height 1280 --expect-fps 24 --expect-duration 23 --require-audio --samples 6
```

`--help` shows options. For a quick metadata-only check use `--metadata-only`. It intentionally does **not** claim a full decode. Change `--freeze-seconds`, `--silence-seconds`, `--freeze-db`, and `--silence-db` to fit your content. Default intervals are 2 s near-static at -50 dB and 1.2 s quiet at -45 dB. `--timeout` is per subprocess. Long videos take time to scan.

## Add it as a Codex skill

Copy the entire `creator-video-qa` folder, including scripts, into the current Codex skill directory: `$HOME/.agents/skills/creator-video-qa` for personal use or `.agents/skills/creator-video-qa` in your project. On Windows, use `%USERPROFILE%\.agents\skills\creator-video-qa` for user scope. Check the [current official skill guide](https://learn.chatgpt.com/docs/build-skills) for your version; do not overwrite an existing skill. Start a new Codex session if it does not appear; invoke `$creator-video-qa`.

Restart/reload skill discovery if necessary. Ask your agent:

> Use creator-video-qa to check my local final.mp4. Expected 720p landscape, 24 FPS, and audio. Inspect the exported frames and tell me what actually passed.

For other agents, ask them to read `SKILL.md` in this folder and run the helper. Direct CLI usage needs no Codex.

## Output

```
my-video-qa/
  report.json          structured measurements, statuses and seek mapping
  report.txt           human-readable report
  contact-sheet.jpg    unlabeled sample grid
  samples/
    frame-01.jpg
    frame-02.jpg
    ...
```

Generated reports include the input file's basename and selected media metrics. They do not copy full media metadata tags into the report. FFmpeg diagnostics may still contain local names or error details; review reports before sharing them.

### Exit status and interpretation

| Exit | Meaning |
|---|---|
| 0 | Checks ran with no measured explicit requirement mismatch. Freeze/silence hints can still exist. A metadata-only report remains incomplete. |
| 1 | A requested requirement was measured as incorrect, or actual decoding failed. |
| 2 | Input/dependency/probe error, timeout, unknown required metadata, or incomplete scan/sample output. |

The report uses `review_hints`, `checked`, `metadata_only` and failure/incomplete statuses rather than declaring artistic quality “PASS”.

## Important limits

- Selects the default (or first real) video stream and decodes it plus all audio streams. Silence detection uses the default (or first) audio stream only. Cover art is not treated as video.
- Dimensions account for common quarter-turn rotation metadata. Arbitrary rotation and non-square pixel aspect ratios require a player check; display dimensions are raster dimensions, not necessarily physical display size.
- Average/nominal FPS metadata is not proof of CFR, frame-level cadence, or zero dropped frames. Container frame count is metadata when available; decode additionally requires nonzero FFmpeg output-frame progress (not a frame-accurate VFR count).
- Freeze detection uses an image-difference threshold. Intentional still titles, static slides, dark shots and subtle animation can be flagged. A final segment with no emitted end is marked as an estimate when video stream duration is known, otherwise open-ended.
- Silence is a signal-level threshold, not a loudness, clipping, dialogue quality, beat-sync or lip-sync test. Intended pauses and dynamic sound design can be flagged. Encoded audio padding may extend a measured endpoint slightly.
- Filter times are relative to each selected stream's first decoded timestamp. Frame sampling is based on approximate seek locations, can miss brief glitches and deliberately omits timestamp overlays. If duration metadata is missing, a first-frame fallback is marked partial (exit 2) when more than one sample was requested.
- Actual playback/listening and visual review remain essential. The tool cannot validate content rights, correctness of narration, platform approval, or audience performance.
- Tested with Python 3.12 and FFmpeg 7.1 on Linux. Code uses standard-library paths and subprocess arguments designed for Windows/macOS/Linux; physical Windows and macOS runs have not yet been verified.

## Test the helper

Run `python tests/smoke.py` to generate temporary synthetic test videos and exercise format checks, the decode/scan pipeline, samples, missing/corrupt inputs, expected-FPS mismatch, missing audio, metadata-only mode, and refusal to overwrite output. No sample media is bundled. The test media uses generated colors and a basic test tone, not music.

## License and support

MIT license. Free for personal and commercial use, modification, and distribution while retaining the license notice. No watermark or paid dependencies. Useful feedback and voluntary support are welcome, but never required to use the free version. No donation or account is required.

## Patch release changes

Mark incomplete sampling honestly when duration metadata is missing, escape literal percent in output folders, and keep legacy-codepage output safe with Unicode paths.

Current verification: [TEST-RESULTS.md](TEST-RESULTS.md).
