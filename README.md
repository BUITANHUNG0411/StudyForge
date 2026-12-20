# StudyForge

StudyForge là ứng dụng desktop cục bộ giúp biến bài học (Markdown, kèm mã nguồn và ảnh SVG/PNG/JPEG nếu có) thành tài liệu học tập rõ ràng, giữ nguyên nội dung quan trọng và phân biệt phần do AI tạo.

Ứng dụng mới nằm trong `ui/` (React + TypeScript + Tailwind + shadcn/ui + Motion chạy trong vỏ Tauri v2) và dùng bộ máy Python trong kho mã này. Ứng dụng hiện có thể:

- Chọn hoặc kéo thả một tệp Markdown.
- Chọn CLI AI đã cài đặt, đăng nhập trên máy bạn và chọn mô hình của CLI đó; ứng dụng mặc định chọn CLI và mô hình đã cấu hình sẵn, chỉ liệt kê mô hình từ các nhà cung cấp bạn đã đăng nhập (mặc định trước), có tùy chọn “Hiện tất cả mô hình” kèm ô lọc theo tên và cảnh báo xác nhận trước khi chạy mô hình thuộc nhà cung cấp chưa đăng nhập.
- Tự động chia bài học dài thành các phần theo chương (cấu hình giới hạn kích thước trong `config.toml`), gửi mỗi phần trong một yêu cầu mới tới CLI/mô hình bạn đã chọn (có thể chạy song song tối đa `max_parallel_generate` phần), rồi ghép các phần đã kiểm tra theo đúng thứ tự nguồn và đánh lại mã định danh cố định.
- Bắt đầu, theo dõi tiến trình trực tiếp (giai đoạn, từng bước, thời gian, số phần đã xong/đang chạy/lỗi kèm thời gian từng phần, số ký tự/token đã nhận do CLI báo trong lúc gọi mô hình), hủy giữa chừng và xem lỗi đầu tiên rõ ràng; mỗi phần có giới hạn thời gian tối đa riêng (`stage2_part_timeout_s`) thay vì bộ đếm “không có đầu ra” vì OpenCode có thể im lặng cho tới khi mô hình trả lời xong; cảnh báo và lý do chọn hồ sơ môn học hiển thị bằng ngôn ngữ giao diện.
- Nếu một phần lỗi kiểm tra hoặc hết giờ, ứng dụng chỉ thử lại đúng phần đó một lần với lỗi kiểm tra làm phản hồi; nếu vẫn lỗi, phần đó được thay bằng chỗ trống được đánh dấu rõ (tiêu đề mục và nguyên nhân đầu tiên), các phần còn lại được giữ nguyên, lần chạy đánh dấu “Hoàn tất nhưng có lỗi”, và trình đọc cho phép chạy lại chỉ các phần lỗi. Lỗi bảo mật hoặc dữ liệu đầu vào không hợp lệ vẫn dừng lần chạy; không tự động thử lại hay chuyển sang CLI/mô hình khác.
- Xem trạng thái hoàn tất với số khối và số cảnh đã tạo, mở bài học vừa xong, chạy lại đúng bài học đó, hoặc mở lịch sử các lần chạy đã lưu để xem lại kết quả và xóa từng lần chạy sau khi xác nhận (chỉ xóa trong thư mục dữ liệu của ứng dụng).
- Mở nhanh bài học gần đây đã chọn qua hộp thoại hoặc kéo thả; ứng dụng nhớ CLI và mô hình bạn chọn gần nhất cho lần sau.
- Đọc bài học với mục lục theo tiêu đề và làm nổi mục đang xem, hiển thị đủ loại khối (lý thuyết, ghi chú/tóm tắt, mã có tô sáng cú pháp cục bộ, terminal, bảng, hình minh họa nhúng), trình xem cảnh isometric từng bước (nút Trước/Tiếp, phím mũi tên, chú thích từng bước và văn bản thay thế), liên kết an toàn và đánh dấu nội dung do AI tạo theo ngôn ngữ của bài học.
- Dùng giao diện sáng/tối; đặt ngôn ngữ giao diện theo hệ thống (tiếng Việt mặc định), tiếng Việt hoặc tiếng Anh và ghi nhớ lựa chọn cho từng người dùng; font Noto Sans được đóng gói để hiển thị tiếng Việt đúng.

Ảnh chụp màn hình chạy, lịch sử chạy và hộp xác nhận xóa (sáng và tối) nằm trong `docs/screenshots/run-screen/` và `docs/screenshots/history/`; ảnh chụp màn hình đọc và từng bước của ba bài mẫu (sáng và tối) nằm trong `docs/screenshots/reader/` và `docs/screenshots/scenes/`; ảnh chụp ứng dụng đã đóng gói (AppImage) nằm trong `docs/screenshots/installed/` và các lần chạy thật nằm trong `docs/screenshots/live/`.

![Màn hình chạy](docs/screenshots/run-screen/light-idle.png)
![Lịch sử chạy](docs/screenshots/history/light-history.png)
![Trình đọc bài học](docs/screenshots/reader/light-vi-gpio.png)

## Cài đặt trên Fedora

**Yêu cầu bắt buộc:** máy cần có một CLI AI được hỗ trợ đã cài đặt và đăng nhập sẵn. Hiện tại ứng dụng hỗ trợ **OpenCode**; hãy cài OpenCode và đăng nhập bằng `opencode auth login` trước khi dùng. StudyForge không lưu khóa API hay mật khẩu của CLI; nếu chưa tìm thấy CLI đã đăng nhập, ứng dụng hiện thông báo rõ ràng ngay lần mở đầu tiên. Bạn chọn CLI và mô hình trong ứng dụng trước khi bắt đầu.

Ứng dụng có hai gói cài đặt Linux (phiên bản 0.3.0), không cần cài Python hay Node:

- **Gói RPM cho Fedora** (`StudyForge-0.3.0-1.x86_64.rpm`). Cài bằng dòng lệnh (cần quyền quản trị):

  ```sh
  sudo dnf install ./StudyForge-0.3.0-1.x86_64.rpm
  ```

  Sau đó mở **StudyForge** từ menu ứng dụng hoặc chạy lệnh `studyforge`. Gói đã kèm sẵn bộ xử lý Python (sidecar) và cần WebKitGTK 4.1/GTK 3 của Fedora.

- **AppImage** (`StudyForge_0.3.0_amd64.AppImage`), không cần quyền quản trị và đã đóng gói sẵn các thư viện cần thiết:

  ```sh
  chmod +x StudyForge_0.3.0_amd64.AppImage
  ./StudyForge_0.3.0_amd64.AppImage
  ```

  Nếu máy chưa có FUSE2, chạy `./StudyForge_0.3.0_amd64.AppImage --appimage-extract-and-run`.

- **Cài đặt cục bộ không cần sudo từ mã nguồn** (dùng AppImage khớp HEAD, thêm mục menu StudyForge và lệnh `studyforge`):

  ```sh
  packaging/install-local.sh
  ```

  Script dựng AppImage hiện tại (hoặc dùng lại bản đã khớp HEAD), chép vào `~/.local/opt/studyforge/` và chỉ giữ bản mới nhất cùng một bản trước để khôi phục, tạo mục menu `~/.local/share/applications/studyforge.desktop` với biểu tượng ứng dụng và đường dẫn tuyệt đối tới AppImage, liên kết `~/.local/bin/studyforge`, làm mới bộ nhớ đệm menu KDE rồi in phiên bản và commit đã cài. Chạy lại nhiều lần cho cùng kết quả. Gỡ đúng những gì script tạo bằng `packaging/uninstall-local.sh`. Sau mỗi thay đổi người dùng thấy được hoặc thay đổi đóng gói/phụ thuộc, tác vụ autonomous phải chạy `packaging/install-local.sh` trước báo cáo cuối và nêu rõ phiên bản cùng commit đã cài.

Khi mở ứng dụng: chọn hoặc kéo thả tệp `.md` (hoặc bấm **Chọn tệp bài học…** để mở hộp thoại tệp gốc), chọn CLI/mô hình rồi bấm **Bắt đầu xử lý**. Kết quả được lưu trong thư mục dữ liệu người dùng (`~/.local/share/local.studyforge.app/out/`).

Chạy thử từ mã nguồn (dành cho người phát triển; cần Python 3.11+, `.venv` của kho mã, Node 22/npm, Rust/Tauri và WebKitGTK — xem `docs/DEVELOPMENT.md`):

```sh
cd ui
npm ci
npm run tauri dev
```

Dựng gói cài đặt từ mã nguồn: cài phụ thuộc dựng Python bằng `.venv/bin/python -m pip install -r requirements-build.txt`, rồi chạy `cd ui && npx tauri build`; gói nằm trong `ui/src-tauri/target/release/bundle/`.

Ứng dụng cũ được lưu tại git tag **`qt-final`**.

Một số nguyên tắc của bộ máy xử lý:

- Bộ máy có thể tạo dữ liệu minh họa từng bước khi bài gốc mô tả rõ một quy trình hoặc cấu trúc; nội dung bài học vẫn đầy đủ khi không có minh họa.
- Hình ảnh có sẵn trong bài học được giữ lại; sơ đồ chỉ được mô tả bằng lời sẽ được biểu diễn bằng chú thích, không tự vẽ lại.
- Hình minh họa không hợp lệ được thay bằng chú thích và cảnh báo để bài học vẫn tiếp tục xử lý.
- Tiêu đề cha bị AI bỏ sót được khôi phục từ bài gốc, giữ đúng thứ tự và kèm cảnh báo.
- Mỗi phần của bài học được gửi thành một yêu cầu mới tới đúng CLI/mô hình bạn chọn; chỉ phần lỗi kiểm tra hoặc hết giờ được thử lại một lần với cùng CLI/mô hình, không chuyển sang CLI hay mô hình khác, không có AI ẩn.
- Bộ máy xử lý dùng hợp đồng dữ liệu có phiên bản; dữ liệu bài học cũ vẫn đọc được. Môi trường Python cần thêm gói `jsonschema` trong `requirements.txt`.

Ứng dụng được phát hành theo [giấy phép MIT](LICENSE).
