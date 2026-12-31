# Import Gate — kiểm tra dữ liệu trước khi nhập CSV

**Tìm dòng sai kiểu, trùng mã, hoặc có dấu hiệu công thức nguy hiểm trước khi tải dữ liệu lên CRM/phần mềm quản lý.**

1. Giải nén ZIP, mở Terminal/PowerShell trong thư mục, dùng Python 3.9+.
2. Chạy mẫu: `python import_gate.py examples/incoming.csv examples/schema.json --existing-keys examples/existing.csv`
3. Mẫu có 7 dòng: 2 dòng qua các kiểm tra, 5 dòng cần xem lại; mã thoát 1 là cần xử lý dữ liệu, không phải lỗi chương trình.
4. Sửa bản sao `examples/schema.json`: mỗi trường ghi type (text, integer, decimal, date, email, boolean, enum), required và giới hạn tương ứng. unique_key là danh sách cột text bắt buộc dùng để nhận diện khách hàng/mã hàng; giữ số 0 đầu.
5. Nếu cần tránh nhập trùng mã đang có, xuất CSV chỉ gồm các cột khóa và dùng `--existing-keys`. Công cụ mặc định coi đây là nhập bản ghi mới, không tự quyết định cập nhật.
6. Thêm `--output ket-qua.json` nếu muốn lưu. Đọc quarantine_record_numbers để xác định các dòng cần sửa.

Không gửi CSV ra mạng, không ghi đè file và không tự xoá dữ liệu. Báo cáo JSON mặc định không chứa giá trị ô dữ liệu, chỉ tên cột, số bản ghi, mã lỗi. Số bản ghi tính cả tiêu đề là 1, không phải số dòng vật lý trong ô có xuống hàng.

Đây là kiểm tra theo quy tắc do bạn cấu hình, không phải xác nhận hệ thống CRM sẽ chấp nhận mọi dòng. Hãy kiểm tra quy định riêng và bản xuất mã hiện tại của hệ thống đích.
