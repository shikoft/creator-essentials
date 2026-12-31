---
name: subtitle-timing-qa
description: Inspect local UTF-8 SRT subtitle files in a creator or accessibility workflow, check cue timing and reading-speed warnings in batch, and optionally shift all timestamps into a new file without overwriting originals. Use for SRT preflight, QA reports, and subtitle timing offsets, not audio transcription or alignment.
---
# Subtitle Timing QA
Use Python 3.8+ and `scripts/subtitle_qa.py` from this skill directory. No FFmpeg, pip packages, accounts or uploads.
- Inspect explicit local files: `python scripts/subtitle_qa.py "captions.srt" "captions-vi.srt" --json`.
- Adjust advisory thresholds: `python scripts/subtitle_qa.py "captions.srt" --cps 17 --gap-ms 3000`.
- When the user requests a uniform timing correction, inspect first, then write only a new explicit output path: `python scripts/subtitle_qa.py "captions.srt" --shift-ms -250 --output "captions-shifted.srt" --json`. Positive delays; negative advances. Never overwrite or truncate an original. Re-run inspect on the new file.
- Exit 0: no structural errors, warnings may remain. Exit 1: structural errors; no output on shift. Exit 2: invalid CLI usage, UTF-8 or filesystem error. Report per-file results and distinguish warnings from actual failures.
- Errors: malformed timestamp/index, nonpositive duration, invalid shifted range, missing text/separator. Warnings: duplicate/sequence/order, overlaps, interior gaps, approximate reading speed. Gaps and overlaps may be intentional; speed counts normalized Unicode codepoints, including spaces, ignoring common markup; thresholds are references, not accessibility certification. No audio alignment, spelling check, or translation. Do not fix warnings automatically.
- Keep subtitle text local. JSON lists paths, cue positions and warnings but not dialogue; share paths only when appropriate. Preserve text and order when shifting; normalize timestamp separators and line endings. Don't claim alignment to audio or full accessibility compliance.
