# Verified tests — Ledger Lens v1.0.0
Environment: Python 3.12.16, Linux x86_64.

- Actual CLI subprocess tests: **14 test methods passed** (several parameterized cases).
- 50,000 records on each side (100,000 rows total): **2.004 seconds** in one observed run including report write; 49,500 matched, 500 amount mismatches, signed gap −500 minor units (scale 0), conservation verified; original input SHA-256 unchanged.
- Included example: 7 left records, 6 right records; 7 key groups; +17,500 minor-unit difference reconciled into status contributions. Output exit 1 is expected.
- Negative cases cover malformed input, bad dates/amounts, ambiguous duplicates, distinct ID normalization, invalid UTF-8, delimiter/BOM and unsafe key controls, same-value duplicate totals, output collisions, 100,001-record rejection and deterministic results.
- Synthetic datasets only; no accounting system or actual financial records. No Windows/macOS verification, no guarantee of throughput on other hardware.

- Codex SKILL.md: quick_validate passed; this checks packaging/frontmatter, not agent behavioral performance.
