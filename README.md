# PixelHub R8

Hộp đựng dây cho Google Pixel 1 không ốp (143,84 × 69,54 mm). Khay trượt có bốn snap bo tròn, hai lá đàn hồi và bốn đệm đỡ lưng máy. Mái có 15 lá nghiêng 45° với hai đầu phẳng ngang khung.

## In 3D

- [Bản một bàn cho Bambu Lab A1](print/PixelHub-R8-A1.3mf) dùng PETG, đầu phun 0,4 mm, lớp 0,2 mm, 4 vách và tắt support.
- [Bản 3MF chỉ chứa hình học](output/PixelHub-R8.3mf) dùng cho cấu hình máy khác.

Mỗi file gồm Enclosure, Tray và Roof. Đặt đáy hộp và đáy khay xuống bàn, úp mặt mái xuống bàn. Nếu đã có hộp và mái R7, chỉ cần chọn in Tray. Khi lắp, đặt đầu USB-C bên phải. Kiểm tra và làm nhẵn ba via trước khi gắn điện thoại.

Đã kiểm tra hình học và slice. Lực kẹp, khả năng chống trầy và độ khít thực tế còn phụ thuộc bản in.

## Dựng lại trong Autodesk Fusion

Giữ nguyên cấu trúc thư mục khi tải repo. Trong Scripts and Add-Ins, thêm thư mục [fusion/PixelHub](fusion/PixelHub) và chạy add-in PixelHub. Trong Design, chọn Utilities → Add-Ins → PixelHub Build. Lệnh tạo tài liệu mới và xuất F3D, 3MF hình học cùng báo cáo kiểm tra vào thư mục output. Bản A1 được tạo riêng bằng slicer.
