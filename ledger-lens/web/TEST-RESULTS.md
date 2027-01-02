# Current verification — Ledger Lens Web v1.0.1

Linux x86-64; Python 3.12.16, FFmpeg 7.1.6 and Node 24.24.0 / Chromium as required by the tool. Synthetic offline fixtures.

- 15 differential/core methods and Chromium actual browser integration at 390/768/1440 widths.
- Chromium demo keyboard activation, report parity with synchronized Python v1.0.1, local upload/mapping, exact BigInt, malicious key displayed as text, stale and changed/same-file inputs, invalid UTF-8, 65-row pagination, export/reset, no page errors or HTTP(S) requests. Licensed local fonts and CSP tested. Shared warm-ivory/navy/cobalt theme does not change calculation.
- Windows/macOS and agent-runtime installation are not yet verified. No public deployment or test of production customer data is claimed.

## Historical evidence (previous release, not current status)

# Ledger Lens Web v1.0.0 — actual verification

Environment: Linux x86-64, Node v24.24.0, Python-executed original Ledger Lens CLI v1.0.0.

- **14/14 Node test methods PASS**; includes twelve seeded differential fixture sets plus explicit comparisons against actual Python CLI. Example report deeply matches prior checked CLI JSON. Tests cover exact BigInt arithmetic with 18 whole + 6 fractional digits, signed and zero amounts, 0–6 scale, date validity/tolerance including year 0001, comma/semicolon/tab and UTF-8/BOM, quoted CRLF/doubled quotes, malformed CSV, invalid fields, duplicate ambiguity with zero total gap, codepoint order and ID case/zero, required headers, report raw-key opt-in/redaction, oversized rows/columns/cells/bytes, and hash-only CSP.
- Synthetic volume benchmark, **50,000 records per side, 100,000 total**: 794.508 ms in one observed Node run for parsing and reconciliation, 49,500 matched, 500 amount mismatches, exact gap −500 minor units, conservation flag true. This is a Node engine observation, **not** browser rendering performance.
- Browser UI test source is supplied with desktop/mobile viewport checks, actual local file input and browser download, XSS-literal drill-down, error and pagination test cases. In this execution environment Chromium launch failed (wrapper linked to missing executable); therefore no browser UI, screenshot, download interaction, keyboard, layout or network-request checks were claimed as passed. These await actual private preview/browser verification.
- No customer records, paid services, banking integration, external packages at runtime or live site edits. Browser app has no guarantee of accounting correctness or import authorization.

## Site typography source synchronization (2026-12-31)
- Rebuilt self-contained HTML is byte-for-byte identical to the fixed Site page: 270,798 bytes, SHA-256 `cc978588486a0c0754f5d032f34dcc4a45d34a15d6f4105dd44d998178d84439`; same script hashes/behavior and unchanged sample CSV/report. The canonical source now contains licensed local Be Vietnam Pro WOFF weights 400, 600 and 700 and the SIL OFL 1.1 notice. Build-time embedding recomputes only the approved stylesheet CSP hash and allows only `font-src data:`; no network font fetch.
- **15/15 Node tests passed** after the source synchronization (all 14 original methods and one specific bundled-font/CSP/heading regression). Independently inspected all three WOFFs with already-installed fontTools: internal OS/2 weight classes 400, 600 and 700 match the declarations; all 154 Vietnamese NFC and combining-character test characters are present in every face.
- Actual browser test now explicitly loads the three faces on Vietnamese text and checks loaded state and zero heading tracking, in addition to earlier functional and responsive assertions. Retried browser launch on the local wrapper; it failed before opening a page with exit 127, `/usr/lib/chromium/chromium: not found`. No actual local browser/render or mobile screenshot check was claimed as passed. No dependency installation, public deployment or data changes.
- The earlier archived v1.0.0 ZIP is retained unchanged; regenerate/release an updated package only when coordinating distribution of this corrected source.
