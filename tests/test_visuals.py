import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from backends import opencode
from pipeline import contracts, run, schema, scenes, stages
from tests.hermetic import fixture_models_cache

CODING_RULES = stages.load_profile_rules('coding')


def response(doc):
    return '<<<BLOCKS' + json.dumps(doc) + 'BLOCKS>>>'


class VisualFailures(unittest.TestCase):
    def document(self):
        return {'schema_version': 2, 'blocks': [{'id': 'b', 'type': 'theory', 'text': 'Source text', 'provenance': 'source'}],
                'scenes': [{'schema_version': 1, 'id': 's', 'kind': 'scene', 'caption': 'Source text',
                            'block_ids': ['b'], 'provenance': 'ai-inferred', 'entities': [], 'steps': [], 'relations': []}]}

    def gate(self, doc, directory='.'):
        out = {}
        result = stages.validate_response(response(doc), 'Source text', directory,
                                          {'lesson.md': 'Source text'}, {}, document_out=out,
                                          scene_profile=stages.load_scene_profile('coding'), profile_rules=CODING_RULES)
        return out, result

    def test_diagram_rejections_and_block_failures(self):
        base = {'id': 'd', 'type': 'diagram', 'kind': 'reference', 'caption': 'Source text', 'provenance': 'source'}
        for fields in ({'kind': 'unknown'}, {'provenance': None}, {'caption': '<svg>inert</svg>'},
                       {'kind': 'embedded', 'asset_path': '../outside.svg'}, {'x': 42}, {'caption': ''}, {'title': 4}, {'title': 'absent'}, {'level': 'bad'}, {'id': ' '}):
            with self.subTest(fields=fields):
                doc = self.document(); doc['blocks'].append(dict(base, **fields))
                out, (_, errors, warnings, _) = self.gate(doc)
                self.assertEqual(errors, [])
                self.assertEqual(out['blocks'][-1]['kind'], 'reference')
                self.assertNotIn('asset_path', out['blocks'][-1])
                self.assertTrue(any('diagram[1] dropped' in w for w in warnings))
                self.assertEqual(contracts.document_errors(out), [])
        for fields in ({'provenance': None}, {'text': 5}, {'id': ''}):
            doc = self.document(); doc['blocks'][0].update(fields)
            self.assertTrue(self.gate(doc)[1][1])
        doc = self.document(); doc['blocks'].append(dict(base, id='b', kind='bad'))
        self.assertTrue(self.gate(doc)[1][1])  # global block IDs still mandatory

    def test_unsafe_asset_visual_is_dropped(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, 'inert.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"><script/></svg>')
            doc = self.document()
            doc['blocks'].append({'id': 'd', 'type': 'diagram', 'kind': 'embedded', 'asset_path': 'inert.svg',
                                  'caption': 'Source text', 'provenance': 'source'})
            out, (_, errors, warnings, _) = self.gate(doc, directory)
            self.assertEqual(errors, [])
            self.assertEqual(out['blocks'][-1]['kind'], 'reference')
            self.assertTrue(any('security' in w for w in warnings))

    def test_scene_placeholder_ids_repeat_and_do_not_collide(self):
        doc = self.document()
        doc['scenes'].append({'id': 'sf-scene-placeholder-0'})
        out, (_, errors, warnings, _) = self.gate(doc)
        self.assertEqual(errors, [])
        self.assertEqual([s['id'] for s in out['scenes']], ['sf-scene-placeholder-0-1', 'sf-scene-placeholder-1'])
        self.assertEqual(out, self.gate(copy.deepcopy(doc))[0])
        self.assertEqual(out, self.gate(out)[0])
        self.assertEqual(len(warnings), 2)

    def test_new_runs_and_revalidation_match_and_log_warnings(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); lesson = root / 'lesson.md'; lesson.write_text('Source text')
            doc = self.document()
            doc['blocks'].append({'type': 'diagram', 'caption': '<b>bad</b>'})
            with fixture_models_cache(), patch.object(opencode, 'run', return_value={'text': response(doc), 'session_id': 'fake'}), contextlib.redirect_stdout(io.StringIO()):
                first = run.main(lesson, output_root=root / 'out', mode="full")
                second = run.main(lesson, output_root=root / 'out', mode="full")
            with patch.object(opencode, 'run', side_effect=AssertionError('provider forbidden')), contextlib.redirect_stdout(io.StringIO()):
                replay = run.revalidate(first.parent, root / 'out')
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertEqual(first.read_bytes(), replay.read_bytes())
            for p in (first, second, replay):
                summary = json.loads((p.parent / 'summary.json').read_text())
                self.assertTrue(any('scene[0] dropped' in w for w in summary['warnings']))
                self.assertIn('captioned placeholder inserted', (p.parent / 'logs/run.log').read_text())
            self.assertEqual(json.loads((replay.parent / 'summary.json').read_text())['pipeline_requests'], 0)

    def test_diagram_caption_provenance_distinguishes_exact_source_sentence(self):
        source = 'Alpha beta gamma delta.'
        def check(provenance, caption):
            doc = self.document()
            doc['blocks'] = [{'id': 'b', 'type': 'theory', 'text': source, 'provenance': 'source'}]
            doc['scenes'] = []
            doc['blocks'].append({'id': 'd', 'type': 'diagram', 'kind': 'reference',
                                  'caption': caption, 'provenance': provenance})
            out = {}
            _, errors, warnings, _ = stages.validate_response(
                response(doc), source, '.', {'lesson.md': source}, {}, document_out=out,
                scene_profile=stages.load_scene_profile('coding'), profile_rules=CODING_RULES)
            return out, errors, warnings
        out, errors, warnings = check('source', source)
        self.assertEqual(errors, [])
        self.assertEqual(out['blocks'][-1]['caption'], source)
        self.assertEqual(out['blocks'][-1]['provenance'], 'source')
        out, errors, warnings = check('source', 'Alpha gamma.')
        self.assertEqual(errors, [])
        self.assertEqual(out['blocks'][-1]['caption'], 'Illustration unavailable.')
        self.assertEqual(out['blocks'][-1]['provenance'], 'ai-generated')
        self.assertTrue(any('source diagram caption must be an exact source sentence' in w
                            for w in warnings))
        out, errors, warnings = check('ai-inferred', 'Alpha gamma.')
        self.assertEqual(errors, [])
        self.assertEqual(out['blocks'][-1]['caption'], 'Alpha gamma.')
        self.assertFalse(any('source diagram caption' in w for w in warnings))

    def test_exact_source_sentence_ignores_markup_on_both_sides(self):
        # Regression from the source-fidelity property hunt: a caption quoting a
        # source line VERBATIM kept its backticks on the target side while the
        # source side was markup-stripped, so the exact match could never hold.
        marked = 'Chạy lệnh `gcc -c main.c` để tạo object file.\n'
        sources = {'lesson.md': marked}
        self.assertTrue(schema.exact_source_sentence(marked, sources))
        self.assertTrue(schema.exact_source_sentence(
            'Chạy lệnh gcc -c main.c để tạo object file.', sources))
        # Restating or combining prose still does not count as an exact quote.
        self.assertFalse(schema.exact_source_sentence(
            'Sơ đồ: chạy lệnh gcc để tạo object file.', sources))
        out = {}
        doc = self.document()
        doc['blocks'] = [
            {'id': 'b', 'type': 'theory', 'text': marked, 'provenance': 'source'},
            {'id': 'd', 'type': 'diagram', 'kind': 'reference', 'provenance': 'source',
             'caption': marked}]
        doc['scenes'] = []
        _, errors, warnings, _ = stages.validate_response(
            response(doc), marked, '.', sources, {}, document_out=out,
            scene_profile=stages.load_scene_profile('coding'), profile_rules=CODING_RULES)
        self.assertEqual(errors, [])
        self.assertFalse(any('source diagram caption' in w for w in warnings))
