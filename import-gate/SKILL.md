---
name: import-gate
description: Preflight a local CSV against an explicit field schema and optional existing-key export, report row-level data type, duplicate, existing-key and spreadsheet-formula risks before bulk import. Use for CSV migration or create-only import QA; does not perform the import or guarantee destination acceptance.
license: MIT
metadata:
  version: "1.0.1"
---

# Import Gate

Use the bundled `import_gate.py` in this skill folder. It reads original CSV files without changing or uploading their contents and produces redacted JSON findings.

1. Determine the destination field contract from supplied documentation/schema. Do not infer a business rule solely from incidental sample values. Read [README.md](README.md) and `examples/schema.json` for supported type/options/composite text keys.
2. If collision checks are needed, obtain a purpose-limited existing-key CSV already authorized and containing only the configured key columns. Do not connect to a destination system or retrieve other fields.
3. Run `python "<skill-folder>/import_gate.py" "<incoming.csv>" "<schema.json>"` with `--existing-keys "<keys.csv>"` and delimiter flags if appropriate. Use an unused output path for saved JSON.
4. Exit 0 passes defined local rules; exit 1 identifies records requiring review, not necessarily an erroneous program run; exit 2 means no reliable result/input invalid or unable to write. Explain issue counts and quarantine logical record numbers, preserving raw values locally.
5. Distinguish batch duplicates from existing-key collisions. Never silently merge or remove rows; never promise that an eligible row will be accepted by a destination. Existing-key matching assumes create-only, exact stripped case-sensitive text. Formula-prefix findings are a conservative risk heuristic, not spreadsheet security certification.

See [README.md](README.md) for schema and reporting limitations. Review destination-specific acceptance requirements and export freshness separately.
