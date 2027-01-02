# Current verification — Frontend Form QA v1.0.4

Linux x86-64; Python 3.12.16, FFmpeg 7.1.6 and Node 24.24.0 / Chromium as required by the tool. Synthetic offline fixtures.

- 57 sample cases; 2 real CLI suites (precision / Unicode / bounds).
- Synthetic 57-case profile (18 valid / 39 invalid), deterministic bytes, malformed contracts, 50 independent decimal contracts, Unicode surrogate handling, input bounds and exclusive write. These generated fixtures do not exercise a customer form or API.
- Windows/macOS and agent-runtime installation are not yet verified. No public deployment or test of production customer data is claimed.
