# Ledger Lens
**Trace the difference between two transaction exports without guessing which records match.**

Shiko Works · v1.0.1 · offline Python 3.9+ · no packages, accounts or API keys

Use it for an internal ledger vs. bank export, a shop's invoices vs. a payment export, or any two CSV tables with a shared transaction reference. The output separates exact matches, amount errors, date errors, missing records, and duplicate-key ambiguities. It also proves that every signed minor unit of the total difference is accounted for by those groups.

## Run the included example

Extract this ZIP into a directory, then open a terminal there.

```sh
python ledger_lens.py examples/book.csv examples/bank.csv
```

On some systems use `python3` or `py` instead of `python`. The example is supposed to exit **1**: a review is needed. Your report explains the 175.00 difference (scale 2): +100.00 ambiguous duplicates, +5.00 amount mismatch, +90.00 book-only, −20.00 bank-only. The date mismatch has zero amount contribution and still needs review. Two groups are matched.

Save a report to a **new** file:

```sh
python ledger_lens.py examples/book.csv examples/bank.csv --output my_report.json
```

The checked example result is in `examples/report.json`. To repeat automated tests:

```sh
python -m unittest discover -s tests -v
```

## Connect your exports

Expected columns: `reference,amount,date`. Additional columns are ignored. A reference must identify the same underlying transaction in both files: do not substitute nonunique customer names or descriptions. Leading zeros and letter case are preserved. Outer reference whitespace is trimmed; other control characters are rejected. Amount is a signed decimal string with up to 18 whole digits; decimal places must not exceed scale. No currency symbols, separators, exponents or rounding. Date is strictly Gregorian YYYY-MM-DD.

For VND and differently named columns, map the original headings explicitly:

```sh
python ledger_lens.py book.csv bank.csv --scale 0 --left-key "Mã đơn" --left-amount "Số tiền" --left-date "Ngày" --right-key "Reference" --right-amount "Amount" --right-date "Date" --right-delimiter semicolon --date-window 1 --output report.json
```

Use `--left-delimiter` or `--right-delimiter` with comma (default), semicolon or tab. `--scale` 0–6 defines the fixed number of fractional digits for BOTH sources; both must use the same currency/unit and sign convention. Date tolerance is 0–366 days inclusive and only changes whether one-to-one records need date review; amount matching remains exact.

## Interpret the output

- `left_records` / `right_records`: logical CSV record numbers including header as record 1, not physical line numbers for multiline quoted cells.
- `matched`: one record per side, amount equal exactly, date within tolerance.
- `ambiguous_duplicate`: more than one record on either side, even if group totals agree. No auto-matching or deletion.
- `left_only` / `right_only`: absent shared reference.
- `amount_mismatch`, `date_mismatch`, `amount_and_date_mismatch`: unique pair found, but review necessary.
- All amounts are strings representing signed integer minor units (e.g. "17500" at scale 2 = 175.00). A positive delta means left minus right is positive. Sum all status contributions and compare to the total gap. A zero gap does **not** imply reconciliation when unresolved statuses exist.
- Default JSON omits raw references; use `--include-keys` only on private reports. Amounts, record counts and row references remain sensitive. A key can be found by opening the original file at the logical record number.

Exit 0 = all groups matched; 1 = report with exceptions; 2 = invalid input/config or output cannot be created. Invalid files produce no partial balance calculation. Files are not changed. The output path is never overwritten.

## Limits and trust boundaries

UTF-8/UTF-8 BOM, ≤64 MiB per CSV, ≤100,000 records per side; both must contain at least one row. No XLSX parser, currency conversion, fuzzy matching, split/partial-payment allocation, accounting balance verification or bank integration. It does not infer whether a missing or duplicate group is a valid transaction, payment in transit, fraud or error. Review source evidence before modifying accounting records. Input must have standard delimited CSV syntax. Reports are JSON, not spreadsheet formulas; do not paste raw strings into spreadsheet programs without validating them.

Verified on Python Linux only as documented in TEST-RESULTS.md; Windows/macOS instructions are expected to be portable but were not tested on those systems.

## Installed version

Run `python ledger_lens.py --version` from this skill folder.

## Patch release changes

Reject malformed CSV on both CLI and Web; keep same-file input warnings, clear stale selected-file state, and align the Web oracle with the current CLI.
