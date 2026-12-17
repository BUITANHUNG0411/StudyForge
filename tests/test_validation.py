import tempfile, unittest
from pathlib import Path
from unittest import mock
from pipeline import schema, stages

SRC = {"lesson.md": "# T\n## A\n```python\nx = 1\n    y = 2\n```\n```bash\n$ ls\n```\n"}
MD = SRC["lesson.md"]


def blk(**k):
    b = {"id": "a", "type": "theory", "provenance": "source", "text": "hi"}
    b.update(k)
    return b


class Validation(unittest.TestCase):
    def v(self, *blocks):
        return schema.validate(list(blocks), Path("."), SRC)

    def test_valid_and_types(self):
        self.assertEqual(self.v(blk()), [])
        self.assertTrue(self.v(blk(text=5)))
        self.assertTrue(self.v(blk(id=7)))
        self.assertTrue(self.v(blk(id="")))
        self.assertTrue(self.v(blk(), blk()))
        self.assertTrue(self.v(blk(title=3)))

    def test_table_cells(self):
        t = {"id": "t", "type": "table", "provenance": "source", "header": ["a"], "rows": [["1"]]}
        self.assertEqual(self.v(t), [])
        self.assertTrue(self.v(dict(t, rows=[[1]])))
        self.assertTrue(self.v(dict(t, rows="x")))

    def test_code_indentation_verbatim(self):
        c = {"id": "c", "type": "code", "provenance": "source", "lang": "python",
             "source_file": "lesson.md", "text": "x = 1\n    y = 2"}
        self.assertEqual(self.v(c), [])
        self.assertTrue(self.v(dict(c, text="x = 1\ny = 3")))

    def test_unknown_title(self):
        self.assertTrue(schema.check_heading_order([blk(title="Nope")], MD))
        self.assertEqual(schema.check_heading_order([blk(title="A")], MD), [])


class Retry(unittest.TestCase):
    def run_gate(self, replies):
        calls = []
        def fake(msg, **kw):
            calls.append(msg)
            return {"text": replies[min(len(calls), len(replies)) - 1], "session_id": f"s{len(calls)}", "context_window": 1}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(stages.backend, "run", fake):
            try:
                stages.stage2_and_gate("M", MD, "", Path(d), SRC, {"flow": {"stage2_timeout_s": 1}}, "s0", Path(d), print)
            except RuntimeError as e:
                return calls, str(e)
        return calls, None

    def test_repeated_errors_stop_early(self):
        bad = '<<<BLOCKS\n{"blocks": [{"id": "a", "type": "bogus"}]}\nBLOCKS>>>'
        calls, err = self.run_gate([bad])
        self.assertEqual(len(calls), 2)
        self.assertIn("repeated unchanged", err)

    def test_changing_errors_exhaust(self):
        rs = ['<<<BLOCKS\n{"blocks": [{"id": "a", "type": "b%d"}]}\nBLOCKS>>>' % i for i in range(5)]
        calls, err = self.run_gate(rs)
        self.assertEqual(len(calls), 4)
        self.assertIn("failed after 3", err)


class Boundaries(unittest.TestCase):
    def test_excerpt_bounded(self):
        md = "# T\n" + "".join(f"## Heading {i}\n" for i in range(2000))
        with tempfile.TemporaryDirectory() as d:
            ex = stages.excerpt(md, Path(d), (), 500)
        self.assertLessEqual(len(ex), 500)
        self.assertIn("Code fence languages", ex)

    def test_leak_threshold(self):
        src = {"l.md": "one two three four five six seven eight"}
        with self.assertRaises(RuntimeError):
            stages.leak_check("x one two three four five y", src, 5)
        stages.leak_check("x one two three four y", src, 5)

    def test_redaction(self):
        from pipeline.run import redact
        self.assertNotIn("sk-abcdefgh12345", redact("fail sk-abcdefgh12345 now"))
        self.assertNotIn("hunter2", redact("password: hunter2"))
        self.assertEqual(redact("plain text"), "plain text")

    def test_terminal_source_output_must_be_verbatim(self):
        t = {"id": "t", "type": "terminal", "provenance": "source", "shell": "bash",
             "input": "ls", "output": "invented"}
        errs = schema.validate([t], Path("."), SRC)
        self.assertTrue(any("output" in e for e in errs))
