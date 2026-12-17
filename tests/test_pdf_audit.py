"""Unit checks for the project-scoped PDF audit skill script."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".opencode" / "skills" / "studyforge-pdf-quality" / "scripts" / "pdf_audit.py"
spec = importlib.util.spec_from_file_location("studyforge_pdf_audit", SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class AuditHelpers(unittest.TestCase):
    def test_contrast_is_wcag_ratio(self):
        self.assertEqual(audit.contrast((255, 255, 255), (0, 0, 0)), 21.0)
        self.assertGreaterEqual(audit.contrast(audit.rgb("#F1F5F9"), audit.rgb("#17212E")), 4.5)
        self.assertGreaterEqual(audit.contrast(audit.rgb("#CBD5E1"), audit.rgb("#17212E")), 4.5)
        self.assertGreaterEqual(audit.contrast(audit.rgb("#1E293B"), audit.rgb("#E8EEF6")), 4.5)

    def test_dash_ligature_and_placeholder_detection(self):
        blocks = [{"id": "t", "type": "table", "provenance": "source",
                   "header": ["--gc-sections"], "rows": []}]
        self.assertTrue(audit.check_dashes("ok --gc-sections", blocks, None)["ok"])
        self.assertFalse(audit.check_dashes("bad –gc-sections", blocks, None)["ok"])
        term = {"id": "b", "type": "terminal", "provenance": "ai-generated",
                "input": "ls", "output": "<kích thước>\n<ngày giờ>"}
        self.assertFalse(audit.check_placeholders(["<kích thước> <ngày giờ>"], [term])["ok"])
        self.assertTrue(audit.check_placeholders([""], [dict(term, output="file.txt")])["ok"])

    def test_identifier_split_detection_allows_boundary_breaks(self):
        blocks = [{"id": "t", "type": "table", "provenance": "source",
                   "header": ["MemorySections_Init"], "rows": []}]
        bad = audit.check_identifier_splits(["MemoryS\nections_Init"], ["MemoryS\nections_Init"], blocks, None)
        self.assertFalse(bad["ok"])
        good = audit.check_identifier_splits(["MemorySections_\nInit"], ["MemorySections_\nInit"], blocks, None)
        self.assertTrue(good["ok"])

    def test_no_output_claims_and_prose_splits(self):
        ok_page = "Lệnh\nmkdir -p build\nĐầu ra\n(không có đầu ra)"
        self.assertTrue(audit.check_no_output_claims([ok_page], None, "vi")["ok"])
        bad_page = "Lệnh\nls -l build\nĐầu ra\n(không có đầu ra)"
        bad = audit.check_no_output_claims([bad_page], None, "vi")
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["false_no_output_claims"], 1)
        error_context = audit.check_no_output_error_context(
            ["Lệnh\narm-none-eabi-ld -T a.ld a.o -o missing.elf\nĐầu ra\n(không có đầu ra)\nLinker phải báo undefined reference."],
            "vi")
        self.assertFalse(error_context["ok"])
        self.assertTrue(audit.check_no_output_error_context(
            ["Lệnh\nmkdir -p build\nĐầu ra\n(không có đầu ra)\nĐã tạo thư mục."], "vi")["ok"])
        blocks = [{"id": "p", "type": "theory", "provenance": "source",
                   "text": "Use `project/build/flash/main.i` here."}]
        split = audit.check_prose_identifier_splits(["project/ build/flash/main.i"], ["project/ build/flash/main.i"], blocks, None)
        self.assertFalse(split["ok"])
        intact = audit.check_prose_identifier_splits(["project/build/flash/main.i"], ["project/build/flash/main.i"], blocks, None)
        self.assertTrue(intact["ok"])

    def test_dangling_os_prose_requires_dropped_sibling(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "lesson.md"
            source.write_text("Linux: cd \"$HOME/proj\"\nWindows: cd \"/c/proj\"\n", encoding="utf-8")
            linux = {"id": "l", "type": "terminal", "provenance": "source", "shell": "sh",
                     "input": 'cd "$HOME/proj"', "output": ""}
            self.assertFalse(audit.check_dangling_os_prose(["Hai đường dẫn trên"], [linux], source)["ok"])
            kept = audit.check_dangling_os_prose(
                ["Hai đường dẫn trên"],
                [linux, {"id": "w", "type": "terminal", "provenance": "source", "shell": "sh",
                         "input": 'cd "/c/proj"', "output": ""}], source)
            self.assertTrue(kept["ok"])
            self.assertFalse(kept["sibling_variant_dropped"])

    def test_length_ratio_uses_config_threshold(self):
        md = ("# T\n## A\n" + " ".join(f"word{i}" for i in range(30)) + "\n")
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "lesson.md"
            source.write_text(md, encoding="utf-8")
            short = [{"id": "b", "type": "theory", "provenance": "source", "title": "A",
                      "text": " ".join(f"out{i}" for i in range(20))}]
            cfg = {"flow": {"prose_ratio_max": 0.75}}
            self.assertTrue(audit.check_length("x.pdf", source, short, cfg)["ok"])
            long = [dict(short[0], text=" ".join(f"out{i}" for i in range(30)))]
            self.assertFalse(audit.check_length("x.pdf", source, long, cfg)["ok"])


if __name__ == "__main__":
    unittest.main()
