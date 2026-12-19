# Cú pháp Python và trang web đơn giản

## Biến và hàm Python

Trong Python, biến được tạo khi gán giá trị. Hàm được khai báo bằng từ khóa `def` và trả về kết quả bằng `return`. Ví dụ dưới đây tính tổng hai số:

```python
def add(a, b):
    return a + b

total = add(3, 4)
print(total)
```

Tên hàm nên mô tả việc hàm làm. Thụt lề bốn khoảng trắng xác định phần thân hàm.

## Một thẻ HTML và CSS

Trang web tối giản dùng thẻ `p` cho đoạn văn và thuộc tính class để gắn kiểu hiển thị. Đoạn CSS sau đặt màu chữ và khoảng đệm:

```html
<p class="note">Xin chào</p>
```

```css
.note {
  color: navy;
  padding: 8px;
}
```

Hai ví dụ độc lập với nhau: Python xử lý dữ liệu, còn HTML và CSS mô tả nội dung và cách trình bày trên trang.
