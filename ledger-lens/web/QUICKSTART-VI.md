# Ledger Lens Web — không cần cài Python

1. Giải nén ZIP và mở **index.html** bằng Chrome/Edge/Firefox hoặc trình duyệt hiện đại.
2. Bấm **Chạy dữ liệu mẫu** để dùng thử: tổng A 725,00; B 550,00; lệch 175,00; 5/7 nhóm cần xem lại.
3. Chọn CSV của bạn ở Bảng A và B, cùng mã giao dịch và đơn vị tiền. Bảng A là gốc, bảng B là đối chiếu.
4. Chọn từng dấu phân tách cột rồi ánh xạ 3 cột: mã giao dịch, số tiền, ngày YYYY-MM-DD.
5. Nếu so sánh VND nguyên đồng: chọn 0 chữ số thập phân. Tiền ngoại tệ có phần lẻ thường chọn 2. Cấu hình lệch ngày 0–366 nếu thích hợp.
6. Bấm **Đối soát ngay**. Kiểm tra phần chênh lệch theo nguyên nhân, chọn bộ lọc và mở từng nhóm để thấy số bản ghi cần xem ở file gốc.
7. Bấm **Tải báo cáo JSON** nếu muốn lưu kết quả đầy đủ. Mặc định báo cáo không chứa mã giao dịch nhưng vẫn có số tiền; hãy giữ riêng tư.

Công cụ không tải dữ liệu lên mạng, không sửa CSV gốc và không tự ghép mã trùng. Nếu kết quả báo 0 chênh lệch nhưng vẫn có nhóm cần kiểm tra, chưa thể kết luận sổ đã đúng. Không hỗ trợ XLSX, chuyển đổi tiền tệ hoặc ghép giao dịch không có mã chung.
