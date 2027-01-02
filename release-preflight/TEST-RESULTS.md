# Current verification — Release Preflight v1.0.3

Linux x86-64; Python 3.12.16, FFmpeg 7.1.6 and Node 24.24.0 / Chromium as required by the tool. Synthetic offline fixtures.

- 22 CLI test methods.
- Secret line 2 correctly reported; cyclic root rejected without traceback; 100,000-space credential near miss bounded; true quoted synthetic credential still detected and redacted. No staged blob or private history scan.
- Windows/macOS and agent-runtime installation are not yet verified. No public deployment or test of production customer data is claimed.
