---
name: chaptercraft
description: Validate editor chapter markers and convert a UTF-8 start,title CSV to YouTube-style chapter text with an explicit end-duration check. Use for video descriptions or marker handoffs, not subtitle timing, transcript generation, or automatic video editing.
license: MIT
metadata:
  version: "1.0.1"
---

# Chaptercraft

Convert chosen editorial markers to a publish-ready timestamp list without inventing timestamps or titles.

1. Establish the actual final video duration from the user's provided duration or a local media probe. Do not guess or use a draft cut's duration.
2. Use the editor's approved markers or transcribe known markers into a UTF-8 CSV with exactly `start,title` columns. Starts accept seconds, M:SS or H:MM:SS, optional milliseconds; quoted titles can contain commas.
3. Run `python <skill-dir>/scripts/chaptercraft.py markers.csv --duration 3:25 --format json` with actual paths and duration. The report checks first marker zero, three or more chapters, strict order, each formatted segment at least ten seconds including the last one. Fractional markers are rejected unless rounding down was intentionally requested using `--fractional floor`. Do not silently sort, merge, or retime the user's markers.
4. Resolve errors and inspect warnings; review marker-to-content accuracy against the final cut when available. A passing structural check does not prove chapter labels match the video.
5. Return only the valid `chapters_text` for placement in the description, plus important limitations. Do not post or change the video's description without specific authorization.

For direct command-line use and worked examples see [README](README.md). Official YouTube chapter guidance: https://support.google.com/youtube/answer/9884579 (rules checked 2026-12-31; eligibility and server-side behavior are separate).
