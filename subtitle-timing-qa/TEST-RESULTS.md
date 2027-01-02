# Current verification — Subtitle Timing QA v1.1.1

Linux x86-64; Python 3.12.16, FFmpeg 7.1.6 and Node 24.24.0 / Chromium as required by the tool. Synthetic offline fixtures.

- 30 ASS + 14 independent CLI methods; 15 SRT groups and adversarial/linear-markup regressions.
- 100 randomized blank separator/shift pairs, 2 NUL cases, 100,000/100,001 cue boundary, issue count retention, invalid UTF-8, 1,000,000 whitespace and repeated malformed markup regressions; actual CLI, not an audio sync test.
- Windows/macOS and agent-runtime installation are not yet verified. No public deployment or test of production customer data is claimed.
