# Quy trình xử lý lỗi xước bề mặt sản phẩm (SOP-QA-01)

## 1. Mục đích
Quy trình này hướng dẫn chi tiết các bước kiểm tra, phát hiện và xử lý lỗi xước bề mặt linh kiện trong quá trình gia công cơ khí.

## 2. Các bước xử lý lỗi xước
- Bước 1: Khi phát hiện sản phẩm bị xước bề mặt (mã lỗi `DEF-SCR-01`), kỹ thuật viên chuyền ngay lập tức dừng băng tải.
- Bước 2: Kiểm tra dao phay và cữ gá trên máy CNC số 2. Nguyên nhân thường do mòn dao hoặc phoi kẹt.
- Bước 3: Lập biên bản rà soát đỏ (`can_kiem_tra = True`) nếu không rõ nguyên nhân.
- Bước 4: Vệ sinh đầu kẹp, thay dao phay mới và chạy thử 5 sản phẩm mẫu kiểm tra lại trước khi cho chạy hàng loạt.

## 3. Quy định kiểm tra ca sản xuất
- Mỗi ca sản xuất (Ca 1, Ca 2, Ca 3) phải kiểm tra tối thiểu 50 sản phẩm ngẫu nhiên và ghi chép đầy đủ vào hệ thống QA offline.
