# API Snapshot Diff
**v1.0.1 · Offline JSON regression gate · Zero dependencies**

Compare two previously captured JSON response snapshots in CI or during a refactor. Catch removed fields, type drift, unexpected additions, array length changes and, optionally, changed scalar values. Reports JSON Pointer paths and change types rather than response values.

This is intended for captured fixtures, mocks, and reproducible regression checks. It does not call a live API or replace API/integration tests.

## Quick start

Requires Python 3.10+ (tested on Linux with 3.12.16; Windows and macOS not yet verified). No installation, credentials, or network access.

From the extracted product directory:

```sh
python scripts/api_snapshot_diff.py examples/baseline.json examples/candidate.json
```

The command exits 1 with a deterministic report of five structural differences. For example:

```json
{
  "path": "/account/active",
  "kind": "type_changed",
  "before_type": "boolean",
  "after_type": "string",
  "breaking": true
}
```

Compare a compatible response while ignoring a dynamic timestamp:

```sh
python scripts/api_snapshot_diff.py examples/baseline.json examples/compatible.json --allow-added-fields --mode values --ignore /generatedAt
```

Exits 0, reports a non-breaking addition. Without `--allow-added-fields`, that addition fails the gate.

## Modes and flags

| Argument | Behavior |
|---|---|
| `--mode shape` | Default: compare object field sets, value types, and array lengths/item shapes. Scalar values of the same type may change. |
| `--mode values` | Includes scalar value comparisons. Literal values are omitted from differences. |
| `--ignore POINTER` | Ignore an exact documented dynamic field or subtree by RFC 6901 JSON Pointer. Repeatable. |
| `--allow-added-fields` | Record additions to object fields as non-breaking. Removals/types/array lengths still fail. |
| `--max-results N` | Report the first N differences (1–10,000; defaults to 250), while counting all differences. A 1 Mi-character cumulative escaped-path budget may truncate the list sooner; `path_budget_exhausted` identifies that case. |
| `--version` | Print version. |

JSON Pointer: `/data/0/id` identifies the first item's id. A key `a/b` is written `/a~1b`, and a key `~id` as `/~0id`. Empty root ignore is forbidden; `/` identifies an empty-string object key. Ignore pointers must exist in one input or the check exits 2, making obvious typos fail closed. Ignore paths are exact, not wildcard expressions. Ignoring an array child does not ignore its parent length; ignore the whole array if that is explicitly desired. A removed or added ancestor is still a difference unless that ancestor itself is ignored.

Objects are compared regardless of key order. Arrays are intentionally positional (no sorting or guessing IDs), so response reordering can be a difference. Numeric representations are compared with exact decimal arithmetic in values mode: 1.0 and 1e0 compare equal, but differing decimal values are detected. Booleans and numbers are distinct types.

## CI usage

Save synthetic or properly sanitized fixtures as `baseline.json` and `candidate.json`, then run:

```sh
python /path/to/api-snapshot-diff/scripts/api_snapshot_diff.py baseline.json candidate.json --mode values
```

Exit 0 = no breaking differences under the selected policy; 1 = breaking differences; 2 = tool/input error. For more output without changing the gate, increase `--max-results`. If `truncated` is true, inspect `breaking_count` and `difference_count`, not merely the returned list.

Reports show keys/paths, types, and array lengths, so they may still contain sensitive metadata. The CLI does not print scalar values or raw malformed JSON and performs no write operations on snapshots. It does **not** anonymize key names or input files. Do not pass secrets in CLI arguments. Review reports before publishing them.

## Limitations

Accepts standalone UTF-8 JSON (optional BOM), up to 8 MiB per snapshot, with nesting depth at most 100. Rejects duplicate object keys, nonfinite numeric constants, invalid JSON, and invalid UTF-8. Does not parse HTTP headers/status, JSON Lines, XML, protobuf, JSON Schema, multipart, or streaming responses. Does not automatically normalize timestamps, identifiers, ordering, or array membership. A passing comparison only proves the selected fixture comparison; it cannot prove live API behavior, authorization, performance, or business-semantic compatibility.

## Verify installation

```sh
python -m unittest discover -s tests -v
```

32 black-box tests cover shape/value comparisons, additive compatibility, array behavior, type changes, redacted reports, decimal precision, JSON pointer escaping, BOM/Unicode, parse errors, input limits and deterministic result truncation. All fixtures are synthetic.

## Patch release changes

Bound retained diff detail and aliasing costs; full change counts and deterministic truncation remain exact.

Current verification: [TEST-RESULTS.md](TEST-RESULTS.md).
