# Bảng Tiến Độ (Progress Board) v1.0.1

[Free live web app](https://shiko-works.luutanloc39s.chatgpt.site/tools/progress-board/) · Vietnamese UI · MIT.
Standalone browser tool in Vietnamese. Open index.html in a modern browser or host the four runtime files together. No runtime dependencies, user accounts, server API or uploads. The live version has site navigation; this is the standalone edition.

- Task list, Gantt 30-day viewport and daily planned team headcount follow the selected filters. Summary counts cover all tasks.
- Duration is inclusive calendar days (weekends included). Tasks with 100% completion are done; otherwise the day after the finish date is overdue. Planned headcount sums overlapping assignments, not unique people. Missing headcount marked *.
- Date range 1900-01-01 to 2099-12-31; duration 1–365 days; actual 0–100 integer percent; optional headcount 0–999; max 500 tasks. CSV 2 MB; malformed UTF-8 is refused. CSV headers exactly id,name,start,duration,team,actual,people. Unique IDs, UTF-8 RFC 4180-style quoting, optional BOM. CSV import replaces after validation and confirmation; exports escape formula-prefixed text to reduce spreadsheet injection risk while preserving own roundtrip.
- Local browser data only, no real-time collaboration. Export CSV as backup or share copies. Storage failure is visibly flagged and stale saves detected after another tab changes the same local storage are refused; reload before continuing. This is not an atomic multi-tab collaboration system.
- Tests: `node test-core.cjs` (Node.js 18+). Optional browser test: install Playwright and its Chromium in the test environment, then `node test-browser.cjs`. Set `CHROMIUM_PATH` to an installed Chromium executable if needed. The browser test uses only synthetic data and verifies desktop and narrow viewports, edit/reload, filtering, add/delete, CSV export/import and no network requests to servers.

The 1.0.1 Gantt uses one repeating track per task instead of 30 empty grid cells. Search rendering is debounced; concurrent import clicks are guarded while a file is read.

This tool is a planning aid, not engineering certification, workforce availability confirmation, or real-time collaboration.

Feedback: open a GitHub issue with a small synthetic fixture, not confidential project data.

Current verification: [TEST-RESULTS.md](TEST-RESULTS.md).
