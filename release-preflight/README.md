# Release Preflight v1.0.3
Free, MIT-licensed offline repository hygiene scanner. Requires Python 3.9+ and Git. No downloads or project code execution.
```sh
python scripts/preflight.py --root "/absolute/path/to/repo"
python scripts/preflight.py --root "/absolute/path/to/repo" --require-index-match
python scripts/preflight.py --help
python -m unittest discover -s tests -v
```
Use `py -3` on Windows if needed. Copy this entire folder to `.claude/skills/release-preflight/` (Claude Code) or `.agents/skills/release-preflight/` (Google Antigravity); project-specific paths follow their official docs; not an observed installation test.
## Report
0 = no findings in scoped content; 1 = findings; 2 = incomplete/error. File ID and ordinal are based on raw tracked Git path bytes, never print credential values or raw file names. To find the file locally, inspect your repo's `git ls-files --stage -z` order or SHA256 of raw path (first 16 hex). Keep sensitive names on your machine. No financial or paid requirement.

The report now includes `index_byte_match`: the number of eligible regular files whose bounded raw working-tree bytes were compared to their stage-0 Git object IDs, mismatch count and redacted identifiers, plus the unverified eligible count. By default these are review warnings and the existing exit semantics remain unchanged. Use `--require-index-match` before publishing to return 2 (incomplete) if compared bytes differ or an eligible file could not be compared. Exact raw bytes are intentionally stricter than Git logical equality: CRLF conversion, Git attributes, clean/smudge filters and LFS may cause a mismatch in a clean checkout. No filter or staged blob is read; this does not scan staged content, history, symlinks, submodules or untracked files. Review divergences locally rather than interpreting a match as a complete security audit.
## Limits
Normal Git repository with local metadata (.git directory); rejects linked/separate worktrees, metadata symlinks and config includes; Git reads its local metadata, but scanner does not scan metadata content. Current working-tree regular tracked files, not staged Git blobs/history, ignored/untracked files, submodules, binary or unsupported text encodings. Skipped bytes and counts explicitly reported; per-file or total budget truncation and path replacements => incomplete. Heuristic secret pattern misses are possible (encoded/split/new formats); LFS pointer flagged for manual review, actual LFS object and archive content not inspected. README/license presence/nonblank does not verify actual licensing; test presence doesn't mean tests pass. Standalone scanner invokes only Git rev-parse/ls-files (no hooks/filters by design, no network or project code). Use stationary checkout. Do not treat a clean report as a security guarantee.
Defaults 10 MiB large file, 1 MiB per-file content, 64 MiB total content.
References: https://agentskills.io/specification ; https://code.claude.com/docs/en/skills ; https://antigravity.google/docs/skills/

## Installed version

Run `python scripts/preflight.py --version` from this skill folder.

## Patch release changes

Correct redacted credential line numbers, reject cyclic root symlinks with structured errors, detect ordinary file replacement/change while reading, and bound credential-shape scanning on long whitespace near misses.

Current verification: [TEST-RESULTS.md](TEST-RESULTS.md).
