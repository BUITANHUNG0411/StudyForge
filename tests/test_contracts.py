import copy
import json
from pathlib import Path
import unittest

from pipeline import contracts, schema, stages

CODING_RULES = stages.load_profile_rules('coding')

ROOT = Path(__file__).resolve().parents[1]


class Contracts(unittest.TestCase):
    def test_schemas_and_legacy_golden(self):
        contracts.registry()
        golden = json.loads((ROOT / 'samples/vi-gpio/blocks.golden.json').read_text())
        self.assertEqual(contracts.document_errors(golden), [])
        legacy = dict(golden); legacy.pop("schema_version", None)
        self.assertEqual(contracts.document_errors(legacy), [])
        for version in (1, 2):
            self.assertEqual(contracts.document_errors(dict(golden, schema_version=version)), [])

    def test_versions_and_envelopes(self):
        for value in (0, 3, '2', True, None):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'unsupported'):
                schema.parse_document('<<<BLOCKS' + json.dumps({'schema_version': value, 'blocks': []}) + 'BLOCKS>>>')
        self.assertTrue(contracts.envelope_errors({'blocks': [], 'scenes': []}))
        self.assertTrue(contracts.envelope_errors({'schema_version': 2, 'blocks': [], 'scenes': {}}))

    def test_v2_rejects_unknown_fields_and_types(self):
        b = {'id': 'b', 'type': 'theory', 'text': 'text', 'provenance': 'source'}
        for changed in (dict(b, text=1), dict(b, level=True), dict(b, x=1), dict(b, provenance='unknown')):
            self.assertTrue(contracts.document_errors({'schema_version': 2, 'blocks': [changed]}))
        self.assertTrue(contracts.block_errors({'id': 'h', 'type': 'heading', 'title': 'H', 'provenance': 'source', 'text': 'body'}))

    def test_scene_schema_round_trip_through_gate(self):
        scene = {'schema_version': 2, 'id': 's', 'kind': 'scene', 'caption': 'file',
                 'block_ids': ['b'],
                 'entities': [{'id': 'e', 'kind': 'file', 'label': 'file', 'provenance': 'source'}],
                 'relations': [], 'steps': [{'caption': 'file',
                                           'actions': [{'action': 'introduce', 'target': 'e'}]}]}
        doc = {'schema_version': 2, 'blocks': [{'id': 'b', 'type': 'theory', 'text': 'file', 'provenance': 'source'}], 'scenes': [scene]}
        out = {}
        _, errors, _, _ = stages.validate_response('<<<BLOCKS'+json.dumps(doc)+'BLOCKS>>>', 'file', '.', {'lesson.md': 'file'}, {}, document_out=out,
                                  scene_profile=stages.load_scene_profile('coding'), profile_rules=CODING_RULES)
        self.assertEqual(errors, [])
        self.assertEqual(out, doc)
        for field, value in [('schema_version', 3), ('coordinates', [0, 1]), ('provenance', 'ai-inferred')]:
            invalid = copy.deepcopy(scene); invalid[field] = value
            self.assertTrue(contracts.errors(invalid, 'scene.v2.schema.json'))
        invalid = copy.deepcopy(scene)
        invalid['relations'] = [{'id': 'r', 'kind': 'uses', 'from': 'e', 'to': 'e', 'provenance': 'source'}]
        self.assertTrue(contracts.scene_errors(invalid))
        invalid = copy.deepcopy(scene); invalid['steps'][0]['provenance'] = 'source'
        self.assertTrue(contracts.scene_errors(invalid))
        invalid = copy.deepcopy(scene); invalid['schema_version'] = True
        self.assertTrue(contracts.scene_errors(invalid))
        legacy = copy.deepcopy(scene); legacy['schema_version'] = 1
        legacy['provenance'] = 'ai-inferred'
        legacy['relations'] = [{'id': 'r', 'kind': 'uses', 'from': 'e', 'to': 'e', 'provenance': 'source'}]
        legacy['steps'][0]['provenance'] = 'source'
        self.assertEqual(contracts.scene_errors(legacy), [])
        self.assertEqual(contracts.upgrade_scene(legacy)['schema_version'], 2)
        self.assertNotIn('provenance', contracts.upgrade_scene(legacy))

    def test_legacy_extensions_are_read_then_migrated_to_valid_v2(self):
        doc = {'blocks': [{'id': 'b', 'type': 'theory', 'provenance': 'source', 'text': 'source', 'legacy_note': 'extra'}]}
        raw = '<<<BLOCKS' + json.dumps(doc) + 'BLOCKS>>>'
        self.assertEqual(schema.parse_document(raw), doc)
        self.assertEqual(contracts.document_errors(doc), [])
        out = {}
        blocks, errors, warnings, _ = stages.validate_response(raw, 'source', '.', {'lesson.md': 'source'}, {}, document_out=out,
                                         scene_profile=stages.load_scene_profile('coding'), profile_rules=CODING_RULES)
        self.assertEqual(errors, [])
        self.assertEqual(contracts.document_errors(out), [])
        self.assertNotIn('legacy_note', blocks[0])
        self.assertEqual(blocks[0]['text'], 'source')
        self.assertTrue(any('legacy extension fields omitted' in w for w in warnings))
        self.assertEqual(out['schema_version'], 2)

    def test_registry_refuses_remote_lookup(self):
        with self.assertRaises(Exception):
            contracts.registry().get_or_retrieve('https://example.invalid/schema')
