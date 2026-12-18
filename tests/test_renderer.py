"""Native containment and renderer integrity regression checks."""
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from render.latex import Renderer, esc
from render.process import run

ROOT = Path(__file__).resolve().parents[1]


class NativeBoundary(unittest.TestCase):
    def test_private_filesystem_and_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run(['/usr/bin/env'], directory, 5)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('API_KEY', result.stdout)
            result = run(['/usr/bin/test', '!', '-e', str(Path.home())], directory, 5)
            self.assertEqual(result.returncode, 0)

    def test_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(subprocess.TimeoutExpired):
                run(['/usr/bin/sleep', '10'], directory, 0.1)

    def test_actual_pdf_and_manifest(self):
        blocks = [dict(id='../untrusted', type='code', provenance='ai-generated', lang='python',
                       text='# Tiếng Việt\n    value = 1  \n\n')]
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            renderer = Renderer(blocks, out, out, cfg, 'vi')
            pdf = renderer.build('Kiểm tra tiếng Việt')
            self.assertTrue(pdf.is_file())
            self.assertEqual((out/'tex/block0000.txt').read_text(), blocks[0]['text'])
            self.assertEqual(renderer.manifest[0]['id'], '../untrusted')
            self.assertTrue(renderer.manifest[0]['badged'])
            text = subprocess.run(['pdftotext', str(pdf), '-'], capture_output=True, text=True, check=True).stdout
            self.assertIn('Do AI tạo, chưa kiểm chứng', text)
            self.assertNotIn('AI-generated', text)
            self.assertIn('value = 1', text)

    def test_vietnamese_provenance_marker_is_fully_localized(self):
        from render.latex import LABELS
        self.assertEqual(LABELS['vi']['marker'], 'Do AI tạo, chưa kiểm chứng')
        self.assertNotIn('AI-generated', LABELS['vi']['marker'])
        self.assertEqual(LABELS['en']['marker'], 'AI-generated, unverified')

    def test_colored_verbatim_sets_colour_each_line_and_keeps_artifact(self):
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            renderer = Renderer([], out, out, cfg, 'vi')
            text = 'a {x}\\y\nsecond'
            command = renderer._verbatim_command('term.txt', text, color='sfterminalout')
            self.assertEqual((out / 'tex' / 'term.txt').read_text(), text)
            colored = (out / 'tex' / 'term.txt.col').read_text()
            self.assertIn(r'\color{sfterminalout}a \{x\}\textbackslash{}y', colored)
            self.assertIn(r'\color{sfterminalout}second', colored)
            self.assertIn('commandchars=\\\\\\{\\}', command)
            self.assertIn('term.txt.col', command)

    def test_svg_semantic_recolor_keeps_technical_content(self):
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            renderer = Renderer([], out, out, cfg, 'vi')
            svg = ('<svg><rect fill="#F6F9FC" stroke="#7F93A8"/>'
                   '<path fill="#426B94" marker-end="url(#arrow)"/>'
                   '<text fill="#1F2933">main.o → firmware.elf</text></svg>')
            recolored = renderer._recolor_svg(svg)
            self.assertIn('fill="#E8EEF6"', recolored)
            self.assertIn('stroke="#64748B"', recolored)
            self.assertIn('fill="#2563EB"', recolored)
            self.assertIn('fill="#1E293B"', recolored)
            self.assertIn('main.o → firmware.elf', recolored)
            self.assertNotIn('#F6F9FC', recolored)

    def test_escaping(self):
        for character in '$%&#_{}':
            self.assertEqual(esc(character), '\\' + character)

    def test_dash_and_quote_ligatures_do_not_corrupt_identifiers(self):
        escaped = esc('--gc-sections --- ``x\'\' !`')
        self.assertIn('{-}{-}gc-sections', escaped)
        self.assertIn('{-}{-}{-}', escaped)
        self.assertNotIn('--', escaped)
        self.assertNotIn('``', escaped)
        self.assertNotIn("''", escaped)

    def test_identifier_breaks_only_at_separator_boundaries(self):
        from render.latex import esc_breakable, inline
        broken = esc_breakable('MemorySections_Init project/src/Memory.c')
        self.assertIn(r'MemorySections\_\allowbreak{}Init', broken)
        self.assertNotIn(r'MemoryS\allowbreak', broken)
        self.assertIn(r'project/\allowbreak{}src/\allowbreak{}Memory.c', broken)
        self.assertNotIn(r'Memory.\allowbreak{}c', broken)
        underscores = esc_breakable('__data_load__')
        self.assertNotIn(r'\_\allowbreak{}\_', underscores)
        self.assertIn(r'\_\allowbreak{}data', underscores)
        # Running prose/inline code never gets identifier break opportunities.
        prose = inline('Run `MemorySections_Init` and project/src/Memory.c here')
        self.assertNotIn(r'\allowbreak', prose)
        self.assertNotIn(r'MemoryS\allowbreak', prose)

    def test_table_uses_one_family_and_escaped_identifiers(self):
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            renderer = Renderer([], out, out, cfg, 'vi')
            table = renderer._table({
                'id': 't', 'type': 'table', 'provenance': 'source',
                'header': ['Cờ', 'MemorySections_Init'],
                'rows': [['`--gc-sections` / KEEP', 'Giữ vector']]})
            self.assertTrue(table.startswith(r'{\sffamily'))
            self.assertIn(r'\textcolor{sfheading}{\bfseries', table)
            self.assertNotIn(r'\sffamily\bfseries', table)
            self.assertIn(r'{-}{-}gc-sections', table)
            self.assertIn(r'MemorySections\_\allowbreak{}Init', table)

    def test_terminal_marker_is_on_output_part_only_and_non_linux_flagged(self):
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            renderer = Renderer([], out, out, cfg, 'vi')
            generated = {'id': 'g', 'type': 'terminal', 'provenance': 'ai-generated',
                         'shell': 'sh', 'input': 'ls', 'output': 'file.txt'}
            tex = renderer.block(dict(generated))
            self.assertIn(r'\begin{sfterminalboxu}{sh}', tex)
            marker_at = tex.index('Do AI tạo, chưa kiểm chứng')
            self.assertGreater(marker_at, tex.index('sfterminalout'))
            self.assertTrue(renderer.manifest[0]['badged'])
            source = dict(generated, provenance='source', id='s', output='')
            tex = renderer.block(dict(source))
            self.assertNotIn('Do AI tạo, chưa kiểm chứng', tex)
            self.assertFalse(renderer.manifest[1]['badged'])
            win = {'id': 'w', 'type': 'terminal', 'provenance': 'source', 'shell': 'sh',
                   'input': 'cd "/c/project"', 'output': ''}
            tex = renderer.block(dict(win))
            self.assertIn('Cần kiểm chứng', tex)

    def test_terminal_unknown_output_is_neutral_and_known_empty_says_no_output(self):
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            renderer = Renderer([], out, out, cfg, 'vi')
            unknown = {'id': 'u', 'type': 'terminal', 'provenance': 'source', 'shell': 'sh',
                       'input': 'pwd', 'output': '', 'output_state': 'unknown'}
            tex = renderer.block(dict(unknown))
            self.assertIn('Chạy lệnh để xem đầu ra', tex)
            self.assertNotIn('(không có đầu ra)', tex)
            self.assertNotIn(r'\sflabel{sfterminalout}', tex)
            known = dict(unknown, id='k', input='mkdir -p build', output_state='known_empty')
            tex = renderer.block(dict(known))
            self.assertIn('(không có đầu ra)', tex)
            self.assertIn(r'\begin{minipage}{\linewidth}', tex)
            self.assertRegex(tex, r'minipage\}\{\\linewidth\}.*Đầu ra.*\(không có đầu ra\)')
            inferred = dict(unknown, id='i')
            inferred.pop('output_state')
            tex = renderer.block(dict(inferred))
            self.assertIn('Chạy lệnh để xem đầu ra', tex)
            self.assertNotIn('(không có đầu ra)', tex)
            inferred_known = dict(inferred, input='mkdir -p build')
            tex = renderer.block(dict(inferred_known))
            self.assertIn('(không có đầu ra)', tex)

    def test_code_header_hides_redundant_lesson_source_label(self):
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            (out / 'meta.json').write_text('{"lesson":"lesson.md"}')
            renderer = Renderer([], out, out, cfg, 'vi')
            same = {'id': 'c1', 'type': 'code', 'provenance': 'source', 'lang': 'c',
                    'source_file': 'lesson.md', 'text': 'int x;'}
            tex = renderer.block(dict(same))
            self.assertNotIn('lesson.md', tex)
            self.assertIn(r'\begin{sfcodeboxu}{C}', tex)
            other = dict(same, id='c2', source_file='project/src/Memory.h')
            tex = renderer.block(dict(other))
            self.assertIn('project/src/Memory.h', tex)

    def test_markdown_links_lists_and_summary_box(self):
        from render.latex import inline, render_text
        self.assertEqual(inline("[src/main.c](project/src/main.c)"), "src/main.c")
        self.assertEqual(inline("[Memory.h](project/src/Memory.h)"), "Memory.h")
        external = inline("[GCC](https://gcc.gnu.org/onlinedocs/gcc/)")
        self.assertIn(r"\href{https://gcc.gnu.org/onlinedocs/gcc/}{GCC}", external)
        self.assertNotIn("[GCC](", external)
        linked_list = render_text("- [Tài liệu](https://example.org/a.pdf): mô tả")
        self.assertIn(r"\href{https://example.org/a.pdf}{Tài liệu}", linked_list)
        self.assertIn(r"\url{https://example.org/a.pdf}", linked_list)
        table_link = inline("[Tài liệu](https://example.org/a.pdf)", breakable=True, show_urls=True)
        self.assertIn(r"\href{https://example.org/a.pdf}{Tài liệu}", table_link)
        self.assertIn(r"\url{https://example.org/a.pdf}", table_link)
        bullets = render_text("- Một\n- Hai\n\nĐoạn sau.")
        self.assertIn(r"\begin{itemize}", bullets)
        self.assertEqual(bullets.count(r"\item "), 2)
        numbered = render_text("1. Một\n2. Hai")
        self.assertIn(r"\begin{enumerate}", numbered)
        collapsed_numbered = render_text("1) Một. 2) Hai. 3) Ba.")
        self.assertIn(r"\begin{enumerate}", collapsed_numbered)
        self.assertEqual(collapsed_numbered.count(r"\item "), 3)
        start_five = render_text("5) Năm. 6) Sáu.")
        self.assertIn(r"\setcounter{enumi}{4}", start_five)
        collapsed_bullets = render_text("Mở đầu: • Một. • Hai. • Ba.")
        self.assertIn(r"\begin{itemize}", collapsed_bullets)
        self.assertIn("Mở đầu:", collapsed_bullets)
        self.assertEqual(collapsed_bullets.count(r"\item "), 3)
        trailing = render_text("Mở đầu: • Một. • Hai. • Ba. Nếu còn thiếu một điểm, quay lại.")
        self.assertIn(r"\item Ba.", trailing)
        self.assertNotIn("Nếu còn thiếu", trailing.split(r"\end{itemize}")[0])
        self.assertGreater(trailing.index("Nếu còn thiếu"), trailing.index(r"\end{itemize}"))
        inline_code_list = render_text("- Chạy `pwd` rồi `ls`\n- Mục thường")
        self.assertIn(r"{\RaggedRight", inline_code_list)
        self.assertNotIn(r"\RaggedRight", render_text("- Mục thường"))
        self.assertNotIn(r"\RaggedRight", render_text("Đoạn văn thường."))
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            renderer = Renderer([], out, out, cfg, 'vi')
            summary = {'id': 's', 'type': 'note', 'provenance': 'ai-generated', 'role': 'summary',
                       'title': 'Tóm tắt: Chương', 'text': '- Một\n- Hai\n- Ba'}
            tex = renderer.block(dict(summary))
            self.assertIn(r'\begin{sfsummarybox}{Tóm tắt nhanh', tex)
            self.assertIn(r"\RaggedRight", tex)
            self.assertNotIn('Tóm tắt: Chương', tex)
            self.assertNotIn('breakable', tex)
            self.assertEqual(tex.count('Do AI tạo, chưa kiểm chứng'), 1)
            self.assertIn(r'\begin{itemize}', tex)
            self.assertTrue(renderer.manifest[0]['badged'])
            single = {'id': 'o', 'type': 'terminal', 'provenance': 'source', 'shell': 'sh',
                      'input': 'ls', 'output': 'one line only'}
            tex = renderer.block(dict(single))
            self.assertRegex(tex, r'minipage\}\{\\linewidth\}.*Đầu ra.*o_out\.txt\.col')
            self.assertEqual((out / 'tex' / 'o_out.txt').read_text(encoding='utf-8'), 'one line only')

    def test_missing_image_placeholder_label_is_localized(self):
        from render.latex import LABELS
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        self.assertIn('image not available; reference only', LABELS['en']['image_unavailable'])
        self.assertNotIn('image not available; reference only', LABELS['vi']['image_unavailable'])
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            diagram = {'id': 'd', 'type': 'diagram', 'provenance': 'source',
                       'kind': 'reference', 'caption': 'Ảnh minh họa'}
            vi = Renderer([], out / 'vi', out / 'vi', cfg, 'vi')
            tex_vi = vi.block(dict(diagram))
            self.assertIn(LABELS['vi']['image_unavailable'], tex_vi)
            self.assertNotIn('image not available; reference only', tex_vi)
            en = Renderer([], out / 'en', out / 'en', cfg, 'en')
            tex_en = en.block(dict(diagram))
            self.assertIn('image not available; reference only', tex_en)

    def test_summary_titles_never_become_headings_or_bookmarks(self):
        from pipeline import schema, stages
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        fixture = ROOT / 'tests' / 'fixtures' / 'vi_gpio_v8_live'
        md = (fixture / 'lesson' / 'lesson.md').read_text(encoding='utf-8')
        blocks = schema.parse_blocks((fixture / 'attempt0.raw.txt').read_text(encoding='utf-8'))
        self.assertTrue(any(b.get('role') == 'summary' and b.get('title', '').startswith('Tóm tắt:')
                            for b in blocks))
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            (out / 'meta.json').write_text('{"lesson":"lesson.md"}', encoding='utf-8')
            renderer = Renderer(blocks, fixture / 'lesson', out, cfg, 'vi', lambda _m: None,
                                source_outline=stages.source_outline(md))
            pdf = renderer.build('Bài 1: Điều khiển LED bằng GPIO')
            full = subprocess.run(['pdftotext', '-layout', str(pdf), '-'], capture_output=True,
                                  text=True, check=True).stdout
            self.assertIn('Tóm tắt nhanh', full)
            self.assertNotIn('Tóm tắt:', full)
            try:
                from pypdf import PdfReader
            except ImportError:
                return
            reader = PdfReader(str(pdf))
            flat = []
            def walk(items):
                for item in items:
                    if isinstance(item, list):
                        walk(item)
                    else:
                        flat.append(str(item.title))
            walk(reader.outline)
            self.assertEqual(flat, [h['title'] for h in stages.source_outline(md)])
            self.assertEqual(len(flat), 7)

    def test_top_level_heading_minimum_needspace(self):
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            renderer = Renderer([], out, out, cfg, 'vi')
            tex = renderer._emit_heading('10. Xử lý lỗi', 2, 4)
            self.assertIn(r'\Needspace{12\baselineskip}', tex)


    def test_duplicate_headings_render_distinct_bookmarks_and_toc_links(self):
        from pipeline import stages
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        md = "# Tài liệu\n## Mục\n### Mục\nNội dung một.\n## Mục\n### Mục\nNội dung hai.\n"
        blocks = [
            {"id": "b0", "type": "theory", "provenance": "source", "title": "Tài liệu", "text": "Mở đầu."},
            {"id": "b1", "type": "theory", "provenance": "source", "title": "Mục", "text": "Một."},
            {"id": "b2", "type": "theory", "provenance": "source", "title": "Mục", "text": "Hai."},
            {"id": "b3", "type": "theory", "provenance": "source", "title": "Mục", "text": "Ba."},
            {"id": "b4", "type": "theory", "provenance": "source", "title": "Mục", "text": "Bốn."},
        ]
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            renderer = Renderer(blocks, out, out, cfg, 'vi', source_outline=stages.source_outline(md))
            pdf = renderer.build('Tài liệu')
            try:
                from pypdf import PdfReader
            except ImportError:
                return
            reader = PdfReader(str(pdf))
            flat = []
            def walk(items, depth=0):
                for item in items:
                    if isinstance(item, list):
                        walk(item, depth + 1)
                    else:
                        flat.append((depth, str(item.title)))
            walk(reader.outline)
            self.assertEqual(flat, [(0, 'Tài liệu'), (1, 'Mục'), (2, 'Mục'), (1, 'Mục'), (2, 'Mục')])
            named = reader.named_destinations
            internal = 0
            for page in reader.pages:
                for annot in page.get('/Annots') or []:
                    obj = annot.get_object()
                    action = obj.get('/A')
                    if obj.get('/Subtype') == '/Link' and action and action.get('/S') == '/GoTo':
                        self.assertIn(str(action['/D']), named)
                        internal += 1
            self.assertGreaterEqual(internal, 4)

    def test_diagram_retry_fallback(self):
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        with tempfile.TemporaryDirectory() as directory:
            renderer = Renderer([], directory, directory, cfg, 'vi')
            renderer.fontpre = ''
            block = dict(id='safe', kind='tikz', caption='Sơ đồ', tikz='invalid')
            with patch('render.latex.run', return_value=subprocess.CompletedProcess([], 1, 'failure', '')) as native:
                result = renderer.diagram(block)
            self.assertEqual(native.call_count, 2)
            self.assertIn('placeholder', result)
            self.assertTrue((Path(directory)/'tex/tikz_safe/attempt1.log').is_file())

    def test_syntax_highlight_is_local_and_escaped(self):
        from render.latex import highlight_text
        out = highlight_text('int x = "\\input{/etc/passwd}"; // hai  khoang\n', 'c')
        self.assertIn(r'\SFtok{', out)
        self.assertNotIn(r'\input{', out)
        self.assertNotIn(r'\write18', out)
        self.assertIn('  ', out)  # whitespace runs stay outside colour macros
        self.assertIsNone(highlight_text('plain', 'text'))

    def test_build_timeout_keeps_diagnostic(self):
        cfg = tomllib.loads((ROOT / 'config.toml').read_text())
        with tempfile.TemporaryDirectory() as directory:
            renderer = Renderer([], directory, directory, cfg, 'vi')
            with patch('render.latex.run', side_effect=subprocess.TimeoutExpired('fixture', 1)):
                with self.assertRaisesRegex(RuntimeError, 'LaTeX build failed'):
                    renderer.build('Test')
            self.assertTrue((Path(directory)/'logs/latexmk.log').is_file())
            self.assertFalse((Path(directory)/'lesson.pdf').exists())
