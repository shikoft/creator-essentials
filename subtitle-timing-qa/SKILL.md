---
name: subtitle-timing-qa
description: Inspect explicit local UTF-8 SubRip (SRT) files for structural timing errors, overlapping cues, unusually long gaps and reading-speed warnings; optionally shift all timestamps into a new SRT without overwriting originals. Use for subtitle preflight and uniform timing offsets, not transcription, translation, or audio synchronization.
license: MIT
metadata:
  version: "1.0.2"
---

# Subtitle Timing QA

## Choose the operation
- **Audit:** inspect selected SRT files and report structural errors separately from review warnings. This is the default. Do not modify the input.
- **Uniform offset:** only when requested, apply the same integer millisecond offset to each start and end time in one selected SRT. Audit the original first, and write a different, previously nonexistent output path. Re-audit the output and compare cue count, ordering, text and requested offset. Do not silently repair or renumber malformed cues.

## Run the deterministic tool
Requires Python 3.8 or newer. The included script has no third-party dependencies, FFmpeg, network calls or service keys. Run the included `scripts/subtitle_qa.py` from the intact skill folder using explicit paths belonging to the authorized task. Its stdout/stderr are UTF-8, including under redirected legacy Windows encoding.

```bash
python scripts/subtitle_qa.py "captions.srt" "captions-vi.srt" --json
python scripts/subtitle_qa.py "captions.srt" --cps 17 --gap-ms 3000 --json
python scripts/subtitle_qa.py "captions.srt" --shift-ms -250 --output "captions-shifted.srt" --json
```

The script accepts UTF-8, including a BOM, with common CRLF/LF line endings; input size is limited to 10 MB per file. Positive shifts delay cues; negative shifts advance them. The output is always a new SRT, normalized to comma millisecond separators and LF line endings. A shift outside the allowed timestamp range is refused rather than clipped.

## Interpret the results
- Exit 0: no structural errors, although review warnings may remain.
- Exit 1: structural or shifted-range errors; no output is generated on a rejected shift.
- Exit 2: invalid arguments, bad encoding, unavailable file, existing output path, or other I/O failure. Check the reported error instead of claiming a completed audit.
- Structural errors include malformed timestamps/indexes, nonpositive duration, invalid shifted range, empty text or missing separators.
- Review warnings include duplicate or out-of-sequence indexes, out-of-order starts, timing overlaps, long interior gaps and high approximate characters per second. These warnings are not necessarily defects: intentional simultaneous dialogue, long pauses and language-specific reading behavior require human judgment.
- The CPS estimate counts normalized Unicode code points, including spaces, after removing common markup. It is not an accessibility certification or a proof of correct translation or speech synchronization.

## Deliver a useful audit
Identify which files were checked, cue counts, errors and warnings by type, and relevant cue positions. If an audit finds structural errors, explain the first actionable issue and request the relevant correction before performing a shift. If all requested checks pass, say exactly what was checked and what remains unverified. For a shift, confirm that the original is unchanged, the new file exists, the cue order/content and durations are preserved, and report the actual applied offset. Never imply subtitle-to-audio timing was verified without listening or comparing against the audio.

Use only authorized local subtitle files. Keep dialogue content private; JSON includes file paths, counts, cue positions and diagnostic messages, not the subtitle dialogue. Do not send the source subtitles elsewhere or overwrite an original.
