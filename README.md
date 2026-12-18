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

Cách đơn giản nhất hiện nay là cài riêng cho tài khoản người dùng trên Fedora Linux (không cần quyền quản trị).

1. Cài trước các phần mềm cần thiết:
   - Python 3.11 trở lên và PySide6 (thư viện giao diện);
   - bộ TeX có XeLaTeX và latexmk (để dàn trang PDF);
   - font Noto hoặc DejaVu có tiếng Việt, gồm cả font chữ thường và font đơn cách;
   - rsvg-convert hoặc Inkscape (để đổi hình SVG sang PDF);
   - bubblewrap và prlimit (để dàn trang an toàn, tách biệt);
   - OpenCode CLI đã đăng nhập (để gọi AI);
   - hai thư viện Python `markdown-it-py` và `Pillow`.
2. Tải mã nguồn StudyForge về máy và mở thư mục vừa tải.
3. Trong thư mục đó, lần lượt chạy ba lệnh sau để chuẩn bị và cài ứng dụng:

   ```sh
   python3 -m venv --system-site-packages .venv
   .venv/bin/python -m pip install -r requirements.txt
   PYTHON=.venv/bin/python packaging/install-local.sh
   ```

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
