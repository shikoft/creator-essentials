# Import Gate
**Catch bad records, existing-key collisions and risky spreadsheet prefixes BEFORE a bulk CSV import.**

Shiko Works · v1.0.1 · offline Python 3.9+ · no packages, accounts or API keys

A preflight gate for importing CRM contacts, inventory, account tables or migration records. Define the destination's field contract in JSON, optionally export existing keys, then get a privacy-conscious report of which incoming records need review. The original CSV is never transformed or uploaded.

## Run the example

```sh
python import_gate.py examples/incoming.csv examples/schema.json --existing-keys examples/existing.csv
```

Use `python3` or Windows `py` if those are the executable names. Expect exit **1**, because this dataset intentionally includes issues. 7 synthetic incoming records: 2 pass the defined checks and 5 need review. The report identifies both copies of a duplicate key, an existing-key collision, a bad data-type row and a risky formula prefix. See `examples/report.json`.

```sh
python import_gate.py examples/incoming.csv examples/schema.json --existing-keys examples/existing.csv --output my_report.json
python -m unittest discover -s tests -v
```

## Define a schema for YOUR destination

A schema is explicit; nothing is guessed. The CSV header set must exactly match the schema field set, with any order. Every header must be non-empty, unique, unpadded and free of control characters. Each field is configured with type and optional options.

```json
{
  "fields": {
    "vendor_id": {"type": "text", "required": true, "max_length": 32},
    "email": {"type": "email", "required": false},
    "active": {"type": "boolean", "required": true}
  },
  "unique_key": ["vendor_id"]
}
```

Supported types:

| type | Rule |
|---|---|
| text | Non-empty only if required; optional max_length |
| integer | ASCII decimal digits, optional sign, ≤18 digits |
| decimal | Signed fixed-point, ≤18 whole and ≤6 fractional digits, optional scale 0–6 (max accepted decimals) |
| date | Real Gregorian YYYY-MM-DD |
| email | Basic non-space local/domain/dot shape only; not deliverability or standards-complete validation |
| boolean | Exactly true, false, 1 or 0 |
| enum | Supply `values` array of allowed non-empty strings |

Field values are evaluated after stripping outer whitespace. Original bytes are never modified. `required` defaults to false. `max_length` counts Unicode code points after stripping whitespace. `unique_key` is optional and must consist of required text fields, supporting multi-column tuples. It compares exact case-sensitive stripped text; leading zeros preserved. No case-folding, fuzzy normalization or dedup merging. Unknown/duplicate schema properties fail closed.

To detect existing identifiers for a **create-only** import, export a CSV containing exactly the configured key columns (no other sensitive fields) then use `--existing-keys`. A collision blocks all incoming copies; it does not decide whether an update is intentional. Duplicate or invalid existing keys make the preflight invalid because the reference dataset cannot be trusted. An existing export with header only is valid (no recorded keys).

Set `--delimiter` or `--existing-delimiter` to comma (default), semicolon or tab.

## Report

- `quarantine_record_numbers`: records failing one or more checks; manually review the rows in the original file.
- `issues`: codes, field names, logical record numbers including header as record 1; raw field values and key values omitted deliberately. Up to the first 10,000 individual issue entries (and at most 1 Mi-character cumulative field names) are reported; `issues_truncated` indicates more, while issue counts and ALL quarantined record numbers remain exact.
- `eligible_record_count`: records that pass these local rules, NOT records guaranteed to import successfully.
- Exit 0 clean, 1 review, 2 invalid input/configuration/output. A malformed file or untrustworthy existing-key list produces no eligibility claim.
- Formula risk is deliberately conservative: text beginning with =, +, -, @, common fullwidth equivalents, or leading tab/line-break after spaces is flagged. Signed numeric values are accepted only when a number is valid and no leading tab/line break is present. This is a risk heuristic, not a complete spreadsheet security guarantee. Keep reports as JSON and do not open untrusted input in spreadsheet software before isolating risk.

## Limitations

UTF-8/UTF-8 BOM. Inputs <=64 MiB and <=100,000 logical records; <=500 columns. JSON schema <=1 MB. Python CSV strict mode plus explicit rejection of quotes inside unquoted fields; no XLSX parser, destination API, recursive JSON fields, timezone parsing, email verification, business-specific constraints, fuzzy duplicates or Unicode normalization. Existing-key export freshness matters, as do destination collation and restrictions; validate against destination separately. JSON report contains fields and row references and may still be sensitive; keep it local.

Verified on Python Linux only as documented in TEST-RESULTS.md; no actual CRM was accessed and Windows/macOS have not been tested.

## Installed version

Run `python import_gate.py --version` from this skill folder.

## Patch release changes

Stream valid incoming rows, bound retained issue detail, and reject malformed and invalid input without misleading eligibility reports. Email-shape checking is linear on long near misses; enum membership uses a validated set.
