"""Quality report builder and cache tests (offline, real PDFs via Qt)."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QMarginsF
from PySide6.QtGui import (
    QFont, QGuiApplication, QPageLayout, QPageSize, QPainter, QPdfWriter,
)

from desktop import strings
from pipeline import quality

_APP = QGuiApplication.instance() or QGuiApplication([])


def write_pdf(path, pages=3, page_texts=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = QPdfWriter(str(path))
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait,
                                     QMarginsF(10, 10, 10, 10)))
    painter = QPainter(writer)
    font = QFont("DejaVu Sans")
    font.setPointSize(11)
    painter.setFont(font)
    for page in range(pages):
        painter.drawText(100, 100, f"Page {page + 1}")
        text = (page_texts or {}).get(page)
        if text:
            painter.drawText(100, 160, text)
        if page < pages - 1:
            writer.newPage()
    painter.end()
    return path


class QualityReportTests(unittest.TestCase):
    def test_report_creation_classifies_attention_info_and_markers(self):
        with tempfile.TemporaryDirectory() as directory:
            pdf = write_pdf(Path(directory) / "lesson.pdf", pages=3,
                            page_texts={1: "AI-generated, unverified",
                                        2: "AI-generated, unverified"})
            (pdf.parent / "summary.json").write_text(json.dumps({
                "warnings": [
                    "missing or unusable asset: assets/board-photo.png",
                    "img-board: diagram degraded to placeholder (x)",
                    "block0002: diagram degraded to placeholder (x)",
                    "summary block 's1' dropped: chapter 'Sơ đồ mạch' has only 12 source words and 0 subsections",
                    "summary block 's2' dropped: expected 3-5 bullets, found 2",
                    "block 'b1': lead-in ends with ':'/'ví dụ' but is followed by theory",
                ],
                "latex_errors": 2,
            }), encoding="utf-8")
            source = ("# Bài\n## Sơ đồ mạch\n"
                      + " ".join(f"word{i}" for i in range(30)) + "\n")
            blocks = [
                {"id": "h1", "type": "heading", "provenance": "source",
                 "title": "Bài", "level": 1},
                {"id": "h2", "type": "heading", "provenance": "source",
                 "title": "Sơ đồ mạch", "level": 2},
                {"id": "img-board", "type": "diagram", "kind": "reference",
                 "provenance": "source",
                 "caption": "Ảnh bảng mạch thực tế (tệp ảnh không khả dụng)"},
                {"id": "b", "type": "theory", "provenance": "source",
                 "title": "Sơ đồ mạch",
                 "text": " ".join(f"out{i}" for i in range(15))},
            ]
            report = quality.build_quality_report(pdf, source_text=source, blocks=blocks)
            self.assertEqual(report["pages"], 3)
            self.assertEqual(report["ai_parts"], 2)
            self.assertEqual(report["ai_pages"], [2, 3])
            self.assertEqual(report["latex_errors"], 2)
            self.assertEqual(len(report["warnings"]), 6)
            self.assertEqual((report["toc_entries"], report["toc_expected"]), (0, 2))
            self.assertFalse(report["toc_match"])
            self.assertEqual(report["toc_basis"], "source")
            self.assertAlmostEqual(report["prose_ratio"], 0.5)
            self.assertTrue(report["prose_ratio_report_only"])
            self.assertTrue(report["available"])
            self.assertEqual(
                [item["code"] for item in report["attention"]],
                ["asset_missing", "diagram_placeholder", "lead_in",
                 "outline_mismatch", "latex_errors"])
            self.assertEqual(report["attention"][1], {
                "code": "diagram_placeholder",
                "caption": "Ảnh bảng mạch thực tế",
                "chapter": "Sơ đồ mạch",
            })
            self.assertEqual(report["attention_count"], 5)
            self.assertEqual(report["info"], [
                {"code": "summaries_skipped", "count": 2},
                {"code": "prose_ratio", "ratio": 0.5},
            ])
            self.assertEqual(report["info_count"], 2)
            attention_dump = json.dumps(report["attention"], ensure_ascii=False)
            self.assertNotIn("img-board", attention_dump)
            self.assertNotIn("block0002", attention_dump)
            self.assertEqual(
                strings.quality_item_text(report["attention"][1]),
                "Hình 'Ảnh bảng mạch thực tế' trong chương 'Sơ đồ mạch' "
                "chưa có ảnh, đang hiện khung chú thích")
            self.assertEqual(strings.quality_item_text(report["info"][0]),
                             "Không tạo tóm tắt cho 2 chương ngắn")
            self.assertEqual(strings.quality_item_text(report["info"][1]),
                             "Tỉ lệ văn bản (chỉ tham khảo): 0.50")
            stamped = quality.write_quality_report(pdf, report=report)
            target = pdf.with_name("quality.json")
            self.assertTrue(target.is_file())
            on_disk = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(on_disk["ai_pages"], [2, 3])
            self.assertEqual(on_disk["attention_count"], 5)
            self.assertEqual(on_disk["pdf_size"], pdf.stat().st_size)
            self.assertEqual(on_disk["pdf_mtime_ns"], pdf.stat().st_mtime_ns)
            self.assertEqual(stamped["pdf"], str(pdf.resolve()))
            self.assertIsNotNone(quality.read_cached_quality(pdf))

    def test_language_skip_and_code_restore_are_info_unknown_stays_attention(self):
        with tempfile.TemporaryDirectory() as directory:
            pdf = write_pdf(Path(directory) / "lesson.pdf", pages=1)
            summary = {"warnings": [
                "block[45] id='b46': language check skipped: only 1 natural-language word(s) after excluding technical tokens",
                "code block b11 restored from source (whitespace)",
                "unexpected unknown warning",
            ]}
            report = quality.build_quality_report(pdf, summary=summary)
            self.assertEqual([item["code"] for item in report["attention"]], ["other_warning"])
            codes = [item["code"] for item in report["info"]]
            self.assertIn("language_check_skipped", codes)
            self.assertIn("code_restored", codes)
            self.assertEqual(
                strings.quality_item_text({"code": "language_check_skipped"}),
                "Đã bỏ qua kiểm tra ngôn ngữ cho đoạn chỉ có mã hoặc tên kỹ thuật.")
            self.assertEqual(
                strings.quality_item_text({"code": "code_restored"}),
                "Đã khôi phục khoảng trắng mã nguồn từ bài học.")

    def test_cache_reuse_and_stale_signature_recompute(self):
        with tempfile.TemporaryDirectory() as directory:
            pdf = write_pdf(Path(directory) / "lesson.pdf", pages=2)
            with patch("pipeline.quality.build_quality_report",
                       wraps=quality.build_quality_report) as compute:
                first = quality.load_or_compute_quality(pdf)
                second = quality.load_or_compute_quality(pdf)
                self.assertEqual(compute.call_count, 1)
                self.assertEqual(first["pages"], 2)
                self.assertEqual(second["pages"], 2)
                self.assertTrue(pdf.with_name("quality.json").is_file())
                cached = json.loads(pdf.with_name("quality.json").read_text(encoding="utf-8"))
                cached["pdf_size"] = 1
                pdf.with_name("quality.json").write_text(json.dumps(cached), encoding="utf-8")
                third = quality.load_or_compute_quality(pdf)
                self.assertEqual(compute.call_count, 2)
                self.assertEqual(third["pages"], 2)


if __name__ == "__main__":
    unittest.main()
