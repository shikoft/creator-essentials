# Current verification — Import Gate v1.0.1

Linux x86-64; Python 3.12.16, FFmpeg 7.1.6 and Node 24.24.0 / Chromium as required by the tool. Synthetic offline fixtures.

- 23 CLI test methods.
- Synthetic incoming/existing schemas and exact quarantine record counts, bounded issue retention and streaming, malformed unquoted quotes rejected in both incoming and existing-key files; escaped quotes/multiline valid fixtures accepted. Malformed email long-dot near miss is bounded; 137,257 direct differential shape inputs preserved old predicate behavior. Enum membership cached as a set. No actual CRM import.
- Windows/macOS and agent-runtime installation are not yet verified. No public deployment or test of production customer data is claimed.

## Historical evidence (previous release, not current status)

# Verified tests — Import Gate v1.0.0
Environment: Python 3.12.16, Linux x86_64.

- Actual CLI subprocess tests: **16 test methods passed** (several parameterized cases).
- 50,000 incoming records and 50 existing keys: **0.609 seconds** in one observed run including JSON write; 49,900 eligible, 100 quarantined (50 invalid decimal + 50 non-overlapping existing key collisions). SHA-256 of input CSV, existing keys and schema unchanged.
- Included example: 7 incoming records, 2 eligible and 5 blocked. Output exit 1 expected.
- Negative cases cover bad types, duplicates, composite keys, schema mistakes, formula and control prefixes, UTF-8, malformed rows, invalid existing keys, output collision, 100,001-record rejection and determinism.
- Synthetic datasets only; no live CRM import and no Windows/macOS verification. Formula detection is a conservative heuristic, not security certification or destination acceptance.

- Codex SKILL.md: quick_validate passed; this checks packaging/frontmatter, not agent behavioral performance.
