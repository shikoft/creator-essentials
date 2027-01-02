# Frontend Form QA v1.0.4
**Free and open source · MIT · Local only**

A portable agent skill for frontend and API form QA. The Python helper creates reproducible valid/invalid/boundary cases from explicit JSON field rules. It generates fixtures; it does not launch a browser, execute API requests, scan a repository, access credentials or automatically fix code.

## Install the whole folder
Copy the intact `frontend-form-qa` directory, not only SKILL.md, into the appropriate skill path. These are the official documented project-level locations:
- Claude Code: `.claude/skills/frontend-form-qa/`.
- Google Antigravity: `.agents/skills/frontend-form-qa/`.

Ask your agent to use frontend-form-qa for the form under test (e.g. `/frontend-form-qa` in Claude Code or Antigravity if available). This bundle follows [Agent Skills specification](https://agentskills.io/specification), uses only portable frontmatter and bundled Python scripts. See [Claude skills](https://code.claude.com/docs/en/skills) and [Antigravity skills](https://antigravity.google/docs/skills/) for their installation details. Agent-specific runtime discovery has not been tested; no platform-specific permissions are requested.

## Run without an agent
Python 3.9+, standard library only. Run from skill root:
```bash
python scripts/generate_cases.py examples/profile-contract.json
python scripts/generate_cases.py examples/profile-contract.json --output cases-new.json
python tests/smoke.py
```
Use `python3` or `py -3` if applicable. Output defaults to JSON on stdout; optional file must be new. Exit 0 = fixtures generated; exit 2 = CLI/contract/encoding/I/O error. The CLI configures stdout/stderr as UTF-8 even with redirected legacy-code-page output; JSON fixture file is UTF-8. The smoke runner decodes captured bytes strictly and synchronously, so an encoding error fails the suite rather than disappearing in a Windows reader thread. If writing fails during disk I/O, an incomplete **new** file may remain; inspect rather than overwriting it.

## Contract (strict JSON)
Top-level object with exactly `fields`, array of 1–32 definitions. Each field requires:
- `name`: distinct flat ASCII identifier starting with a letter or underscore, up to 64 chars; reserved prototype keys rejected.
- `type`: `string`, `integer`, `number`, `boolean`, `enum`, `date`.
- `required`: true/false JSON boolean. Required means property must be present. All provided values must satisfy type; null is invalid for every type. An empty string is valid for strings unless `minLength` excludes it, and for enums only if explicitly listed; an empty string is invalid for date. Missing optional fields are valid; don't assume UI required and API required have the same semantics.

| Type | Optional/required rules |
| --- | --- |
| string | optional `minLength` and `maxLength`, integers 0–512, count Unicode code points; no trimming/normalizing. Omission means no corresponding semantic bound. |
| integer | optional inclusive `min`, `max`, integer JSON literals, contract bounds within ±1e12. Fractional values, booleans and strings are invalid. |
| number | optional inclusive finite `min`, `max`, contract bounds within ±1e12. JSON numbers only, no boolean/string coercion; decimal literals must survive a finite binary64 shortest-decimal round trip without changing their decimal value. Boundary-outside uses adjacent floating-point number (not a business rounding rule). |
| boolean | true or false only; not 0/1 or strings. |
| enum | required `values` array with 1–20 unique strings, each up to 256 Unicode scalar values (lone surrogates are refused); empty string valid only if listed. |
| date | optional inclusive `min`, `max` in strict YYYY-MM-DD, real Gregorian dates from 0001 to 9999; not time or timezone. |

Unknown keys, duplicate JSON keys, impossible bounds and malformed UTF-8/JSON are rejected. Contract max 200 KB. Integer/number limits and length caps constrain supported contract definitions, not invented extra app rules. For example, omitting `maxLength` does not generate a bogus too-long case. Generator length examples for unbounded strings are deliberately small. Browser JS strings use UTF-16 length unless configured otherwise; the Unicode max-length and below-minimum probes help reveal that difference. JSON numeric values may be converted by a server/framework; test its actual parsing rather than telling the user all systems distinguish textually `1` and `1.0`.

Sample:
```json
{
  "fields": [
    {"name":"displayName","type":"string","required":true,"minLength":2,"maxLength":40},
    {"name":"age","type":"integer","required":true,"min":18,"max":120},
    {"name":"theme","type":"enum","required":false,"values":["light","dark"]}
  ]
}
```
Larger six-field sample: examples/profile-contract.json; generated examples/profile-cases.json has **57 cases: 18 expected valid, 39 expected invalid**. Each invalid payload changes one field relative to valid baseline. The JSON includes generatorVersion and contractSha256 (SHA-256 of parsed contract serialized with sorted keys, compact separators, and ASCII escaped Unicode); save these, the fixture file and case IDs for deterministic replay. This digest is not a hash of UI/server code. A fixture example:
```json
{
  "id": "age:min-outside",
  "kind": "invalid",
  "field": "age",
  "rule": "min",
  "expectedContract": "reject",
  "expectedErrors": [{"field":"age","rule":"min"}],
  "payload": {"displayName":"xxxxxx","age":17,"score":0,"newsletter":true,"theme":"light","startDate":"2026-01-01"}
}
```
This exact fixture is from the six-field sample; all other values preserve the valid baseline. No fake application pass statuses. Four v1.0.1 coercion fixtures explicitly reject empty numeric strings and string booleans under the strict contract. A real app may intentionally convert them; test the actual serialized result against its documented behavior. v1.0.3 also probes empty strings at constrained strings, enums and dates, plus astral Unicode code points exactly at the maximum and just below the minimum.

## Real test integration
The skill provides a client/server testing workflow in SKILL.md. Map fixtures to your existing test suite. Frontend controls usually yield strings; API error schema is application-specific. For omission/null/wrong types a server test is often the right place. Don't treat client coercion as server acceptance or assume a valid fixture automatically proves authorization. Avoid real personal data, production mutations and network calls. Extend with manual cases for cross-field rules, email/regex, passwords, uniqueness, nested/array values, exclusive bounds, decimal scale/step/rounding, date-time/timezone conversion, grapheme/UTF-16 vs codepoint units, normalization, business logic, accessibility beyond the checks described, persistence, authorization and concurrency. SKILL.md describes exact request-payload inspection and controlled double-submit/stale async response checks where applicable; these are not automatically executed by this CLI. This is a focused fixture generator, not a security scanner, complete test suite, accessibility certification or fuzzing tool.

## Verification
Python Linux actual CLI subprocess tests passed using generated temporary synthetic contracts: 57 sample cases (18/39), deterministic output, exclusive no-overwrite file write, one-field negative mutations, malformed/invalid contracts, strict type/range and edge checks, four coercion fixtures, five new empty-string/Unicode sample probes, explicit enum-empty acceptance, and version/contract digest assertions. Five v1.0.2 UTF-8 regression cases deliberately run the child with a legacy code page, including Vietnamese input/output paths, missing-file diagnostic, unknown argument and non-ASCII invalid field. See tests/smoke.py for exact assertions. No actual user UI/API run, v1.0.4 Windows/macOS or Claude/Antigravity installation test performed in this test environment. Windows verification is still required for this release candidate. MIT license; contributions welcome.

## v1.0.4 hardening
Only existing regular contract files are accepted. Decimal underflow, overflow and excess precision are rejected before generation rather than silently rounding a contract bound. Normal decimal inputs such as 0.1 remain supported. JSON fixtures are streamed to avoid constructing a second full-size output string; formatting and deterministic sample output are unchanged except for the generator version. Additional adversarial tests are in tests/audit_regression.py.

## Installed version

Run `python scripts/generate_cases.py --version` from this skill folder.

## Patch release changes

Reject underflow, overflow, unsupported numeric precision, malformed Unicode and nonregular input before generating cases; stream JSON output. Preserve deterministic field contract digests.

Current verification: [TEST-RESULTS.md](TEST-RESULTS.md).
