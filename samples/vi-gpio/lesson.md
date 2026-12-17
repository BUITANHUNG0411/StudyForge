# Bài 1: Điều khiển LED bằng GPIO

## Khái niệm

GPIO (General Purpose Input/Output) là chân vào/ra đa dụng của vi điều khiển. Mỗi chân có thể được cấu hình làm đầu vào hoặc đầu ra. Khi đặt mức cao (1), chân cấp điện áp 3,3 V; khi đặt mức thấp (0), chân về 0 V.

## Sơ đồ mạch

![Mạch LED](assets/led-circuit.svg)

![Ảnh bảng mạch thực tế](assets/board-photo.png)

Chân GPIO17 nối qua điện trở 330 Ω tới LED, đầu còn lại của LED nối đất.

## Mã nguồn

```python
import RPi.GPIO as GPIO

# Cấu hình chân 17 làm đầu ra
GPIO.setmode(GPIO.BCM)
GPIO.setup(17, GPIO.OUT)
GPIO.output(17, GPIO.HIGH)  # bật đèn LED
```

## Chạy chương trình

```bash
python3 led.py
```

## Thanh ghi

| Thanh ghi | Địa chỉ | Chức năng |
|-----------|---------|-----------|
| GPFSEL1   | 0x04    | Chọn chức năng chân 10–19 |
| GPSET0    | 0x1C    | Đặt chân lên mức cao |
| GPCLR0    | 0x28    | Đưa chân về mức thấp |

## Sơ đồ trình tự

Chương trình gọi `setup`, thư viện ghi vào GPFSEL1 để đặt chân 17 làm đầu ra, sau đó `output` ghi vào GPSET0 để chân lên mức cao và đèn sáng. Không có hình minh họa cho quy trình này.
