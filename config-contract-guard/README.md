# Config Contract Guard
**v1.0.2 · Local developer tool · Zero dependencies**

Catch deployment configuration drift before your app starts. Compare a version-controlled dotenv example with a local dotenv file. Fail on missing required keys, unexpectedly empty values, or undeclared keys. No literal value or malformed input text is printed.

## Quick start

Requires Python 3.10+ (tested with 3.12.16 on Linux; not yet verified on Windows or macOS). No installation or network access. Contract and target must be separate physical files; accidental aliases such as hardlinks or symlinks to the same file are refused.

From the extracted product directory:

```sh
python scripts/config_contract_guard.py examples/example.env examples/missing.env --optional ANALYTICS_ID
```

The command exits 1 and reports missing `DATABASE_URL`, blank `API_TOKEN`, and unexpected `LEGACY_PORT`:

```json
{
  "contract_keys": 4,
  "empty_disallowed": ["API_TOKEN"],
  "extra_allowed": false,
  "extra_keys": ["LEGACY_PORT"],
  "missing_required": ["DATABASE_URL"],
  "status": "fail",
  "target_keys": 3
}
```

The good example passes:

```sh
python scripts/config_contract_guard.py examples/example.env examples/local.env --optional ANALYTICS_ID
```

## Use on your own project

```sh
python /path/to/config-contract-guard/scripts/config_contract_guard.py .env.example .env.local
```

| Flag | Purpose |
|---|---|
| `--optional KEY` | A contract key may be absent. Repeat as needed. |
| `--allow-empty KEY` | A declared key may have an empty literal value. Repeat as needed. |
| `--allow-extra` | Report, but do not fail for, additional target keys. |
| `--version` | Print version. |

Every assignment key in the example forms part of the contract. Example values are ignored. Optional keys present in the target still must be nonempty unless separately allowlisted. Additional keys are never silently hidden. Duplicate keys and invalid assignments are **input errors**, not accepted overrides.

### CI gate

Run the same command using a synthetic or ephemeral dotenv fixture already available on the runner. Keep real environment files out of source control; do not create them by printing production credentials to logs.

```sh
python scripts/config_contract_guard.py examples/example.env examples/local.env --optional ANALYTICS_ID
```

Exit 0 = passes contract; 1 = valid input with contract drift; 2 = invalid input/arguments or unreadable file. A check failure exits nonzero, so no special wrapper is needed. Capture the JSON output if required by your CI. Key names and line numbers are visible; inspect output before sending it outside the team.

## Exact supported input

UTF-8 (with optional BOM), LF/CRLF/CR, comments, `KEY=VALUE`, optional `export`, spaces around the assignment, single-line single/double-quoted strings, and inline comments. Keys are ASCII letters/underscore followed by ASCII letters/digits/underscore. Unquoted hashes inside words are literal; whitespace followed by a hash is an inline comment. A hash at the start of an unquoted value is a comment. Double quotes support escaped characters *for locating the closing quote only*. Single quotes treat backslash literally. Quoted spaces count as nonempty.

This deliberately checks the lexical contract, not a shell or runtime dotenv implementation. It never expands variables, sources a script, evaluates substitutions, or constructs a resolved environment. A literal such as `${MISSING}` is nonempty, even if your loader later resolves it to nothing. Multiline strings, alternate key syntaxes, and provider-specific dotenv extensions are unsupported. Restricted to 2 MiB per file.

The tool reads only the two specified files; it does not examine process environment variables or mutate inputs. It cannot validate credential freshness, value types, database connectivity, or server behavior. In JSON, key names and counts remain visible; **not a general secret scanner or anonymizer**. The command-line parser may echo bad arguments, so never pass literal credentials as arguments.

## Verify installation

```sh
python -m unittest discover -s tests -v
```

28 black-box CLI tests cover pass/fail/error statuses, missing/optional/extra/empty keys, quotes, BOM/CRLF/Unicode, malformed input, duplicates, deterministic ordering, and value redaction. The suite uses synthetic inputs only.

## Patch release changes

Avoid quadratic assignment parsing on long whitespace inputs and preserve value redaction.

Current verification: [TEST-RESULTS.md](TEST-RESULTS.md).
