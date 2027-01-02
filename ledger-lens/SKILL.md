---
name: ledger-lens
description: Reconcile two CSV transaction exports using an explicit shared identifier, exact minor-unit amounts and ISO dates; attribute the signed balance difference and identify missing, mismatched or ambiguous duplicate records. Use for keyed local CSV comparisons, not bank connections, fuzzy matching or accounting entry changes.
license: MIT
metadata:
  version: "1.0.1"
---

# Ledger Lens

Use the bundled `ledger_lens.py` in this skill folder. It reads CSVs locally and returns deterministic JSON with reconciliation evidence. Do not modify or upload the input.

1. Establish the reference, amount and date columns in each export, currency/sign convention, decimal scale and permitted date window. Read headers first, avoiding unnecessary raw-data disclosure. If the shared identifier is uncertain, ask before comparing.
2. Run `python "<skill-folder>/ledger_lens.py" "<left.csv>" "<right.csv>"` with actual column names and delimiter flags when needed; see [README.md](README.md). Supply `--scale 0` for integer-unit VND, or the appropriate scale 0–6.
3. Interpret exit 1 as valid report with exceptions, exit 2 as invalid input/output. Never claim a successful balance reconciliation without checking the report status and conservation flag.
4. Explain signed gap contributions by status, use source record number references, and distinguish one-to-one date/amount discrepancies from ambiguous duplicate groups. Zero net gap is insufficient if any unresolved groups remain. Do not infer duplicate deletion, fraud or confirmed payment from the report alone.
5. Keep keys redacted by default and use `--include-keys` only when authorized and necessary. Save optional JSON to a new output path; never overwrite input or existing report.

Read [README.md](README.md) for output interpretation, supported format and limitations. The supplied example is designed to produce a review result, not a clean result.
