---
name: subtitle-timing-qa
description: Inspect explicit local UTF-8 SRT and ASS subtitle files for timing errors, overlaps and unusual gaps before muxing; estimate SRT reading speed and optionally shift SRT timestamps into a new file. Use for subtitle timing preflight, not rendered layout, transcription, translation, or audio synchronization.
license: MIT
metadata:
  version: "1.1.1"
---

# Subtitle Timing QA

## Choose the operation
- **Audit:** inspect selected SRT or ASS files and report structural errors separately from review warnings. This is the default. Do not modify the input.
- **Uniform offset:** only when requested, apply the same integer millisecond offset to each start and end time in one selected SRT. Audit the original first, and write a different, previously nonexistent output path. Re-audit the output and compare cue count, ordering, text and requested offset. Do not silently repair or renumber malformed cues.

## Run the deterministic tool
Requires Python 3.8 or newer. The included script has no third-party dependencies, FFmpeg, network calls or service keys. Run the included `scripts/subtitle_qa.py` from the intact skill folder using explicit paths belonging to the authorized task. Its stdout/stderr are UTF-8, including under redirected legacy Windows encoding.

```bash
python scripts/subtitle_qa.py "captions.srt" "captions-vi.ass" --json
python scripts/subtitle_qa.py "events.txt" --format ass --json
python scripts/subtitle_qa.py "captions.srt" --cps 17 --gap-ms 3000 --json
python scripts/subtitle_qa.py "captions.srt" --shift-ms -250 --output "captions-shifted.srt" --json
```

The script accepts UTF-8, including a BOM, with common CRLF/LF line endings; input size is limited to 10 MB per file. The default selects ASS for a case-insensitive .ass extension and SRT otherwise; use `--format ass` or `--format srt` to override. ASS audits are read-only; `--shift-ms` and `--output` are SRT-only and are rejected for ASS. Positive SRT shifts delay cues; negative shifts advance them. The output is always a new SRT, normalized to comma millisecond separators and LF line endings. A shift outside the allowed timestamp range is refused rather than clipped. SRT leading/trailing blank physical lines are trimmed in linear time; interior blank separators remain intact for parsing.

## Interpret the results
- Exit 0: no structural errors, although review warnings may remain.
- Exit 1: structural or shifted-range errors; no output is generated on a rejected shift.
- Exit 2: invalid arguments, bad encoding, unavailable file, existing output path, or other I/O failure. Check the reported error instead of claiming a completed audit.
- Structural errors include malformed timestamps/indexes, nonpositive duration, invalid shifted range, empty text or missing separators.
- SRT review warnings include duplicate or out-of-sequence indexes, out-of-order starts, timing overlaps, long interior gaps and high approximate characters per second. These warnings are not necessarily defects: intentional simultaneous dialogue, long pauses and language-specific reading behavior require human judgment.
- The CPS estimate counts normalized Unicode code points, including spaces, after removing common markup. It is not an accessibility certification or a proof of correct translation or speech synchronization.

## ASS pre-mux timing mode
- Parse the current `[Events]` `Format:` for each `Dialogue:` record; required fields are Layer, Start, End, Style and final Text. Text may contain commas and ASS override tags. Unsupported field layouts (including Text not last and SSA Marked instead of Layer) are reported as structural errors, not guessed. Comment records are ignored; other unsupported event records are counted, not validated.
- Start/end use H:MM:SS.cc (centiseconds); hours 0–999, minutes and seconds 00–59, exactly two centiseconds. Invalid/missing fields or nonpositive duration are errors. Empty dialogue text and same-lane out-of-order starts are review warnings. Invalid format definitions have physical line numbers. The ASS Dialogue limit is 100,000 in addition to the 10 MB byte limit; a partial report has exit 1.
- An audit lane is a pair of Layer and Style identifiers, not a visual position. JSON includes lane counts and `overlap_summary`. Each later-starting valid cue is counted once per applicable category: same lane, another style on the same layer, another layer. Equal starts are ordered by end then cue position; intervals that only touch do not overlap. Nested overlaps are detected. Only same-lane concurrency produces an overlap **review warning**, never a structural error; cross-lane concurrency appears as informational counts and may be intentional. No lane classification proves a collision or the absence of one.
- Gaps measure uncovered time in the union of valid Dialogue intervals across all lanes; drawings/hidden text may count as active time. ASS has no CPS estimation, width/wrap, font, safe-zone, karaoke, animation, style validity, positioning or renderer verification. `--cps` applies to SRT only. Inspect actual rendered frames with the intended subtitle renderer, video dimensions, fonts and scaling before asserting layout or readability. Do not auto-edit ASS or claim an ASS timing audit verifies muxing, audio synchronization or final export.

## Deliver a useful audit
Identify which files were checked, cue counts, errors and warnings by type, and relevant cue positions. If an audit finds structural errors, explain the first actionable issue and request the relevant correction before performing a shift. If all requested checks pass, say exactly what was checked and what remains unverified. For a shift, confirm that the original is unchanged, the new file exists, the cue order/content and durations are preserved, and report the actual applied offset. Never imply subtitle-to-audio timing was verified without listening or comparing against the audio.

Use only authorized local subtitle files. Keep dialogue content private; JSON includes file paths, counts, cue positions and diagnostic messages; ASS additionally includes line numbers and Layer/Style identifiers. It does not include the subtitle dialogue. Treat identifiers as private metadata. Do not send the source subtitles elsewhere or overwrite an original.

SRT v1.1.1: maximum 100,000 cues; beyond the limit a partial report is not a pass. Issue counts include all inspected cues, but up to 10,000 individual details are retained (prioritizing structural errors); report issues_omitted rather than claiming a full issue listing. Split extremely long sources only into separate authorized test copies; never overwrite originals.
