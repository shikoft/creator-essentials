---
name: api-snapshot-diff
description: Compare two local JSON API response snapshots for shape or scalar-value regression using redacted deterministic reports and explicit ignore pointers. Use for captured fixture drift and regression gates, not for live API testing.
license: MIT
metadata:
  version: "1.0.1"
---

# API Snapshot Diff

Use the bundled script `scripts/api_snapshot_diff.py`; resolve its absolute path from this installed skill directory if the working directory is elsewhere. Refer to the README for modes, compatibility semantics, JSON Pointer syntax and exit codes.

1. Identify the baseline (expected response) and candidate (new response). Use only authorized local snapshots. Do not fetch a live endpoint or copy credentials to logs.
2. Run shape mode for a structural contract or values mode when scalar equality matters. Treat arrays as positional. Add `--allow-added-fields` only if the contract explicitly permits additions. Ignore only known dynamic fields using exact JSON Pointers; do not blanket-ignore failures.
3. Inspect exit code and report: zero passes the chosen snapshot policy, one indicates breaking changes, two means invalid input or invalid command. If result output is truncated, use the full counts and rerun with an appropriate result limit if necessary.
4. Report the path and change kind. Do not expose raw response values unless explicitly authorized; paths may themselves contain sensitive data. A successful fixture diff does not prove a running API or full business compatibility.

Run `python -m unittest discover -s tests -v` when validating tool changes.
