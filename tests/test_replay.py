"""Captured C-to-ELF structured-output failure and offline recovery replay."""
import re
import tomllib
import unicodedata
import unittest
from pathlib import Path

from pipeline import inputs, schema, stages
from render.latex import Renderer, plain_title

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
        self.assertEqual(stages.PROMPT_VERSION, "9")
        text = schema.SCHEMA_TEXT
        for phrase in ("strict, literal JSON", ".map()", "JavaScript expressions",
                       "trailing comma", "functions", "comments", "literal strings"):
            self.assertIn(phrase, text)
        example = '{"id":"t1","type":"table","provenance":"source","header":["Cách viết","Cách hiểu"],"rows":[["r2, r3","Thanh ghi"],["[r3]","Bộ nhớ"]]}'
        self.assertIn(example, text)
        self.assertEqual(schema.parse_blocks("<<<BLOCKS\n" + '{"blocks":[' + example + ']}\nBLOCKS>>>')[0]["id"], "t1")

    def test_recovered_artifact_passes_validators_and_renders(self):
        raw = (FIXTURE / "attempt0.recovered.raw.txt").read_text(encoding="utf-8")
        parsed = schema.parse_blocks(raw)
        self.assertEqual(len(parsed), 176)
        self.assertTrue(any(schema.is_non_linux_terminal(b) for b in parsed
                            if b.get("type") == "terminal" and b.get("id") == "b005"))
        blocks = schema.sanitize_blocks(parsed, self.lesson.sources)
        blocks, _warnings = schema.normalize_lesson_blocks(
            blocks, self.lesson.sources[self.lesson.path.name], self.lesson.sources)
        # Deterministic fixes: 1 non-Linux variant dropped; placeholder-only lines removed.
        self.assertEqual(len(blocks), 175)
        self.assertFalse(any(b.get("id") == "b005" for b in blocks))
        self.assertFalse(any(schema.has_placeholder_lines(b.get("output", "")) for b in blocks
                             if b.get("type") == "terminal" and b.get("provenance") != "source"))
        known_empty = [b for b in blocks if b.get("type") == "terminal" and b.get("output_state") == "known_empty"]
        unknown = [b for b in blocks if b.get("type") == "terminal" and b.get("output_state") == "unknown"]
        self.assertEqual(len(known_empty), 9)
        self.assertEqual(len(unknown), 27)
        self.assertTrue(all(schema.is_silent_on_success(b["input"]) for b in known_empty))
        self.assertTrue(any("pwd" in b["input"] for b in unknown))
        by_id = {b["id"]: b for b in blocks}
        self.assertEqual(by_id["b139"].get("output_state"), "unknown")
        self.assertEqual(by_id["b149"].get("output_state"), "unknown")
        self.assertEqual(by_id["b151"].get("output_state"), "unknown")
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
            self.assertEqual(len(renderer.manifest), 175)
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
            non_source = sum(1 for b in blocks if b["provenance"] != "source")
            self.assertGreaterEqual(full.count("Do AI tạo, chưa kiểm chứng"), non_source)
            self.assertNotIn("AI-generated", full)
            # Known-empty vs unknown terminal output truthfulness.
            self.assertEqual(full.count("(không có đầu ra)"), len(known_empty))
            self.assertEqual(full.count("Chạy lệnh để xem đầu ra"), len(unknown))
            self.assertIn("Linker phải báo undefined reference", full)
            for placeholder in ("<kích thước>", "<phiên bản", "<nạp ELF vào Flash>"):
                self.assertNotIn(placeholder, full)
            self.assertIn("$1 = 0x1234a55a", full)
            self.assertNotRegex(full, r"DataOk/\s+BssOk")
            self.assertNotRegex(full, r"project/build/flash/\s+Memory\.s")
            # D5/D6/D10/D7 regressions visible in rendered text.
            self.assertNotIn("–gc-sections", full)
            self.assertIn("--gc-sections", full)
            self.assertNotIn("Văn bản · BAI_02_C_TO_ELF.md", full)
            self.assertNotRegex(full, r"MemoryS\s+ections_Init")
            self.assertIn("MemorySections_Init", full)
            outline_titles = {" ".join(plain_title(h["title"]).split()) for h in outline}
            for page in full.split("\f"):
                lines = [ln.strip() for ln in page.splitlines() if ln.strip() and not re.fullmatch(r"[0-9ivxlc]+", ln.strip())]
                if lines:
                    last = " ".join(lines[-1].split())
                    self.assertNotIn(last, outline_titles, f"orphan heading at page bottom: {last!r}")
                    self.assertIsNone(re.match(r"^\d+\.\s+\S", last), f"orphan heading at page bottom: {last!r}")
            # D11: diagram text from SVG is extractable through ToUnicode maps.
            self.assertIn("Ba object và một linker script", full)
            self.assertIn("Đọc kết quả đúng thời điểm", full)
            self.assertNotIn("Overfull", (out / "logs" / "latexmk.log").read_text(encoding="utf-8"))
            tex = (out / "tex" / "lesson.tex").read_text(encoding="utf-8")
            self.assertIn("vspace=0pt", tex)
            self.assertIn("top=2pt,bottom=3pt", tex)
            self.assertIn("commandchars=\\\\\\{\\}", tex)
            self.assertIn(r"\newcommand{\sflabel}[2]{\par\Needspace{3\baselineskip}", tex)
            self.assertGreaterEqual(tex.count("after skip=0.8em"), 2)
            cols = sorted((out / "tex").glob("block*_out.txt.col"))
            self.assertGreaterEqual(len(cols), 2)
            for path in cols[:2]:
                lines = path.read_text(encoding="utf-8").splitlines()
                self.assertTrue(lines)
                self.assertTrue(all(line.startswith(r"\color{sfterminalout}") for line in lines))
            self.assertNotIn(r"formatcom=\color{sfterminalout}", tex)
            # Embedded SVG assets keep their source bytes while the render copy
            # uses the V4 semantic palette.
            original_svg = (FIXTURE / "lesson" / "assets" / "svg" / "h01-chuoi-bien-dich.svg").read_text(encoding="utf-8")
            self.assertIn("#F6F9FC", original_svg)
            svg_blocks = [(i, b) for i, b in enumerate(blocks)
                          if b.get("type") == "diagram" and str(b.get("asset_path", "")).lower().endswith(".svg")]
            self.assertEqual(len(svg_blocks), 5)
            for index, _block in svg_blocks:
                rendered_svg = (out / "tex" / f"block{index:04d}.svg").read_text(encoding="utf-8")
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


class ReplayV7LiveFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = ROOT
        cls.fixture = ROOT / "tests" / "fixtures" / "c_to_elf_v7_live"
        cls.cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        cls.lesson, = inputs.load(cls.fixture / "lesson" / "BAI_02_C_TO_ELF.md", cls.cfg["input"])

    def test_v7_live_fixture_normalizes_links_lists_references_and_warnings(self):
        raw = (self.fixture / "attempt0.raw.txt").read_text(encoding="utf-8")
        blocks = schema.parse_blocks(raw)
        self.assertEqual(len(blocks), 302)
        md = self.lesson.sources[self.lesson.path.name]
        blocks = schema.sanitize_blocks(blocks, self.lesson.sources)
        blocks, warnings = schema.normalize_lesson_blocks(blocks, md, self.lesson.sources)
        self.assertEqual(schema.validate(blocks, self.fixture / "lesson", self.lesson.sources), [])
        self.assertEqual(schema.check_heading_order(blocks, md), [])
        self.assertEqual(len(blocks), 302)  # all 9 source URLs already present; no summary notes in v7
        # Live v7 dangling lead-ins are caught deterministically (5.2 b50 and A.3 b114).
        lead_warnings = schema.lead_in_warnings(blocks)
        self.assertTrue(any("'b50'" in w for w in lead_warnings))
        self.assertTrue(any("'b114'" in w for w in lead_warnings))
        # Relative markdown table links become plain labels; reference markdown links remain
        # external hyperlinks with visible monospace URLs.
        from render.latex import inline, render_text
        self.assertNotIn("[src/main.c](", inline("[src/main.c](project/src/main.c)", breakable=True, show_urls=True))
        ref_cell = inline("[Tài liệu A](https://example.org/a.pdf)", breakable=True, show_urls=True)
        self.assertIn(r"\href{https://example.org/a.pdf}{Tài liệu A}", ref_cell)
        self.assertIn(r"\url{https://example.org/a.pdf}", ref_cell)
        # Collapsed inline numbered/bulleted sequences recover into real lists.
        numbered = render_text("1) Một. 2) Hai. 3) Ba.")
        self.assertIn(r"\begin{enumerate}", numbered)
        self.assertEqual(numbered.count(r"\item "), 3)
        bullets = render_text("Mở đầu: • Một. • Hai. • Ba.")
        self.assertIn(r"\begin{itemize}", bullets)
        self.assertIn("Mở đầu:", bullets)
        self.assertEqual(bullets.count(r"\item "), 3)
        # 9.4's trailing non-item sentence stops the list and becomes its own paragraph.
        b98 = next(b for b in blocks if b.get("id") == "b98")
        rendered_94 = render_text(b98["text"])
        self.assertIn(r"\begin{itemize}", rendered_94)
        self.assertNotIn("Nếu còn thiếu", rendered_94.split(r"\end{itemize}")[0])
        self.assertGreater(rendered_94.index("Nếu còn thiếu"), rendered_94.index(r"\end{itemize}"))


class ReplayV9StartupFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = ROOT / "tests" / "fixtures" / "startup_v9_live"
        cls.cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        cls.lesson, = inputs.load(cls.fixture / "lesson" / "BAI_04_STARTUP.md", cls.cfg["input"])

    def test_v9_startup_fixture_passes_validation_with_skip_warning(self):
        raw = (self.fixture / "attempt0.raw.txt").read_text(encoding="utf-8")
        blocks = schema.parse_blocks(raw)
        self.assertEqual(len(blocks), 198)
        md = self.lesson.sources[self.lesson.path.name]
        blocks = schema.sanitize_blocks(blocks, self.lesson.sources)
        flow = self.cfg["flow"]
        blocks, warnings = schema.normalize_lesson_blocks(
            blocks, md, self.lesson.sources,
            min_summary_words=flow["summary_min_source_words"],
            summary_copy_overlap=flow["summary_copy_overlap"])
        self.assertEqual(len(blocks), 196)
        self.assertEqual(sum(1 for b in blocks if b.get("role") == "summary"), 12)
        self.assertEqual(len(warnings), 4)
        language_warnings = []
        errs = schema.validate(blocks, self.fixture / "lesson", self.lesson.sources,
                               warnings=language_warnings)
        self.assertEqual(errs, [])
        self.assertEqual(schema.check_heading_order(blocks, md), [])
        self.assertTrue(any("'b46'" in w and "language check skipped" in w for w in language_warnings))


class ReplayV8ViGpioFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = ROOT / "tests" / "fixtures" / "vi_gpio_v8_live"
        cls.cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        cls.lesson, = inputs.load(cls.fixture / "lesson" / "lesson.md", cls.cfg["input"])

    def test_v8_vi_gpio_fixture_drops_all_short_chapter_summaries(self):
        raw = (self.fixture / "attempt0.raw.txt").read_text(encoding="utf-8")
        blocks = schema.parse_blocks(raw)
        self.assertEqual(len(blocks), 22)
        md = self.lesson.sources[self.lesson.path.name]
        blocks = schema.sanitize_blocks(blocks, self.lesson.sources)
        flow = self.cfg["flow"]
        blocks, warnings = schema.normalize_lesson_blocks(
            blocks, md, self.lesson.sources,
            min_summary_words=flow["summary_min_source_words"],
            summary_copy_overlap=flow["summary_copy_overlap"])
        self.assertEqual([b["id"] for b in blocks if b.get("role") == "summary"], [])
        self.assertEqual(len(blocks), 16)
        self.assertEqual(len(warnings), 6)
        self.assertTrue(all("summary block" in w and "dropped" in w for w in warnings))
        self.assertTrue(any("sum-chaychuongtrinh" in w and "3-5 bullets" in w for w in warnings))
        self.assertTrue(any("sum-khainiem" in w and "source words" in w for w in warnings))
        self.assertEqual(schema.validate(blocks, self.fixture / "lesson", self.lesson.sources), [])
        self.assertEqual(schema.check_heading_order(blocks, md), [])
        self.assertEqual(len(stages.source_outline(md)), 7)

    def test_bai02_chapter_summary_kept_when_chapter_has_enough_content(self):
        fixture = ROOT / "tests" / "fixtures" / "c_to_elf_v7_live"
        md = (fixture / "lesson" / "BAI_02_C_TO_ELF.md").read_text(encoding="utf-8")
        chapter = "1. Chuẩn bị Terminal và thư mục"
        summary = {"id": "bai02-sum", "type": "note", "provenance": "ai-generated",
                   "role": "summary", "title": f"Tóm tắt: {chapter}",
                   "text": "- Cần nắm công cụ và thư mục làm việc.\n"
                           "- Quy trình chuẩn bị gồm nhiều bước thực hành.\n"
                           "- Kết quả đúng phụ thuộc cấu hình ban đầu."}
        blocks = [
            {"id": "h", "type": "heading", "provenance": "source", "title": chapter, "level": 2},
            summary,
        ]
        flow = self.cfg["flow"]
        kept, warnings = schema.sanitize_summaries(
            blocks, md, {"BAI_02_C_TO_ELF.md": md},
            min_source_words=flow["summary_min_source_words"],
            copy_overlap=flow["summary_copy_overlap"])
        self.assertEqual([b["id"] for b in kept if b.get("role") == "summary"], ["bai02-sum"])
        self.assertEqual(warnings, [])
