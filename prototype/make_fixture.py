"""Generate a deterministic multi-page sample PDF for the prototype's reader,
using only QtGui (QPdfWriter/QPainter) — no LaTeX, no network, no AI.

Run once: `.venv/bin/python prototype/make_fixture.py` → assets/sample.pdf
The committed assets/sample.pdf lets the prototype run without regenerating.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
from PySide6.QtGui import QGuiApplication, QPdfWriter, QPainter, QPageSize, QFont, QColor, QPen
from PySide6.QtCore import QRectF, Qt

ASSET = Path(__file__).resolve().parent / "assets" / "sample.pdf"

PAGES = [
    ("Bài 1: Điều khiển LED bằng GPIO",
     ["GPIO là chân vào/ra đa dụng của vi điều khiển. Mỗi chân có thể được",
      "cấu hình làm đầu vào hoặc đầu ra. Mức cao (1) cấp 3,3 V; mức thấp (0) về 0 V.",
      "",
      "Đây là tài liệu mẫu tĩnh dùng cho prototype giao diện — không phải nội dung",
      "do AI sinh ra. Trang này minh hoạ vùng đọc PDF chiếm phần lớn cửa sổ."]),
    ("Sơ đồ mạch và mã nguồn",
     ["Chân GPIO17 nối qua điện trở 330 Ω tới LED, đầu còn lại nối đất.",
      "",
      "import RPi.GPIO as GPIO",
      "GPIO.setmode(GPIO.BCM)",
      "GPIO.setup(17, GPIO.OUT)",
      "GPIO.output(17, GPIO.HIGH)   # bật đèn LED"]),
    ("Thanh ghi (bảng tham chiếu)",
     ["GPFSEL1   0x04   Chọn chức năng chân 10–19",
      "GPSET0    0x1C   Đặt chân lên mức cao",
      "GPCLR0    0x28   Đưa chân về mức thấp",
      "",
      "Trang 3/3 — dùng để thử điều hướng trang và thu phóng."]),
]


def build(path=ASSET):
    path.parent.mkdir(parents=True, exist_ok=True)
    app = QGuiApplication.instance() or QGuiApplication([])
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.A4))
    writer.setResolution(150)
    writer.setTitle("StudyForge sample")
    painter = QPainter(writer)
    width = writer.width()
    try:
        for i, (title, lines) in enumerate(PAGES):
            if i:
                writer.newPage()
            painter.setPen(QPen(QColor("#1C2430")))
            painter.setFont(QFont("Noto Sans", 20, QFont.Bold))
            painter.drawText(QRectF(80, 80, width - 160, 120), Qt.TextWordWrap, title)
            painter.setFont(QFont("Noto Sans Mono" if i == 1 else "Noto Sans", 12))
            painter.setPen(QPen(QColor("#2F6FEB")))
            painter.drawLine(80, 180, width - 80, 180)
            painter.setPen(QPen(QColor("#2C3440")))
            y = 230
            for line in lines:
                painter.drawText(QRectF(80, y, width - 160, 60), Qt.TextWordWrap, line)
                y += 70
            # A simple framed "diagram" block on page 2.
            if i == 1:
                painter.setPen(QPen(QColor("#9AA4B2")))
                painter.drawRoundedRect(QRectF(80, y + 20, width - 160, 240), 12, 12)
                painter.drawText(QRectF(80, y + 120, width - 160, 40),
                                 Qt.AlignHCenter, "[ sơ đồ mạch LED ]")
            painter.setPen(QPen(QColor("#5B6472")))
            painter.setFont(QFont("Noto Sans", 9))
            painter.drawText(QRectF(80, writer.height() - 90, width - 160, 40),
                             Qt.AlignRight, f"StudyForge · trang {i + 1}/{len(PAGES)}")
    finally:
        painter.end()
    return path


if __name__ == "__main__":
    out = build()
    print("wrote", out, out.stat().st_size, "bytes")
