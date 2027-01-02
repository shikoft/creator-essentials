---
name: frontend-form-qa
description: Builds deterministic positive, negative and boundary cases from an explicit local form-validation contract, then guides verification of frontend forms and server/API validation. Use for form regressions, required fields, lengths, numeric ranges, enums, dates, payload types and client/server disagreements. Does not generate arbitrary penetration tests or claim browser testing from fixture generation alone.
license: MIT
metadata:
  version: "1.0.4"
---

# Frontend Form QA

Requires Python 3.9+ standard library for fixture generation; no network or third-party packages.

## 1. Establish the contract
Read the actual UI form, serializer/request shape, and server-side schema/validation for the requested feature. Identify field names, type, presence requirement, bounds and accepted enum/date values. Compare the HTML attributes/DOM behavior (required, min/max, min/max length, step, options), client schema, exact serializer and server contract. If rules conflict or cannot be inferred, report the conflict rather than inventing constraints or silently picking one side.

Use only local synthetic data; do not copy real customer, password, payment, session, or personal information into fixtures. Keep the test scope limited to the requested form and safe local or approved test environment.

Create an explicit flat JSON contract following [README.md](README.md) and [examples/profile-contract.json](examples/profile-contract.json). Required means property presence, not automatically nonempty text; minLength, enum or date constraints decide whether an empty string is valid. Optional omission is not null. String lengths count Unicode code points, not UTF-16 code units or grapheme clusters. The helper does not infer rules from DOM or code. It deliberately covers six scalar types, not nested objects, regex or cross-field business logic.

## 2. Generate contract fixtures
From this skill directory, use:
```bash
python scripts/generate_cases.py examples/profile-contract.json
python scripts/generate_cases.py path/to/contract.json --output path/to/new-cases.json
```
On systems with separate Python commands use `python3` or `py -3`. Exit 0 means JSON fixtures were generated, not that a UI passed. Exit 2 means bad arguments, invalid contract/encoding or unavailable output. CLI stdout and stderr are UTF-8, including redirected Windows output. The output path must not exist; never overwrite a user's fixtures.

The first case is a valid baseline; each invalid case changes only one field. Save case IDs, generatorVersion, contractSha256, and the fixture file for deterministic replay. The digest tracks the parsed contract (sorted-key JSON), not the app version. `expectedContract` and `expectedErrors` express the supplied contract's expected result, not an observed UI response. Read the case's id, payload and rule; the script self-checks fixture consistency.

## 3. Verify real behavior
Use the project's existing test tools and follow the framework's local test conventions. Do not install a new dependency or contact production just because this skill was invoked.

### Browser checklist (only if available)
- Compare contract rules to actual input/control constraints and client validation after each relevant edit. Record a discrepancy if the DOM accepts what the server rejects, or blocks valid values. A native control may reject/normalize inputs before submit: don't force an impossible DOM state and call that normal interaction.
- Use stable label/role locators, normal input and keyboard navigation. Check empty/invalid entry, associated visible error, correction, valid submission. Capture the exact serialized JSON from the existing test request/mock, including property presence and JSON types. Explicitly test the cases `""` → 0, `"true"`/ `"false"` → boolean, omitted optional → null: if the app intentionally normalizes, test the documented mapping; otherwise flag drift. Do not confuse text displayed by a control with the outbound payload.
- Closed-loop state: verify no unexpected API request from a client-rejected form. Use a controlled pending response (test-only mock/deferred promise) and two rapid submit attempts; check request count and button/loading state. If async field validation or changing inputs can race, resolve the newer response first, then the older one; stale results must not replace the latest state. Test double-submit/idempotency behavior according to the app's contract, not a blanket requirement.
- When relevant, compare code-point length to UTF-16 and user-perceived grapheme clusters (e.g. emoji and combining marks), and check locale/timezone date formatting. A date-only value such as 2026-01-01 should not shift a day through UTC/local conversion when the contract requires the same calendar date. Record locale, timezone, browser/test version for replay.

### Server/API checklist
- Send exact synthetic JSON via an existing isolated local test client, bypassing UI restrictions. Distinguish absent key, empty string, null, boolean, fractional value and numeric string. Confirm whether the server rejects or deliberately normalizes each input. Verify actual status/body/error schema against the app contract, not assumed status codes; invalid requests should not cause unintended state changes.
- For the strict sample contract, `age:empty-string-not-number`, `score:empty-string-not-number`, and `newsletter:string-true-not-boolean`/ `newsletter:string-false-not-boolean` are expected rejections (type errors). These are fixture expectations only; a real API result requires a test. Use isolated test data/database and no production transactions.
- Add cases manually for dependency/cross-field rules, trimming/coercion, masks, normalization/length units, exclusive bounds, decimal scale/step/rounding, date-time/timezone/locale, authorization, uniqueness, persistence and business-specific state changes when relevant. These are outside the generator's supported contract.

Compare intended contract, actual client and actual server results. If tools/environment are unavailable, provide prepared fixtures and name the missing verification; do not describe them as executed. Report which case IDs passed/failed, actual evidence, minimal reproduction and remaining gaps. Apply changes only within the requested scope, re-run relevant regression tests before claiming success.

Decimal bounds must be finite and round-trip through the generator's binary64 representation to the same shortest decimal value. If a contract needs more precision, document that limitation and use exact-decimal application tests instead of weakening the contract. Enum strings must not include lone surrogate code units.
