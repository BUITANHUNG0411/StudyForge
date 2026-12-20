# StudyForge

StudyForge là ứng dụng desktop cục bộ giúp biến bài học (Markdown, kèm mã nguồn và ảnh SVG/PNG/JPEG nếu có) thành tài liệu học tập rõ ràng, giữ nguyên nội dung quan trọng và phân biệt phần do AI tạo.

Ứng dụng mới nằm trong `ui/` (React + TypeScript + Tailwind + shadcn/ui + Motion chạy trong vỏ Tauri v2) và dùng bộ máy Python trong kho mã này. Màn hình chạy xử lý hiện có thể:

- Chọn hoặc kéo thả một tệp Markdown.
- Chọn CLI AI đã cài đặt, đăng nhập trên máy bạn và chọn mô hình của CLI đó.
- Bắt đầu, theo dõi tiến trình trực tiếp (giai đoạn, từng bước, thời gian), hủy giữa chừng và xem lỗi đầu tiên rõ ràng.
- Xem trạng thái hoàn tất với số khối và số cảnh đã tạo.
- Dùng giao diện sáng/tối; ngôn ngữ giao diện theo hệ thống (tiếng Việt mặc định); font Noto Sans được đóng gói để hiển thị tiếng Việt đúng.

Ảnh chụp từng trạng thái màn hình chạy (sáng và tối) nằm trong `docs/screenshots/run-screen/`. Màn hình đọc bài học và trình xem cảnh isometric là bước tiếp theo; ứng dụng chưa có bản đóng gói cài đặt.

Chạy thử từ mã nguồn (cần Python 3.11+, `.venv` của kho mã, Node 22/npm, Rust/Tauri và WebKitGTK — xem `docs/DEVELOPMENT.md`):

```sh
cd ui
npm ci
npm run tauri dev
```

Ứng dụng cũ được lưu tại git tag **`qt-final`**.

Một số nguyên tắc của bộ máy xử lý:

- Bộ máy có thể tạo dữ liệu minh họa từng bước khi bài gốc mô tả rõ một quy trình hoặc cấu trúc; nội dung bài học vẫn đầy đủ khi không có minh họa.
- Hình ảnh có sẵn trong bài học được giữ lại; sơ đồ chỉ được mô tả bằng lời sẽ được biểu diễn bằng chú thích, không tự vẽ lại.
- Hình minh họa không hợp lệ được thay bằng chú thích và cảnh báo để bài học vẫn tiếp tục xử lý.
- Tiêu đề cha bị AI bỏ sót được khôi phục từ bài gốc, giữ đúng thứ tự và kèm cảnh báo.
- Mỗi lần chạy chỉ gửi một yêu cầu tới CLI AI do bạn chọn; không tự động thử lại, không chuyển sang CLI hay mô hình khác, không có AI ẩn.
- Bộ máy xử lý dùng hợp đồng dữ liệu có phiên bản; dữ liệu bài học cũ vẫn đọc được. Môi trường Python cần thêm gói `jsonschema` trong `requirements.txt`.

Được cấp phép theo [giấy phép MIT](LICENSE).
