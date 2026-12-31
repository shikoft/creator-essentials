# Ledger Lens — đối soát CSV ngoại tuyến

**Tìm chính xác phần chênh lệch nằm ở đâu; không ghép bừa những dòng trùng.**

1. Giải nén ZIP, cài Python 3.9+ nếu chưa có, mở Terminal/PowerShell tại thư mục.
2. Chạy thử: `python ledger_lens.py examples/book.csv examples/bank.csv`
3. File mẫu cố ý chứa lỗi. Mã thoát 1 là cần kiểm tra, không phải chương trình chạy hỏng.
4. Thay hai file mẫu bằng CSV xuất từ sổ bán hàng và báo cáo thanh toán, dùng chung mã giao dịch. Ba tên cột mặc định là reference, amount, date (YYYY-MM-DD).
5. VND không có phần lẻ: thêm `--scale 0`. Nếu tên cột khác: dùng `--left-key`, `--left-amount`, `--left-date` và tương tự cho bên phải.
6. Thêm `--output ket-qua.json` để lưu báo cáo mới (không ghi đè file có sẵn).

Ví dụ mẫu tổng bên trái 725.00, bên phải 550.00. Lệch 175.00 do trùng mã +100, sai tiền +5, thiếu phía phải +90, thiếu phía trái −20. Có một mã sai ngày nhưng không làm lệch tiền. 2 nhóm khớp chính xác.

Số dòng trong báo cáo là số bản ghi CSV (tính tiêu đề là 1), không phải dòng vật lý nếu một ô xuống hàng. Không đưa dữ liệu khách hàng lên mạng. Báo cáo mặc định ẩn mã giao dịch, nhưng số tiền vẫn nhạy cảm.

Công cụ chỉ hỗ trợ dữ liệu đã có khóa giao dịch chung, cùng đơn vị tiền; không tự xoá bản ghi, không tự xác nhận thanh toán và không thay phần mềm kế toán.
