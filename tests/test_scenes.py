import copy
import json
from pathlib import Path
import unittest

from pipeline import contracts, scenes, stages

FIXTURE = Path(__file__).parent / 'fixtures/scenes'
SOURCE = (FIXTURE / 'lesson.md').read_text(encoding='utf-8')


class SceneValidation(unittest.TestCase):
    def setUp(self):
        self.scene = json.loads((FIXTURE / 'vocabulary.json').read_text())
        self.limits = stages.effective_config({})['scene']

    def errors(self, scene=None, limits=None):
        return scenes.validate(scene or self.scene, {'lesson.md': SOURCE}, limits or self.limits)

    def gate(self, scene, cfg=None):
        doc = {'schema_version': 2, 'blocks': [{'id': 'b', 'type': 'theory', 'text': SOURCE, 'provenance': 'source'}], 'scenes': [scene]}
        out = {}
        result = stages.validate_response('<<<BLOCKS'+json.dumps(doc)+'BLOCKS>>>', SOURCE, '.', {'lesson.md': SOURCE}, cfg or {}, document_out=out)
        self.assertEqual(result[1], [])
        return out, result[2]

    def test_all_vocabulary_and_actions_have_fixture_coverage(self):
        self.assertEqual(self.errors(), [])
        self.assertEqual({e['kind'] for e in self.scene['entities']}, contracts.enum('entity', 'kind', scene=True))
        self.assertEqual({r['kind'] for r in self.scene['relations']}, contracts.enum('relation', 'kind', scene=True))
        self.assertEqual({a['action'] for s in self.scene['steps'] for a in s['actions']}, contracts.enum('action', 'action', scene=True))
        out, warnings = self.gate(self.scene)
        self.assertEqual(warnings, [])
        self.assertEqual(out['scenes'][0], self.scene)
        self.assertEqual(out, self.gate(self.scene)[0])

    def test_source_fidelity_and_markup_rejections(self):
        for key, value in [('label', 'not_in_source'), ('value', '999999'), ('value', '0x2468'),
                           ('label', 'r10'), ('label', 'missing.c'), ('label', 'gcc -c firmware.elf'),
                           ('label', '<svg/>'), ('label', '**Data**'), ('value', '1')]:
            with self.subTest(key=key, value=value):
                invalid = copy.deepcopy(self.scene); invalid['entities'][0][key] = value
                self.assertTrue(self.errors(invalid))
                out, warnings = self.gate(invalid)
                self.assertEqual(out['scenes'][0]['kind'], 'placeholder')
                self.assertTrue(warnings)
        invalid = copy.deepcopy(self.scene)
        invalid['steps'][1]['actions'][1]['value'] = '0xFADE'
        self.assertTrue(self.errors(invalid))

    def test_captions_and_provenance(self):
        for caption in ('Data 99999', 'r10 Data', 'missing.c', 'gcc -c firmware.elf', '<b>Data</b>'):
            with self.subTest(caption=caption):
                invalid = copy.deepcopy(self.scene)
                invalid['steps'][0].update(caption=caption, provenance='ai-generated')
                invalid['provenance'] = 'ai-generated'
                self.assertTrue(self.errors(invalid))
        valid = copy.deepcopy(self.scene)
        valid['steps'][0].update(caption='Data becomes 0x2468ACE0.', provenance='ai-generated')
        valid['provenance'] = 'ai-generated'
        self.assertEqual(self.errors(valid), [])
        valid['provenance'] = 'ai-inferred'
        self.assertTrue(self.errors(valid))
        for part in ('scene', 'entity', 'relation', 'step'):
            invalid = copy.deepcopy(self.scene)
            item = invalid if part == 'scene' else invalid[{'entity': 'entities', 'relation': 'relations', 'step': 'steps'}[part]][0]
            item.pop('provenance')
            self.assertTrue(self.errors(invalid))
            self.assertEqual(self.gate(invalid)[0]['scenes'][0]['kind'], 'placeholder')
        for part in ('relations', 'steps'):
            invalid = copy.deepcopy(self.scene); invalid[part][0]['provenance'] = 'source'
            self.assertTrue(self.errors(invalid))

    def test_unknown_kinds_references_fields_and_lifecycle(self):
        changes = [lambda s: s['entities'][0].update(kind='unknown'),
                   lambda s: s['relations'][0].update(kind='unknown'),
                   lambda s: s['relations'][0].update(to='missing'),
                   lambda s: s['steps'][0]['actions'][0].update(target='missing'),
                   lambda s: s['steps'][0]['actions'][0].update(action='draw'),
                   lambda s: s['steps'][0]['actions'][0].update(action='highlight'),
                   lambda s: s['steps'][0]['actions'].reverse(),
                   lambda s: s['steps'][2]['actions'].reverse(),
                   lambda s: s['entities'][1].update(id='e0'),
                   lambda s: s['steps'][1]['actions'][1].update(target='r0'),
                   lambda s: s['steps'][0].pop('caption')]
        for mutate in changes:
            invalid = copy.deepcopy(self.scene); mutate(invalid)
            self.assertTrue(self.errors(invalid))
            self.assertEqual(self.gate(invalid)[0]['scenes'][0]['kind'], 'placeholder')
        for forbidden in ('coordinates', 'size', 'angle', 'color', 'style', 'icon', 'svg', 'css'):
            invalid = copy.deepcopy(self.scene); invalid['entities'][0][forbidden] = 'inert'
            self.assertTrue(self.errors(invalid))
        invalid = copy.deepcopy(self.scene); invalid['block_ids'] = ['missing']
        self.assertEqual(self.gate(invalid)[0]['scenes'][0]['block_ids'], [])

    def test_all_limits_at_boundary_and_over(self):
        metrics = {'max_entities_per_scene': len(self.scene['entities']),
                   'max_relations_per_scene': len(self.scene['relations']),
                   'max_steps_per_scene': len(self.scene['steps']),
                   'max_actions_per_step': max(len(s['actions']) for s in self.scene['steps']),
                   'max_label_length': max(len(e['label']) for e in self.scene['entities']),
                   'max_caption_length': max(len(s['caption']) for s in self.scene['steps']),
                   'max_value_length': len('0x2468ACE0')}
        for key, boundary in metrics.items():
            with self.subTest(limit=key):
                self.assertEqual(self.errors(limits=dict(self.limits, **{key: boundary})), [])
                self.assertTrue(self.errors(limits=dict(self.limits, **{key: boundary - 1})))
                out, warnings = self.gate(self.scene, {'scene': {key: boundary - 1}})
                self.assertEqual(out['scenes'][0]['kind'], 'placeholder')
                self.assertTrue(warnings)
        self.assertEqual(scenes.validate(self.scene, {'lesson.md': SOURCE}, self.limits,
                                        occurrence=self.limits['max_scenes_per_lesson'] - 1), [])
        self.assertTrue(scenes.validate(self.scene, {'lesson.md': SOURCE}, self.limits,
                                       occurrence=self.limits['max_scenes_per_lesson']))

    def test_scene_count_degrades_excess_and_noncanonical_placeholders(self):
        second = copy.deepcopy(self.scene); second['id'] = 'second'
        doc = {'schema_version': 2, 'blocks': [{'id': 'b', 'type': 'theory', 'text': SOURCE, 'provenance': 'source'}],
               'scenes': [self.scene, second]}
        out = {}
        _, errors, warnings, _ = stages.validate_response('<<<BLOCKS'+json.dumps(doc)+'BLOCKS>>>',
            SOURCE, '.', {'lesson.md': SOURCE}, {'scene': {'max_scenes_per_lesson': 1}}, document_out=out)
        self.assertEqual(errors, [])
        self.assertEqual([s['kind'] for s in out['scenes']], ['scene', 'placeholder'])
        self.assertTrue(any('scenes per lesson limit exceeded' in w for w in warnings))
        # An earlier invalid scene/placeholder must not consume the drawable cap.
        doc['scenes'][0] = {'id': 'invalid'}
        out = {}
        _, errors, _, _ = stages.validate_response('<<<BLOCKS'+json.dumps(doc)+'BLOCKS>>>',
            SOURCE, '.', {'lesson.md': SOURCE}, {'scene': {'max_scenes_per_lesson': 1}}, document_out=out)
        self.assertEqual(errors, [])
        self.assertEqual([s['kind'] for s in out['scenes']], ['placeholder', 'scene'])
        fake = dict(out['scenes'][0], caption='Invented 99999')
        self.assertEqual(self.gate(fake)[0]['scenes'][0]['caption'], 'Illustration unavailable.')

    def test_source_matching_is_token_bounded_and_normalizes_only_encoding(self):
        for value, source in [('r1', 'r10'), ('0x04', '0x0400'), ('3', '3,3'),
                              ('main.c', 'othermain.c'), ('4', '14'), ('gcc -c main.c', 'gcc -E main.c')]:
            self.assertFalse(scenes.appears(value, (source,)))
        self.assertTrue(scenes.appears('0x04', ('0x04.',)))
        self.assertTrue(scenes.appears('0x04', ('0x04, then',)))
        self.assertTrue(scenes.appears('Đèn', (scenes.normalized('Đe\u0300n'),)))

    def test_prompt_v11_contract_is_compact_and_deterministic(self):
        cfg = stages.effective_config({})
        section = contracts.scene_prompt(cfg['scene'])
        self.assertLess(len(section), 3500)
        for kind in contracts.enum('entity', 'kind', scene=True) | contracts.enum('relation', 'kind', scene=True):
            self.assertIn(kind, section)
        prompt = stages.master_prompt('core', 'profile', cfg)
        self.assertEqual(prompt.count(section), 1)
        self.assertEqual(prompt, stages.master_prompt('core', 'profile', cfg))
        self.assertNotIn('technical handbook', prompt)
        self.assertIn('faithful, step-by-step learning view', prompt)
        for value in (0, -1, True, '10'):
            with self.assertRaises(ValueError):
                stages.effective_config({'scene': {'max_steps_per_scene': value}})
