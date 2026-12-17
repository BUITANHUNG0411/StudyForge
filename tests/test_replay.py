"""Captured C-to-ELF structured-output failure and offline recovery replay."""
import tomllib
import unicodedata
import unittest
from pathlib import Path

from pipeline import inputs, schema, stages
from render.latex import Renderer

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "c_to_elf"


class ReplayCToElf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        cls.lesson, = inputs.load(FIXTURE / "lesson" / "BAI_02_C_TO_ELF.md", cfg["input"])
        cls.cfg = cfg

    def test_captured_original_fails_strict_parse_at_documented_location(self):
        raw = (FIXTURE / "attempt0.raw.txt").read_text(encoding="utf-8")
        with self.assertRaises(ValueError) as ctx:
            schema.parse_blocks(raw)
        self.assertEqual(str(ctx.exception),
                         "Expecting ',' delimiter: line 59 column 553 (char 25427)")
        err = (FIXTURE / "last_errors.txt").read_text(encoding="utf-8").strip()
        self.assertEqual(err, f"parse error: {ctx.exception}")

    def test_prompt_contract_requires_literal_json_and_example(self):
        self.assertEqual(stages.PROMPT_VERSION, "5")
        text = schema.SCHEMA_TEXT
        for phrase in ("strict, literal JSON", ".map()", "JavaScript expressions",
                       "trailing comma", "functions", "comments", "literal strings"):
            self.assertIn(phrase, text)
        example = '{"id":"t1","type":"table","provenance":"source","header":["Cách viết","Cách hiểu"],"rows":[["r2, r3","Thanh ghi"],["[r3]","Bộ nhớ"]]}'
        self.assertIn(example, text)
        self.assertEqual(schema.parse_blocks("<<<BLOCKS\n" + '{"blocks":[' + example + ']}\nBLOCKS>>>')[0]["id"], "t1")

    def test_recovered_artifact_passes_validators_and_renders(self):
        raw = (FIXTURE / "attempt0.recovered.raw.txt").read_text(encoding="utf-8")
        blocks = schema.parse_blocks(raw)
        self.assertEqual(len(blocks), 176)
        self.assertEqual(schema.validate(blocks, FIXTURE / "lesson", self.lesson.sources), [])
        self.assertEqual(schema.check_heading_order(blocks, self.lesson.sources[self.lesson.path.name]), [])
        with __import__("tempfile").TemporaryDirectory() as directory:
            out = Path(directory).resolve()
            (out / "meta.json").write_text('{"lesson":"BAI_02_C_TO_ELF.md"}')
            outline = stages.source_outline(self.lesson.sources[self.lesson.path.name])
            renderer = Renderer(blocks, FIXTURE / "lesson", out, self.cfg, "vi", lambda _m: None,
                                source_outline=outline)
            pdf = renderer.build("Bài 02. Từ mã C đến ELF và BIN")
            self.assertTrue(pdf.is_file())
            self.assertEqual(len(renderer.manifest), 176)
            self.assertEqual(renderer.warnings, [])
            self.assertTrue(all(m["badged"] for m in renderer.manifest if m["provenance"] != "source"))
            # Source code artifacts remain byte-identical to the validated blocks.
            for index, block in enumerate(blocks):
                if block["type"] == "code":
                    self.assertEqual((out / "tex" / f"block{index:04d}.txt").read_text(encoding="utf-8"),
                                     block["text"].replace("\r\n", "\n"))
            full = __import__("subprocess").run(["pdftotext", "-layout", str(pdf), "-"],
                                                capture_output=True, text=True, check=True).stdout
            first = __import__("subprocess").run(["pdftotext", "-f", "1", "-l", "1", "-layout", str(pdf), "-"],
                                                 capture_output=True, text=True, check=True).stdout
            second = __import__("subprocess").run(["pdftotext", "-f", "2", "-l", "2", "-layout", str(pdf), "-"],
                                                  capture_output=True, text=True, check=True).stdout
            first = unicodedata.normalize("NFC", first)
            second = unicodedata.normalize("NFC", second)
            full = unicodedata.normalize("NFC", full)
            self.assertEqual(first.count("Bài 02. Từ mã C đến ELF và BIN"), 1)
            self.assertIn("TÀI LIỆU HỌC TẬP KỸ THUẬT", first)
            self.assertIn("BAI_02_C_TO_ELF.md", first)
            self.assertIn("Mục lục", second)
            self.assertIn("→", full)
            self.assertIn("(tiếp theo)", full)
            self.assertGreaterEqual(full.count("Do AI tạo, chưa kiểm chứng"), 35)
            self.assertNotIn("AI-generated", full)
            tex = (out / "tex" / "lesson.tex").read_text(encoding="utf-8")
            self.assertIn("vspace=0pt", tex)
            self.assertIn("top=2pt,bottom=3pt", tex)
            self.assertIn("commandchars=\\\\\\{\\}", tex)
            for name, color in (("block0160_out.txt.col", "sfterminalout"),
                                ("block0171_out.txt.col", "sfterminalout")):
                lines = (out / "tex" / name).read_text(encoding="utf-8").splitlines()
                self.assertTrue(lines)
                self.assertTrue(all(line.startswith(r"\color{" + color + "}") for line in lines))
            self.assertNotIn(r"formatcom=\color{sfterminalout}", tex)
            # Embedded SVG assets keep their source bytes while the render copy
            # uses the V4 semantic palette.
            original_svg = (FIXTURE / "lesson" / "assets" / "svg" / "h01-chuoi-bien-dich.svg").read_text(encoding="utf-8")
            self.assertIn("#F6F9FC", original_svg)
            for name in ("block0018.svg", "block0101.svg", "block0108.svg", "block0123.svg", "block0164.svg"):
                rendered_svg = (out / "tex" / name).read_text(encoding="utf-8")
                self.assertIn("#E8EEF6", rendered_svg)
                self.assertIn("#2563EB", rendered_svg)
                self.assertNotIn("#F6F9FC", rendered_svg)
            for url in ("https://gcc.gnu.org/onlinedocs/gcc/Overall-Options.html",
                        "https://www.st.com/resource/en/programming_manual/cd00228163.pdf"):
                self.assertIn(url.replace("https://", "").split("/")[0], full)
            try:
                from pypdf import PdfReader
            except ImportError:
                PdfReader = None
            if PdfReader is not None:
                from render.latex import plain_title
                reader = PdfReader(str(pdf))
                flat = []
                def flatten(items, depth=0):
                    for item in items:
                        if isinstance(item, list):
                            flatten(item, depth + 1)
                        else:
                            flat.append((depth, str(item.title), reader.get_destination_page_number(item) + 1))
                flatten(reader.outline)
                # The original Markdown tree (68 headings) drives body/TOC/bookmarks,
                # restoring the 8 omitted parent headings and their hierarchy.
                self.assertEqual(len(flat), 68)
                expected = outline
                self.assertEqual([t for _, t, _ in flat],
                                 [plain_title(h["title"]) for h in expected])
                self.assertEqual([d for d, _, _ in flat],
                                 [h["level"] - 1 for h in expected])
                self.assertTrue(all(pg >= 4 for _, _, pg in flat))
                pages = {t: pg for _, t, pg in flat}
                def norm(s):
                    return " ".join(s.split())
                for parent, child, body_hint in (
                    ("4. Compile: chuyển C thành assembly",
                     "4.1. Tạo hai tệp assembly từ chính .i", "arm-none-eabi-gcc"),
                    ("6. Startup và linker script",
                     "6.1. Tạo object startup", "platform/startup_stm32f103.S"),
                    ("7. Link: tạo ELF và MAP từ ba object",
                     "7.1. Nhập lệnh linker trực tiếp", "arm-none-eabi-ld"),
                ):
                    self.assertEqual(pages[parent], pages[child])
                    page_text = norm(reader.pages[pages[parent] - 1].extract_text() or "")
                    self.assertIn(child, page_text)
                    self.assertIn(body_hint, page_text)
                for parent in ("1. Chuẩn bị Terminal và thư mục", "3. Preprocess: xử lý header và macro",
                               "4. Compile: chuyển C thành assembly", "5. Assemble: tạo object từ assembly",
                               "6. Startup và linker script", "7. Link: tạo ELF và MAP từ ba object",
                               "8. Tạo và đọc BIN", "9. Tổng hợp trước khi sang phần mở rộng"):
                    self.assertIn(parent, [t for _, t, _ in flat])
                named = reader.named_destinations
                internal, external = 0, set()
                internal_dest_pages = set()
                for page in reader.pages:
                    for annot in page.get("/Annots") or []:
                        obj = annot.get_object()
                        if obj.get("/Subtype") == "/Link":
                            action = obj.get("/A")
                            if action and action.get("/URI"):
                                external.add(str(action["/URI"]))
                            else:
                                internal += 1
                                dest = action.get("/D") if action else obj.get("/Dest")
                                if dest is not None and str(dest) in named:
                                    internal_dest_pages.add(reader.get_destination_page_number(named[str(dest)]) + 1)
                self.assertGreaterEqual(internal, 68)
                # Every bookmark destination page is reachable by a clickable internal link.
                self.assertTrue({pg for _, _, pg in flat}.issubset(internal_dest_pages))
                self.assertEqual(len(external), 9)
                self.assertIn("https://www.st.com/resource/en/programming_manual/cd00228163.pdf", external)
