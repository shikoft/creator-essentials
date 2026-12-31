# Preview quality gate
Run against the actual generated index (not a mockup). No live data or network upload.

1. Open a private preview; page loads without JavaScript/CSP errors. Initial run button disabled. Keyboard Tab reaches a visible focus indicator and every input. Activate demo with keyboard (Enter).
2. Expect banner "Dữ liệu mẫu · Có nhóm cần kiểm tra"; A=725,00, B=550,00, A−B=175,00; 5 reviews out of 7 groups total. Contributions: ambiguous duplicate +100,00; only A +90,00; amount +5,00; only B −20,00; date 0,00; matched 0,00.
3. Filter "Mã trùng — cần xem (1)": one row, A records 6, 7; B record 5. Open details: no unique day difference; raw reference hidden by default. Filter "Tất cả": seven groups. Download report and compare parsed JSON to examples/report.json.
4. Use real local synthetic file inputs: change A delimiter to semicolon, choose file with `Mã;Tiền;Ngày`, map explicitly. Choose B with default headings; select 0 scale. If A and B amounts 999999999999999999 and 999999999999999998 respectively, expect exact gap 1. Changing parameters should hide stale report. Choosing one real file after demo must clear the other demo input, preventing mixed-data comparison.
5. Invalid decimal precision and non-ISO dates: no partial totals; show meaningful action. Malformed quote and invalid UTF-8: cannot run until fixed. Duplicate two records summing to a unique record on B: zero gap but review status and duplicate group.
6. Optional raw-key report: untrusted keys such as `<img src=x onerror=alert(1)>` should render as literal text in drill-down, not HTML. Default report should not contain that string. There should be no HTTP(S) requests from processing or exporting data.
7. Mobile 390px, tablet 768px, desktop 1440px: no body horizontal scroll; detail table owns its horizontal scroll. Check readable Vietnamese accents, buttons and focus. Reset hides result and disables run.
8. For large sample, 65 review groups should paginate 25/25/15. No 65-row rendering in first page. Full JSON still includes every group.

9. In browser dev tools, load Be Vietnam Pro 400/600/700 with actual Vietnamese text (e.g. “Đối soát – số tiền chính xác – tiếng Việt”) and confirm all three font faces are loaded from embedded data URIs. Heading computed family begins Be Vietnam Pro and letter-spacing is 0px; no Georgia/remote font requests. Check diacritic rendering at each viewport independently.

Only claim checks verified against actual browser. Automated tests/browser.test.cjs implements the same sequence.
