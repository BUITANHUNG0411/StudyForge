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
    def test_report_creation_markers_warnings_source_metrics_and_file(self):
        with tempfile.TemporaryDirectory() as directory:
            pdf = write_pdf(Path(directory) / "lesson.pdf", pages=3,
                            page_texts={1: "AI-generated, unverified",
                                        2: "AI-generated, unverified"})
            (pdf.parent / "summary.json").write_text(json.dumps({
                "warnings": ["missing or unusable asset: assets/board-photo.png",
                             "block0007: diagram degraded to placeholder (x)"],
                "latex_errors": 2,
            }), encoding="utf-8")
            source = "# Bài\n## A\n" + " ".join(f"word{i}" for i in range(30)) + "\n"
            blocks = [{"id": "b", "type": "theory", "provenance": "source", "title": "A",
                       "text": " ".join(f"out{i}" for i in range(15))}]
            report = quality.build_quality_report(pdf, source_text=source, blocks=blocks)
            self.assertEqual(report["pages"], 3)
            self.assertEqual(report["ai_parts"], 2)
            self.assertEqual(report["ai_pages"], [2, 3])
            self.assertEqual(report["latex_errors"], 2)
            self.assertEqual(len(report["warnings"]), 2)
            self.assertEqual((report["toc_entries"], report["toc_expected"]), (0, 2))
            self.assertFalse(report["toc_match"])
            self.assertEqual(report["toc_basis"], "source")
            self.assertAlmostEqual(report["prose_ratio"], 0.5)
            self.assertTrue(report["prose_ratio_report_only"])
            self.assertTrue(report["available"])
            stamped = quality.write_quality_report(pdf, report=report)
            target = pdf.with_name("quality.json")
            self.assertTrue(target.is_file())
            on_disk = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(on_disk["ai_pages"], [2, 3])
            self.assertEqual(on_disk["pdf_size"], pdf.stat().st_size)
            self.assertEqual(on_disk["pdf_mtime_ns"], pdf.stat().st_mtime_ns)
            self.assertEqual(stamped["pdf"], str(pdf.resolve()))
            self.assertIsNotNone(quality.read_cached_quality(pdf))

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
