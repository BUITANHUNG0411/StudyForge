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

| Rèn nhiều bài cùng lúc | Chọn bài trong thư mục |
|---|---|
| ![Ba bài đang được rèn với danh sách công việc](docs/screenshots/batch/run-3-jobs-light.png) | ![Danh sách chọn bài trong thư mục](docs/screenshots/batch/folder-checklist-dark.png) |
| *Mỗi bài là một thẻ riêng: trạng thái, bước đang làm và thời gian; bấm vào thẻ để xem chi tiết.* | *Chọn thư mục có nhiều bài, bỏ dấu những bài không muốn rèn rồi bấm nút bắt đầu.* |

## Điểm nổi bật

- Biến bài học Markdown thành giáo trình PDF có bìa, mục lục bấm được và dàn trang gọn gàng để đọc hoặc in.
- Giữ nguyên nội dung gốc: mã nguồn và lệnh trong bài được chép đúng nguyên văn. Đoạn ngắn nhiều đường dẫn hay lệnh kỹ thuật không bị chặn nhầm ngôn ngữ, còn đoạn văn bị dịch sang tiếng khác vẫn bị chặn; liên kết tra cứu hiện rõ địa chỉ web để đọc trên bản in.
- Phần do AI viết được ghi rõ bằng nhãn “Do AI tạo, chưa kiểm chứng”; bảng **Chất lượng** trong màn hình Đọc cho biết ngay tài liệu có bao nhiêu phần AI viết, mục lục có khớp tiêu đề bài học không. Mục **Cần chú ý** chỉ đếm những vấn đề thật cần xem (tệp nguồn thiếu, hình đang hiện khung chú thích, lỗi LaTeX, mục lục lệch, câu dẫn chưa đúng) và giải thích bằng tiếng Việt dễ hiểu; mục **Thông tin** gọn màu nhạt dành cho hành vi bình thường như bỏ qua tóm tắt chương ngắn hay tỉ lệ văn bản chỉ để tham khảo. Nút nhảy thẳng tới trang AI viết tiếp theo giúp bạn kiểm chứng nhanh.
- Rèn nhiều bài cùng lúc: chọn nhiều tệp `.md` trong hộp thoại, kéo thả nhiều tệp vào cửa sổ, hoặc chọn một thư mục có nhiều bài để xem danh sách kiểm tra rồi bỏ chọn những bài không muốn rèn. Các bài chạy độc lập; một bài lỗi hay bị huỷ không ảnh hưởng đến các bài khác. Khi xong tất cả, màn hình Rèn hiện bảng tóm tắt có nút mở từng PDF và nút kiểm tra lại/viết lại cho từng bài lỗi (không tự mở PDF).
- Tiết kiệm và minh bạch: mỗi bài vẫn gửi đúng một yêu cầu tới AI (kiểm tra lại không tốn yêu cầu AI), không tự động thử lại hay đổi sang mô hình khác.
- Bít đồng hành từng bước: cho biết đang đọc bài, viết nội dung, kiểm tra hay dàn trang; khi rèn nhiều bài, Bít phản ánh trạng thái chung (đang viết nếu còn bài chạy, lỗi chỉ khi tất cả đã xong và có bài lỗi).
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

1. Ở trang chủ, chọn một hoặc nhiều tệp bài học `.md`, kéo thả nhiều tệp vào khung giữa màn hình, hoặc bấm **Chọn thư mục…**. Với thư mục có nhiều bài, StudyForge hiện danh sách các bài tìm thấy (tên bài và đường dẫn), mặc định chọn tất cả; bỏ dấu bài không muốn rèn rồi bấm **Rèn các bài đã chọn**. Thư mục chỉ có một bài vẫn hoạt động như trước.
Trong lúc đang rèn, bạn vẫn có thể bấm **Chọn bài…**, **Chọn thư mục…**, kéo thả hoặc nhấn `Ctrl+O` để xếp thêm bài vào cuối hàng đợi (bài đã có trong hàng đợi sẽ được bỏ qua kèm thông báo), mà không làm gián đoạn các bài đang chạy.
2. Kiểm tra tên bài ở thanh trên rồi bấm **Rèn**. Mỗi bài dùng đúng một yêu cầu AI riêng. StudyForge mặc định rèn tối đa 2 bài song song ở bước AI và 1 bài ở bước dàn trang; có thể đổi `max_parallel_generate` và `max_parallel_render` trong mục `[flow]` của tệp `config.toml` nếu cần.
3. Theo dõi danh sách công việc ở đầu màn hình Rèn: tiêu đề cho biết đang rèn bao nhiêu bài hoặc kết quả chung (ví dụ “Đang rèn 3 bài”, “Xong 2/3 bài · 1 lỗi”, “Đã rèn xong 3 bài”), dòng tiến độ đếm riêng các phần “xong”, “lỗi”, “đã huỷ” và “đang chạy” (bài lỗi không tính là xong). Mỗi thẻ cho biết tên bài, bước hiện tại, màu trạng thái và thời gian; bấm vào thẻ để xem các bước chi tiết của bài đó, bấm nút **×** trên thẻ để huỷ riêng bài đó hoặc **Huỷ tất cả**. Khi tất cả xong, bảng tóm tắt liệt kê từng bài kèm **Mở PDF** cho bài thành công và **Kiểm tra lại** / **Viết lại bằng AI** cho bài lỗi; StudyForge không tự mở PDF khi chạy nhiều bài. Với một bài, PDF vẫn tự mở trong màn hình Đọc như trước. Bảng **Chất lượng** bên phải cho biết số trang, mục lục có khớp tiêu đề bài học không, số lỗi LaTeX và số phần AI viết. Mục **Cần chú ý** chỉ đếm các vấn đề thật cần xem (tệp nguồn thiếu, hình đang hiện khung chú thích, lỗi LaTeX, mục lục lệch, câu dẫn chưa đúng) — bấm mũi tên để xem giải thích dễ hiểu, không hiện mã kỹ thuật. Mục **Thông tin** màu nhạt, đóng sẵn, ghi các hành vi bình thường như “Không tạo tóm tắt cho 6 chương ngắn” và tỉ lệ văn bản (chỉ để tham khảo). Nếu có phần do AI viết, bấm **Nhảy tới phần AI viết tiếp theo** để chuyển tới trang tiếp theo có nhãn AI (vòng lại từ đầu khi hết); nếu không có, nút sẽ mờ kèm lời nhắc. Bạn cũng có thể bấm mục lục để nhảy trang, đổi trang, phóng to hoặc thu nhỏ.
4. Lần sau, mở lại bài đã rèn trong **Gần đây**, **Thư viện** hoặc **Đang đọc**.

## Khi lần rèn gặp lỗi kiểm tra

Màn hình lỗi giải thích hai lựa chọn và hiện ngay lỗi kiểm tra đầu tiên bằng tiếng Việt dễ hiểu cạnh các nút: **Kiểm tra lại** hữu ích sau khi ứng dụng được cập nhật và không tốn yêu cầu AI; **Viết lại bằng AI** gửi một yêu cầu AI mới. Nếu lần rèn dừng ở bước kiểm tra nội dung và phản hồi AI đã được lưu, bấm **Kiểm tra lại (không tốn lượt AI)** để kiểm tra và dàn trang lại chính phản hồi đó mà không gửi thêm yêu cầu AI; nút này cũng có trên các lần chạy lỗi trong **Gần đây**. Nếu bài học nguồn đã thay đổi, StudyForge sẽ báo cần viết lại; với lần chạy cũ chưa lưu mã kiểm tra nguồn, ứng dụng chỉ cho kiểm tra lại khi tệp bài học gốc còn tồn tại và ghi rõ là chưa xác minh được nguồn chưa đổi.

## Xóa bài cũ

Trong mục **Gần đây** ở trang chủ, mỗi tài liệu có biểu tượng thùng rác nhỏ màu trung tính; các thẻ trong cùng một hàng có chiều cao bằng nhau để nút **Kiểm tra lại** của bài lỗi luôn nằm gọn trong thẻ. Thẻ bài đã xong có ghi chú chất lượng sẽ hiện nhãn “N mục cần chú ý”; từ “lỗi” chỉ dùng cho bài rèn thất bại. Bạn có thể chọn xóa chỉ lần chạy đó hoặc xóa cả bài (tất cả các lần chạy); hộp thoại xác nhận sẽ nói rõ tên bài và số lần chạy trước khi bạn bấm nút đỏ **Chuyển vào Thùng rác**. Mọi thứ được chuyển vào Thùng rác của hệ thống chứ không bị xóa vĩnh viễn, nên bạn vẫn có thể mở Thùng rác để khôi phục nếu cần. Không thể xóa khi bài đang được rèn.

## Giới hạn hiện tại

- Hiện chỉ nhận bài học viết bằng Markdown (`.md`) và các tệp đi kèm trong thư mục bài học; chưa nhận PDF, Word hay trang web.
- Môn lập trình được hỗ trợ trước; các môn khác sẽ bổ sung sau.
- Cần cài và đăng nhập OpenCode; mỗi bài dùng đúng một yêu cầu AI và không tự động thử lại khi gặp lỗi. Khi rèn nhiều bài, các yêu cầu AI có thể chạy song song theo giới hạn trong `config.toml`; nhà cung cấp AI vẫn có thể áp giới hạn tần suất riêng.
- Chỉ chạy trên Fedora KDE Wayland/Linux; bài quá dài có thể dừng trước khi rèn.

Dành cho nhà phát triển: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)
