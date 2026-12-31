---
name: creator-video-qa
description: Validate a rendered or exported local video for creator delivery by checking format, resolution, FPS, duration, audio tracks, full decode, freeze/silence candidates and clean representative frames. Use for pre-upload QA or when a user asks if an export actually plays; not for generating or editing video.
license: MIT
metadata:
  version: "1.0.2"
---

# Creator Video QA

Inspect the actual exported file, not merely the intended render settings.

1. Locate the authorized local video and identify any requested format, dimensions, frame rate, duration, or audio expectation. Keep the source unchanged. Do not download media from external sites or upload frames without the user's authorization.
2. Run the bundled `scripts/video_qa.py` using Python 3 and FFmpeg/`ffprobe` on PATH. Give it a **new** output directory; it refuses to overwrite existing output. Example:

   ```bash
   python3 scripts/video_qa.py "final.mp4" --out "final-qa" --expect-width 1280 --expect-height 720 --expect-fps 24 --require-audio
   ```

   On Windows use `python` if `python3` is unavailable. Resolve the script path from this skill's folder. Omit expectations the user did not specify; add `--expect-duration SECONDS` when relevant. Check `--help` for configurable thresholds and sampling. Do not install tools or spend money without permission. If FFmpeg is absent, explain the missing dependency and report no decode pass.
3. Read `report.json`/`report.txt`. Exit 0 permits review, not an unconditional pass; exit 1 is a measured requirement mismatch or decode failure; exit 2 is an incomplete/invalid check. A metadata-only run explicitly skips decoding, scans and images. FPS metadata is not proof of constant frame timing.
4. Inspect actual decoded thumbnails and `contact-sheet.jpg` with an image viewer. These contain no baked timestamps; the JSON maps filenames to approximate seek times. Look for clipping, unreadable text, incorrect framing, abrupt/blank frames and visual consistency with the brief. Sparse samples cannot rule out transient faults.
5. Treat freeze and silence intervals as **review hints**, not mistakes. Intentional holds, still artwork, subtle motion, dramatic pauses, fades and quiet sound design may trigger them. Review the flagged times in a player and listen where available, noting what you could and could not verify. Never claim audible quality or lip-sync from the mere presence of an audio stream.

Summarize measured specs, actual decode result, important visual/audio observations, requirement mismatches, and remaining review. Label unreviewed parts honestly. Share the clean frame/sheet only if useful or requested; keep timestamps in accompanying text rather than drawn over the user's video. Do not modify, re-export, publish, or delete anything unless separately requested.
