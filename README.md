# StudyForge

StudyForge đang được xây dựng lại để giúp bạn biến bài học thành tài liệu học tập rõ ràng, giữ nguyên nội dung quan trọng và phân biệt phần do AI tạo.

Ứng dụng cũ được lưu tại git tag **`qt-final`**. Kho mã hiện tại chỉ còn bộ máy xử lý bài học; chưa có giao diện để sử dụng như một ứng dụng.

Một ứng dụng mới đang được chuẩn bị. Bộ máy xử lý có thể tạo dữ liệu minh họa từng bước khi bài gốc mô tả rõ một quy trình hoặc cấu trúc; hiện chưa có giao diện để xem các minh họa này. Nội dung bài học vẫn đầy đủ khi không có minh họa.

Hình ảnh có sẵn trong bài học được giữ lại; sơ đồ chỉ được mô tả bằng lời sẽ được biểu diễn bằng chú thích, không tự vẽ lại.

Hình minh họa không hợp lệ được thay bằng chú thích và cảnh báo để bài học vẫn tiếp tục xử lý.

Tiêu đề cha bị AI bỏ sót được khôi phục từ bài gốc, giữ đúng thứ tự và kèm cảnh báo.

Bộ máy xử lý dùng hợp đồng dữ liệu có phiên bản; dữ liệu bài học cũ vẫn đọc được. Môi trường Python cần thêm gói `jsonschema` trong `requirements.txt`.

Được cấp phép theo [giấy phép MIT](LICENSE).
