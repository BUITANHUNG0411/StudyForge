# StudyForge

StudyForge biến bài học Markdown thành giáo trình PDF in được, có mục lục bấm được — dành cho học viên và người tự học muốn ôn tập trên giấy hoặc trên máy.

## Ảnh chụp màn hình

| Trang chủ (giao diện sáng) | Đang rèn (giao diện tối) |
|---|---|
| ![Trang chủ StudyForge](docs/screenshots/main-view/home-light-v3.png) | ![Đang rèn bài học](docs/screenshots/run-view/run-generate-dark-v2.png) |
| *Chọn bài học hoặc kéo thả tệp vào trang chủ.* | *Bít báo từng bước khi bài học đang được rèn.* |

| Đọc PDF kèm bảng Chất lượng (giao diện sáng) | Đọc PDF kèm bảng Chất lượng (giao diện tối) |
|---|---|
| ![Đọc giáo trình PDF với bảng Chất lượng](docs/screenshots/quality/vi-gpio-light-v2.png) | ![Đọc giáo trình PDF nền tối với bảng Chất lượng](docs/screenshots/quality/vi-gpio-dark-v2.png) |
| *Bảng Chất lượng tách rõ các điểm “Cần chú ý” và mục “Thông tin” gọn nhẹ; nút nhảy tới phần AI giúp kiểm chứng nhanh.* | *Chuyển sáng/tối dễ dàng, chất lượng tài liệu luôn hiển thị bên phải.* |

## Điểm nổi bật

- Biến bài học Markdown thành giáo trình PDF có bìa, mục lục bấm được và dàn trang gọn gàng để đọc hoặc in.
- Giữ nguyên nội dung gốc: mã nguồn và lệnh trong bài được chép đúng nguyên văn. Đoạn ngắn nhiều đường dẫn hay lệnh kỹ thuật không bị chặn nhầm ngôn ngữ, còn đoạn văn bị dịch sang tiếng khác vẫn bị chặn; liên kết tra cứu hiện rõ địa chỉ web để đọc trên bản in.
- Phần do AI viết được ghi rõ bằng nhãn “Do AI tạo, chưa kiểm chứng”; bảng **Chất lượng** trong màn hình Đọc cho biết ngay tài liệu có bao nhiêu phần AI viết, mục lục có khớp tiêu đề bài học không. Mục **Cần chú ý** chỉ đếm những vấn đề thật cần xem (tệp nguồn thiếu, hình đang hiện khung chú thích, lỗi LaTeX, mục lục lệch, câu dẫn chưa đúng) và giải thích bằng tiếng Việt dễ hiểu; mục **Thông tin** gọn màu nhạt dành cho hành vi bình thường như bỏ qua tóm tắt chương ngắn hay tỉ lệ văn bản chỉ để tham khảo. Nút nhảy thẳng tới trang AI viết tiếp theo giúp bạn kiểm chứng nhanh.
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
3. Theo dõi Bít báo từng bước; khi xong, PDF tự mở trong màn hình Đọc. Bảng **Chất lượng** bên phải cho biết số trang, mục lục có khớp tiêu đề bài học không, số lỗi LaTeX và số phần AI viết. Mục **Cần chú ý** chỉ đếm các vấn đề thật cần xem (tệp nguồn thiếu, hình đang hiện khung chú thích, lỗi LaTeX, mục lục lệch, câu dẫn chưa đúng) — bấm mũi tên để xem giải thích dễ hiểu, không hiện mã kỹ thuật. Mục **Thông tin** màu nhạt, đóng sẵn, ghi các hành vi bình thường như “Không tạo tóm tắt cho 6 chương ngắn” và tỉ lệ văn bản (chỉ để tham khảo). Nếu có phần do AI viết, bấm **Nhảy tới phần AI viết tiếp theo** để chuyển tới trang tiếp theo có nhãn AI (vòng lại từ đầu khi hết); nếu không có, nút sẽ mờ kèm lời nhắc. Bạn cũng có thể bấm mục lục để nhảy trang, đổi trang, phóng to hoặc thu nhỏ.
4. Lần sau, mở lại bài đã rèn trong **Gần đây**, **Thư viện** hoặc **Đang đọc**.

## Khi lần rèn gặp lỗi kiểm tra

Nếu lần rèn dừng ở bước kiểm tra nội dung và phản hồi AI đã được lưu, bấm **Kiểm tra lại (không tốn lượt AI)** để kiểm tra và dàn trang lại chính phản hồi đó mà không gửi thêm yêu cầu AI; nút này cũng có trên các lần chạy lỗi trong **Gần đây**. Nếu bài học nguồn đã thay đổi, StudyForge sẽ báo cần viết lại; với lần chạy cũ chưa lưu mã kiểm tra nguồn, ứng dụng chỉ cho kiểm tra lại khi tệp bài học gốc còn tồn tại và ghi rõ là chưa xác minh được nguồn chưa đổi. Nút **Viết lại bằng AI (1 lượt)** luôn gửi một yêu cầu AI mới.

## Xóa bài cũ

Trong mục **Gần đây** ở trang chủ, mỗi tài liệu có nút **Xóa**. Bạn có thể chọn xóa chỉ lần chạy đó hoặc xóa cả bài (tất cả các lần chạy); hộp thoại sẽ nói rõ tên bài và số lần chạy trước khi bạn bấm **Chuyển vào Thùng rác**. Mọi thứ được chuyển vào Thùng rác của hệ thống chứ không bị xóa vĩnh viễn, nên bạn vẫn có thể mở Thùng rác để khôi phục nếu cần. Không thể xóa khi bài đang được rèn.

## Giới hạn hiện tại

- Hiện chỉ nhận bài học viết bằng Markdown (`.md`) và các tệp đi kèm trong thư mục bài học; chưa nhận PDF, Word hay trang web.
- Môn lập trình được hỗ trợ trước; các môn khác sẽ bổ sung sau.
- Cần cài và đăng nhập OpenCode; mỗi lần rèn dùng một yêu cầu AI và không tự động thử lại khi gặp lỗi.
- Chỉ chạy trên Fedora KDE Wayland/Linux; bài quá dài có thể dừng trước khi rèn.

Dành cho nhà phát triển: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)
