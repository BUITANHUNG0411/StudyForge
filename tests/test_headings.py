import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from backends import opencode
from pipeline import headings, run, schema, stages
from tests.hermetic import fixture_models_cache

CODING_RULES = stages.load_profile_rules('coding')


class HeadingRestoration(unittest.TestCase):
    def block(self, title, level, id='b', type='theory'):
        b = {'id': id, 'type': type, 'title': title, 'level': level, 'provenance': 'source'}
        if type == 'theory':
            b['text'] = 'source text'
        return b

    def test_missing_ancestors_order_collision_and_idempotence(self):
        md = '# Doc\n## Parent\n#### Child\nsource text\n'
        blocks = [self.block('Child', 4, 'sf-heading-0')]
        out, warnings = headings.restore(blocks, md)
        self.assertEqual([b['title'] for b in out], ['Doc', 'Parent', 'Child'])
        self.assertEqual([b['id'] for b in out], ['sf-heading-0-1', 'sf-heading-1', 'sf-heading-0'])
        self.assertEqual([b['provenance'] for b in out], ['source'] * 3)
        self.assertEqual(len(warnings), 2)
        self.assertEqual(headings.restore(blocks, md), (out, warnings))
        self.assertEqual(headings.restore(out, md), (out, []))
        self.assertEqual(out[-1], blocks[0])

    def test_duplicate_titles_remain_distinct(self):
        md = '# Doc\n## A\n### Child\n## A\n### Child\n'
        blocks = [self.block('Child', 3, 'h1', 'heading'), self.block('Child', 3, 'h2', 'heading')]
        out, warnings = headings.restore(blocks, md)
        self.assertEqual([b['title'] for b in out], ['Doc', 'A', 'Child', 'A', 'Child'])
        self.assertEqual(len({b['id'] for b in out}), 5)
        self.assertEqual(headings.restore(out, md), (out, []))
        self.assertEqual(schema.check_heading_order(out, md), [])

    def test_no_invention_reordering_or_fenced_headings(self):
        md = '# Doc\n## A\n```sh\n## Fake\n```\n## B\n'
        for blocks in ([self.block('B', 2), self.block('A', 2, 'a')],
                       [self.block('Fake', 2)], [self.block('A', 3)]):
            self.assertEqual(headings.restore(blocks, md), (blocks, []))
            self.assertTrue(schema.check_heading_order(blocks, md))
        out, _ = headings.restore([self.block('B', 2)], md)
        self.assertEqual([b['title'] for b in out], ['Doc', 'B'])  # no invented missing leaf content

    def test_rejected_visual_does_not_block_parent_restoration(self):
        md = '# Doc\n## Parent\n### Child\nsource text\n'
        doc = {'blocks': [self.block('Child', 3),
                          {'id': 'd', 'type': 'diagram', 'kind': 'reference', 'title': 'absent',
                           'caption': 'source text', 'provenance': 'source'}]}
        raw = '<<<BLOCKS' + json.dumps(doc) + 'BLOCKS>>>'
        blocks, errors, warnings, _ = stages.validate_response(raw, md, '.', {'lesson.md': md}, {},
                                        scene_profile=stages.load_scene_profile('coding'), profile_rules=CODING_RULES)
        self.assertEqual(errors, [])
        self.assertEqual([b.get('title') for b in blocks], ['Doc', 'Parent', 'Child', None])
        self.assertEqual(sum('missing parent' in w for w in warnings), 2)
        self.assertTrue(any('diagram[1] dropped' in w for w in warnings))
        self.assertEqual(stages.validate_response(raw, md, '.', {'lesson.md': md}, {},
                                        scene_profile=stages.load_scene_profile('coding'), profile_rules=CODING_RULES)[0], blocks)

    def test_new_run_and_revalidation_stable_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); lesson = root / 'lesson.md'
            lesson.write_text('# Doc\n## Parent\n### Child\nsource text\n')
            doc = {'blocks': [self.block('Child', 3)]}
            raw = '<<<BLOCKS' + json.dumps(doc) + 'BLOCKS>>>'
            with fixture_models_cache(), patch.object(opencode, 'run', return_value={'text': raw, 'session_id': 'fake'}), contextlib.redirect_stdout(io.StringIO()):
                first = run.main(lesson, output_root=root / 'out', mode="full")
                second = run.main(lesson, output_root=root / 'out', mode="full")
            with patch.object(opencode, 'run', side_effect=AssertionError('no provider')), contextlib.redirect_stdout(io.StringIO()):
                replay = run.revalidate(first.parent, root / 'out')
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertEqual(first.read_bytes(), replay.read_bytes())
            blocks = json.loads(first.read_text())['blocks']
            self.assertEqual([b['id'] for b in blocks], ['b1', 'b2', 'b3'])
            for path in (first, second, replay):
                summary = json.loads((path.parent / 'summary.json').read_text())
                self.assertEqual(sum('restored from source (missing parent)' in w for w in summary['warnings']), 2)
