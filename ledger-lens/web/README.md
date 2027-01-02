# Ledger Lens Web
**Reconcile two transaction CSV exports in your browser. No install, account, uploads or third-party runtime dependencies.**

Shiko Works · Browser edition v1.0.1 · MIT · Vietnamese-first UI

## Run it

Extract the ZIP and open `index.html` in a modern browser. There is no server, build step or Python dependency for users. Click **Chạy dữ liệu mẫu** to run the synthetic example; alternatively select two CSV files, select their delimiter and explicitly map identifier, amount and date fields.

The sample contains seven groups: 2 matched and 5 requiring review. Total A=725.00; B=550.00; gap A−B=175.00. Gap contributors are +100 duplicate ambiguity, +90 left-only, +5 amount mismatch, −20 right-only and 0 date mismatch. This is a synthetic demonstration, not a customer data set.

## User workflow

1. Choose two exports from **distinct data sources** with a shared transaction reference, same currency and sign convention.
2. Choose correct delimiter for each CSV (comma, semicolon or tab), and map three different columns. Default names are reference, amount, date.
3. Choose fixed decimal scale (0 for integer-denominated VND, 2 for many currencies) and permitted date difference in days. Amounts are exact signed integer minor units represented as strings (BigInt internally), not floating point. Never perform currency conversions.
4. Click **Đối soát ngay**. Invalid input shows errors and no balance calculation. A zero gap does not imply a clean result when groups remain unmatched or ambiguous.
5. Filter results, expand groups and check logical record references in the original CSV. Use **Tải báo cáo JSON** for the entire result including all groups and records, not just the displayed page.
6. Raw reference values are excluded by default. Toggle **Thêm mã giao dịch vào báo cáo** only when necessary. After changing options, rerun; old results are deliberately hidden.
7. Use **Đặt lại** or close the tab to discard displayed data/references. Reset is not a secure memory erase; downloaded reports remain on disk until you remove them.

## Implementation and integration

- `index.html` is the built, self-contained document. Copy as-is to a dedicated static route; for a private local preview open directly from disk. It has a Content-Security-Policy meta tag permitting only SHA-256-hash-approved inline script/style, data-URI fonts, and denying network connections.
- `src/shell.html`, `src/style.css`, `src/ledger-core.js`, `src/app.js` contain readable source. The three local Be Vietnam Pro WOFF binaries and SIL OFL 1.1 license are in `src/fonts/`; the build embeds only these fonts as data URIs. **Do not** hand-edit generated scripts/styles in `index.html` without rebuilding or their hashes will stop script/style execution.
- Run `python build.py` to deterministically regenerate `index.html`. Only the build/test developer needs Python/Node.
- For embedding in existing Site, use a separately loaded route rather than splicing code into an unrelated page; preserve the page's CSP and don't introduce analytics or external dependencies. The site-version navigation links point to relative Site routes; direct local-file use of the reconciliation tool is offline, but those optional navigation links require the hosting Site. A site-level CSP may be more restrictive. Verify actual generated live/preview document independently.
- The bundled source uses `File.arrayBuffer`, fatal UTF-8 decoding, text-only DOM rendering, BigInt, Intl, Blob download. No network APIs, localStorage, service worker, tracking or remote font requests. Be Vietnam Pro is bundled under SIL OFL 1.1 (license in `src/fonts/BeVietnamPro-OFL.txt`), with system-font fallback. Browser extensions and operating systems may still access user files, and reports include amounts/record counts, so protect the device and output. The CSP is not a security certification.

## Supported inputs and limits

CSV UTF-8/UTF-8 BOM, strict quoting (quoted newlines, doubled quotes; reject quote characters in unquoted fields), <=16 MiB per file, <=100,000 logical records per side, <=500 columns and <=1,000,000 UTF-16 code units per cell. At least one data record per side, unique nonempty headers. Exact reference comparison after Python-compatible whitespace strip; case preserved, leading zeros preserved, reference controls rejected. Logical record numbers include the header as 1; multiline quoted cells do not increase logical record count.

Amounts: optional sign, 1–18 integer digits, zero to six decimal places based on selected scale. No grouping/currency symbols/exponents; do not round. Dates must be real Gregorian YYYY-MM-DD. Date tolerance is 0–366 days. Duplicates are never automatically matched or discarded. Compare distinct sources: the browser cannot verify that two independent files represent different real accounts or transactions. Very large datasets may temporarily occupy the UI thread; desktop browsers with available memory are preferable.

No XLSX, bank access, fuzzy matching, split-payment matching, automatic record modification, accounting verification, or financial advice. This is a comparison tool requiring business review.

## Verification

- Node 18+ and Python 3.9+ for independent tests: `node --test tests/core.test.cjs`. Included Python oracle `tests/oracle/ledger_lens.py` is the synchronized CLI from Ledger Lens v1.0.1. Override with env var LEDGER_CLI to compare a different authorized copy.
- `node tests/benchmark.cjs` uses only synthetic records, and reports measured runtime (not a user-device promise).
- Optional browser integration test: requires already-installed Playwright and Chromium: `node tests/browser.test.cjs` or set CHROMIUM to an existing Chromium binary path. It opens only the local file and synthetic fixture files, creates diagnostic screenshots and temporary test files, and checks that no HTTP(S) requests occur.
- Audit candidate (2027-01-02): 15/15 Node unit/differential tests and actual Chromium 158 browser integration passed across 390/768/1440 widths, including same-file selection and reselecting a changed file. See TEST-RESULTS.md for current verification and explicitly labeled historical runs. Windows/macOS remain unverified.

The browser edition is a no-install interface to the existing Ledger Lens product, not an additional separate product for sales counting.

### Audit safeguard
The browser cannot inspect local file paths. If both selections share the same filename, byte size, modified timestamp and decoded content, Run is disabled. Pick independent exports; if they genuinely are independent but identical, rename one file to distinguish them. This is a conservative identity heuristic, not filesystem identity verification.
