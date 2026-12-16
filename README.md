# RJTime Pro — Phần Mềm Quản Lý Chấm Công Desktop (Tương Đương Ronald Jack Pro)

**RJTime Pro** là ứng dụng Desktop mã nguồn mở viết bằng **Python + PySide6 (Qt6) + SQLite**, thiết kế theo quy trình nghiệp vụ quen thuộc của **Ronald Jack Pro**, tương thích hoàn toàn với các dòng máy chấm công **Ronald Jack / ZKTeco** (vân tay, thẻ cảm ứng, khuôn mặt) mà **không cần cài SQL Server** hay đăng ký COM `zkemkeeper.dll` 32-bit phức tạp.

## Tính năng chính

1. **Kết nối đa phương thức với máy chấm công Ronald Jack / ZKTeco:**
   - **Mạng LAN (TCP/UDP cổng 4370)** qua `pyzk`: Kiểm tra kết nối, tải dữ liệu chấm công (tự lọc trùng), tải nhân viên từ máy, đẩy nhân viên lên máy, đồng bộ giờ hệ thống, xóa bộ nhớ chấm công trên máy.
   - **ADMS / iClock Push Server nhúng (`/iclock/cdata`)**: Máy chấm công tự đẩy dữ liệu chấm công theo thời gian thực qua HTTP (hỗ trợ đa chi nhánh, tương tự Ronald Jack Pro Online Server v4.0), kèm nút gửi gói ADMS mẫu để kiểm chứng ngay.
   - **Nhập dữ liệu từ USB (`attlog.dat` / `*_attlog.dat` / CSV / TXT)**: Đọc chuẩn định dạng xuất USB của máy Ronald Jack / ZKTeco, tự tạo nhân viên mới nếu chưa có, kèm chức năng tạo file `attlog.dat` mẫu.
   - **Chế độ Giả lập (Simulator)**: Nạp sẵn dữ liệu mẫu doanh nghiệp Việt Nam và 1 máy chấm công giả lập để kiểm thử đầy đủ mọi tính năng ngay lập tức.
2. **Quản lý Công ty, Phòng ban (dạng cây) & Nhân viên:**
   - Thông tin công ty hiển thị trên tiêu đề báo cáo Excel.
   - Cây phòng ban phân cấp + danh sách nhân viên gắn `Enroll ID` (Mã chấm công trên máy), Mã thẻ cảm ứng, Lịch trình làm việc.
3. **Ca làm việc & Lịch trình linh hoạt:**
   - Hỗ trợ **Ca hành chính** (2 lần chấm, tự trừ nghỉ trưa), **Ca gãy** (4 lần chấm sáng/chiều), **Ca đêm qua ngày** (ghép giờ ra sáng hôm sau chính xác).
   - Hỗ trợ **Ân hạn đi trễ / về sớm**, ngưỡng tính **Tăng ca (TC1 ngày thường, TC2 cuối tuần, TC3 ngày lễ)**, và chế độ **Tự động nhận ca gần nhất**.
4. **Dữ liệu chấm công gốc, Quên chấm công, Nghỉ phép & Ngày lễ:**
   - Tra cứu nhật ký chấm gốc theo ngày và nguồn (`LAN`, `ADMS`, `USB`, `MANUAL`, `SIMULATOR`).
   - Khai báo chấm công bổ sung (quên chấm công), đơn nghỉ phép (`P`, `P/2`, `CT`, `KL`, `OM`, `TS`), và danh mục Ngày lễ Việt Nam.
5. **Tính công & Xuất Báo cáo Excel (`.xlsx`) 4 sheet chuẩn Ronald Jack Pro:**
   - `TongHopCong`: Bảng tổng hợp công tháng, giờ làm, đi trễ/về sớm, TC1/TC2/TC3, phép, vắng, thiếu chấm + công thức `=SUM(...)` + khung chữ ký.
   - `BangCongMaTran`: Bảng chấm công ma trận cột ngày `1..31` tô màu trực quan theo ký hiệu (`X`, `X/2`, `P`, `CT`, `L`, `TC2`, `V`, `THIEU`, `CN`).
   - `ChiTietCong`: Chi tiết giờ vào/ra từng ngày của từng nhân viên.
   - `DuLieuTho`: Nhật ký giờ chấm gốc từ thiết bị.
6. **Sao lưu & Khôi phục CSDL SQLite** chỉ với 1 cú nhấp chuột (lưu trong thư mục `data/rjtime_pro.db`).

---

## Cách chạy trên Windows

### Cách 1: Chạy trực tiếp (Nhanh nhất)
1. Cài đặt **Python 3.10+** (khi cài nhớ tích **Add Python to PATH**).
2. Nhấp đúp file **`run_windows.bat`** — script sẽ tự tạo môi trường ảo `.venv`, cài thư viện và mở giao diện phần mềm.

### Cách 2: Đóng gói thành file `.exe` độc lập cho Windows
1. Nhấp đúp file **`build_windows.bat`**.
2. Chờ PyInstaller đóng gói hoàn tất -> chạy file **`dist\RJTimePro\RJTimePro.exe`** (có thể copy cả thư mục `dist\RJTimePro` sang máy tính Windows khác mà không cần cài Python!).

---

## Hướng dẫn kết nối máy chấm công thực tế

- **Kết nối LAN (Port 4370):** Trên máy chấm công vào `Menu -> Thiết lập liên kết -> Ethernet` để xem IP (VD: `192.168.1.201`). Trong phần mềm vào mục **Máy chấm công -> + Thêm máy** chọn chế độ `LAN`, nhập IP và cổng `4370`.
- **Kết nối ADMS (Đẩy tự động):** Bật **ADMS Push Server** (mặc định cổng `8081`) trong mục **Máy chấm công**. Trên máy chấm công vào `Menu -> Thiết lập liên kết -> Cài đặt máy chủ đám mây (ADMS)` nhập IP máy tính và cổng `8081` (nhớ cho phép cổng `8081` qua Windows Firewall).
- **Nhập từ USB:** Xuất file `*_attlog.dat` từ menu `Quản lý USB` trên máy chấm công rồi chọn file tại mục **Nhập dữ liệu từ USB**.
