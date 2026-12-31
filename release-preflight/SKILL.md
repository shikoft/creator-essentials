---
name: release-preflight
description: Check an explicitly selected Git repository before a source release for potentially sensitive tracked filenames, credential-shaped text, oversized files, and missing basic README, license or test-file evidence. Use for release hygiene, not a comprehensive security audit or deployment.
license: MIT
metadata:
  version: "1.0.2"
---

# Release preflight

Requires Git and Python 3.9 or later. Offline; no third-party dependencies. Accepts a normal repository with local .git metadata only; linked/separate worktrees or config includes are rejected.

1. Confirm the exact authorized Git working-tree root; do not search adjacent projects, account data, ignored or untracked files, Git history or staged blobs. Use a stationary checkout (do not race file modifications).
2. Run `python scripts/preflight.py --root "/absolute/repo"` from this skill. Inspect JSON and exit code: 0 no findings in scoped content; 1 findings; 2 incomplete/error. Read [README.md](README.md) for limits and local file identifiers. Inspect the redacted index_byte_match warning; for a prepublish gate use --require-index-match to treat raw-byte mismatches and unverified eligible files as incomplete (2). Git line-ending conversion and filters may cause legitimate mismatches; do not stage files merely to silence the warning.
3. Review suspected locations locally; do not print or transmit credential values, including values embedded in filenames, error text or matching lines. The tool deliberately uses redacted identifiers. Filename evidence is not proof of valid secrets, licenses, or tests.
4. Review actual version/release target separately: staged blobs, Git history, ignored/untracked files, binary/LFS/archive contents and secret rotation require appropriate tools and permission. No dependency or vulnerability audit; do not claim a secure release based on a clean scan.
5. Share only the finding kinds/counts and coverage. Explain specific fixes; do not delete, commit, push, modify security settings, rotate credentials, or publish merely because findings exist. Run project tests only when authorized with known safe test commands; this scanner does not execute them.

If report is incomplete, address coverage or scope a bounded follow-up rather than declaring pass.
