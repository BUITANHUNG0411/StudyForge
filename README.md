# StudyForge

StudyForge biến bài học Markdown thành giáo trình PDF in được, có mục lục bấm được — dành cho học viên và người tự học muốn ôn tập trên giấy hoặc trên máy.

## Ảnh chụp màn hình

| Trang chủ (giao diện sáng) | Đang rèn (giao diện tối) |
|---|---|
| ![Trang chủ StudyForge](docs/screenshots/main-view/home-light-v3.png) | ![Đang rèn bài học](docs/screenshots/run-view/run-generate-dark-v2.png) |
| *Chọn bài học hoặc kéo thả tệp vào trang chủ.* | *Bít báo từng bước khi bài học đang được rèn.* |

| Đọc PDF (giao diện sáng) | Đọc PDF (giao diện tối) |
|---|---|
| ![Đọc giáo trình PDF](docs/screenshots/main-view/read-light-v3.png) | ![Đọc giáo trình PDF nền tối](docs/screenshots/run-view/read-status-dark-v2.png) |
| *Giáo trình mở ngay trong ứng dụng, có mục lục bên trái.* | *Chuyển sáng/tối dễ dàng, giữ nguyên trang đang đọc.* |

## Điểm nổi bật

- Biến bài học Markdown thành giáo trình PDF có bìa, mục lục bấm được và dàn trang gọn gàng để đọc hoặc in.
- Giữ nguyên nội dung gốc: mã nguồn và lệnh trong bài được chép đúng nguyên văn.
- Phần do AI viết được ghi rõ bằng nhãn “Do AI tạo, chưa kiểm chứng”.
- Tiết kiệm và minh bạch: mỗi lần rèn chỉ gửi đúng một yêu cầu tới AI, không tự động thử lại hay đổi sang mô hình khác.
- Bít đồng hành từng bước: cho biết đang đọc bài, viết nội dung, kiểm tra hay dàn trang.
- Có giao diện sáng và tối, tự lưu trang đang đọc cùng lịch sử những bài đã rèn.

## Cài đặt

1. Tải tệp cài đặt `.rpm` của StudyForge từ trang phát hành (hoặc dựng gói từ mã nguồn bằng `packaging/build_rpm.sh`; gói nằm trong `build/rpm/RPMS/noarch/`).
2. Mở cửa sổ dòng lệnh tại thư mục chứa tệp RPM và cài bằng một lệnh:

   ```sh
   sudo dnf install ./studyforge-0.1.0-1.fc45.noarch.rpm
   ```

   Lệnh này tự cài mọi thành phần cần thiết (bộ TeX, font tiếng Việt, thư viện giao diện và công cụ dàn trang). Cần khoảng 3 GiB dung lượng đĩa trống; phần tải về khoảng 1 GiB.
3. Cài và đăng nhập OpenCode CLI theo [trang cài đặt chính thức của OpenCode](https://opencode.ai/docs/) (OpenCode không có trong kho Fedora nên được cài riêng).
4. Mở StudyForge từ menu ứng dụng.

## Cách dùng

1. Ở trang chủ, chọn tệp bài học `.md` (hoặc cả thư mục bài học), hoặc kéo thả vào khung giữa màn hình.
2. Kiểm tra tên bài ở thanh trên rồi bấm **Rèn**.
3. Theo dõi Bít báo từng bước; khi xong, PDF tự mở trong màn hình Đọc. Bạn có thể bấm mục lục để nhảy trang, đổi trang, phóng to hoặc thu nhỏ.
4. Lần sau, mở lại bài đã rèn trong **Gần đây**, **Thư viện** hoặc **Đang đọc**.

## Giới hạn hiện tại

- Hiện chỉ nhận bài học viết bằng Markdown (`.md`) và các tệp đi kèm trong thư mục bài học; chưa nhận PDF, Word hay trang web.
- Môn lập trình được hỗ trợ trước; các môn khác sẽ bổ sung sau.
- Cần cài và đăng nhập OpenCode; mỗi lần rèn dùng một yêu cầu AI và không tự động thử lại khi gặp lỗi.
- Chỉ chạy trên Fedora KDE Wayland/Linux; bài quá dài có thể dừng trước khi rèn.

Dành cho nhà phát triển: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)
