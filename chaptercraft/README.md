# Chaptercraft 1.0.1

**An offline preflight for video chapters.** Take your marker notes out of a spreadsheet and turn them into chapter text. Catch wrong order, duplicate/short gaps, a missing start at zero, and the often-forgotten final chapter that runs into the end of the export. No account, network, dependencies, or paid service.

## Quick start

Requires Python 3.10 or newer. From this folder:

```shell
python scripts/chaptercraft.py examples/markers.csv --duration 3:25
```

Expected output:

```text
00:00 The problem
00:24 Why the timeline drifts
01:10 Before and after, side by side
02:20 Troubleshooting
03:00 Next steps
```

Use the final export duration, not the duration of an earlier edit. To see exact calculated start times, segment lengths, source CSV line numbers, errors and warnings:

```shell
python scripts/chaptercraft.py examples/markers.csv --duration 205 --format json
```

The text output goes to standard output (UTF-8); error and warning details go to standard error. To save a file, redirect only to a new filename: `... > chapters.txt`. On Windows PowerShell 5.1, use `--format json` or command prompt redirected output for predictable UTF-8 behavior; PowerShell's own redirection may re-encode native command output.

Exit 0 = valid structural checks; exit 1 = invalid or unreadable input. Invalid arguments are rejected by argparse with exit 2. No partial chapter text is emitted on failure; JSON mode returns errors and null chapters_text. It never edits your CSV or media.

## Input and edge cases

CSV must have exactly `start,title` (or reversed order), UTF-8 optionally with BOM. Quote commas and literal quotes (double each interior quote inside a quoted field); stray quotes in unquoted fields are invalid. Blank, formatting-only/zero-width, malformed and multiline titles fail. Joiners and variation selectors in otherwise visible titles are preserved. Supported timestamps are decimal seconds, M:SS, H:MM:SS and optional 1–3 decimal digits. No SMPTE frame codes/drop-frame conversion, and no reconciling multiple video timelines. Leading/trailing title whitespace is removed; titles otherwise remain intact. Input limited to 8 MiB and 10,000 rows.

YouTube-style timestamps are whole seconds. Default: reject fractional chapter starts. If you have edit markers such as 30.125 seconds and explicitly prefer the preceding second, add `--fractional floor`. It reports each discarded millisecond and validates the resulting gaps. The first source marker must be exactly zero even when flooring. Fractional durations are supported.

The minimum 10-second chapter check includes end-of-video, not just gaps between markers. Repeated titles warn, but are not a YouTube structural error in this tool. Titles and count have local implementation limits which are not claims about YouTube limits. The review JSON is not a media analysis.

[Official YouTube Help](https://support.google.com/youtube/answer/9884579) requires first timestamp at 00:00, at least 3 ordered timestamps, and 10-second minimum chapter length (checked Dec 31, 2026). The platform may still withhold chapters for eligibility/account/content reasons, so this does not guarantee activation. It never logs in or posts. It does not verify chapter content against the video, automatically split footage or validate subtitles.

## Tests

```shell
python -m unittest discover -s tests -v
```

All tests invoke the real CLI on synthetic fixtures. No downloads or client files.

## Installed version

Run `python scripts/chaptercraft.py --version` from this skill folder.

## Patch release changes

Reject formatting-only and zero-width-only chapter titles without altering joined emoji or Vietnamese text.

Current verification: [TEST-RESULTS.txt](TEST-RESULTS.txt).
