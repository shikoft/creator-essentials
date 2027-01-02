# Subtitle Timing QA v1.1.1
Công cụ miễn phí cho Codex và CLI kiểm tra thời gian phụ đề SRT và ASS trước khi mux. Yêu cầu Python 3.8+, không pip, không kết nối mạng. Giải nén thư mục nguyên vẹn vào thư mục skills của Codex (ví dụ ~/.agents/skills/subtitle-timing-qa hoặc .agents/skills/subtitle-timing-qa trong project); theo [hướng dẫn hiện hành](https://learn.chatgpt.com/docs/build-skills); gọi $subtitle-timing-qa hoặc chạy trực tiếp các lệnh trong SKILL.md.

CLI nhận các đường dẫn tệp UTF-8 (BOM được hỗ trợ), tối đa 10 MB/tệp. --json dành cho pipeline. --shift-ms chỉ kết hợp --output với đúng một đầu vào; từ chối đường dẫn đã tồn tại và mốc âm/vượt 999:59:59,999. Chỉ dịch đều, không đổi thứ tự hay chỉ số, chuẩn hóa xuống dòng LF và dấu phẩy timestamp. Lỗi 1; I/O/mã hóa/cú pháp lệnh 2; 0 có thể còn cảnh báo. Nếu hệ thống lưu trữ lỗi sau khi bắt đầu ghi, có thể tồn tại tệp đầu ra mới chưa hoàn chỉnh; không tự xóa tệp.

Chỉ kiểm tra nội dung văn bản/timing; không xác minh đồng bộ audio hay đảm bảo chuẩn accessibility. Các ngưỡng 17 ký tự/giây, 3 giây khoảng trống là tham khảo. Bản v1.0.2 cấu hình stdout/stderr UTF-8, kể cả khi tiến trình con được yêu cầu dùng code page cũ. Chạy python tests/smoke.py để kiểm tra 9 nhóm CLI hiện có, 5 nhóm hồi quy mã hóa (đường dẫn, chuyển mốc, lỗi I/O, đối số, JSON) và một hồi quy đoạn phân cách nhiều dòng trống. Bản 1.1.0 cắt dòng trống đầu/cuối theo thời gian tuyến tính, tránh chậm bất thường khi có nhiều dòng trống giữa cue. Linux Python đã chạy, Windows/macOS chưa thử nghiệm. MIT License, không kèm phụ đề bên thứ ba.


## ASS timing audit (v1.1.0)

```bash
python scripts/subtitle_qa.py captions.srt overlays.ass --json
python scripts/subtitle_qa.py events.txt --format ass --gap-ms 3000 --json
python tests/smoke.py
python tests/ass_smoke.py
python tests/independent_smoke.py
```

ASS được chọn tự động theo phần mở rộng .ass (không phân biệt hoa/thường); `--format ass` chọn rõ định dạng. Chỉ kiểm tra, không dịch mốc hoặc ghi tệp ASS. Đọc Format hiện tại trong [Events], hỗ trợ thứ tự trường linh hoạt nếu Text đứng cuối (dấu phẩy trong lời thoại/override tags được giữ đúng). Cú pháp SSA Marked hoặc bố cục trường không hỗ trợ được báo lỗi thay vì đoán.

Báo cáo tách chồng mốc cùng Layer/Style (cảnh báo cần xem lại) với đồng thời khác Style hoặc Layer (thống kê, không kết luận là lỗi). Số liệu đếm cue bắt đầu muộn hơn theo từng nhóm, không đếm mọi cặp; lồng nhau vẫn được phát hiện. Khoảng trống đo theo hợp các khoảng Dialogue hợp lệ. Layer/Style không đại diện tọa độ hiển thị; không kiểm tra tràn chữ, line wrap, kiểu font, safe zone, audio hay va chạm khi render thật. ASS không áp dụng CPS; kiểm tra hình ảnh bằng bộ render và font thực tế sau khi audit. Giữ dữ liệu nguồn tại máy; báo cáo không chứa lời thoại. UTF-8/BOM, giới hạn 10 MB, tối đa 100.000 Dialogue. Nếu vượt giới hạn, báo cáo một phần và trả mã 1.

Kiểm thử phiên bản này trên Linux Python: 30 bài ASS CLI/parser (gồm 50 bộ đối chiếu thuật toán interval ngẫu nhiên xác định) và 15 nhóm hồi quy SRT (14 nhóm cũ + 1 trường hợp hiệu năng). Kiểm tra code page cũ bằng biến môi trường; chưa kiểm tra chạy thực tế trên Windows/macOS.

### English quick reference

Run the complete extracted folder using Python 3.8+ (standard library only). Audit local UTF-8/BOM SRT or ASS files up to 10 MB each. ASS supports dynamic [Events] formats with Layer, Start, End, Style and final Text, up to 100,000 Dialogue records. Same Layer/Style overlaps are review warnings; cross-layer/style concurrency is informational, not proof of a visual collision. ASS mode is read-only: no shifts, CPS estimate, layout, fonts, animation or audio synchronization verification. SRT can shift timestamps into a previously nonexistent output file. Exit 0 can include warnings, 1 means structural errors or incomplete report, 2 means argument/encoding/I/O failure. Reports omit dialogue text; paths and ASS lane identifiers are private metadata.

The Linux release QA includes 30 ASS tests, 15 SRT regression groups (including legacy code page and blank-line performance), plus 14 independent CLI tests covering a real 100,001-event input, byte/timestamp bounds, privacy, format changes, timing categories, output refusal and compatibility. Windows/macOS remain unverified.

## v1.1.1 hardening
SRT also accepts multiple adjacent ASCII space/tab-only separator lines. Embedded NUL is a structural error; it cannot be written through a shift. Maximum SRT cue count is 100,000; beyond this a partial report is marked and returns exit 1, without creating output. At most 10,000 individual SRT issue details are retained (structural errors preferred over warnings; the cue-limit diagnostic is always retained). Exact issue totals for inspected cues remain available, and the JSON field issues_omitted records the number of omitted details. Text reports disclose omitted details. Audit-only mode avoids building shifted output and CLI emits each input report without retaining all reports in memory. See tests/audit_regression.py for synthetic regressions.

Markup CPS estimation strips the same whitespace-delimited b/i/u/font tags as earlier versions using a linear scan. Unterminated markup is counted literally rather than silently discarded. This still is not a subtitle renderer.

## Installed version

Run `python scripts/subtitle_qa.py --version` from this skill folder.

## Patch release changes

Bound SRT cue and retained-issue counts, keep issue counts exact, tighten Unicode/NUL and physical line handling, and preserve SRT/ASS report compatibility.

Current verification: [TEST-RESULTS.md](TEST-RESULTS.md).
