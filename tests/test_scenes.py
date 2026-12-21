import copy
import json
from pathlib import Path
import unittest

from pipeline import contracts, run, scenes, schema, stages, visuals

CODING_RULES = stages.load_profile_rules('coding')
EMBEDDED_RULES = stages.load_profile_rules('embedded')

FIXTURE = Path(__file__).parent / 'fixtures/scenes'
SOURCE = (FIXTURE / 'lesson.md').read_text(encoding='utf-8')


class SceneValidation(unittest.TestCase):
    def setUp(self):
        self.scene = json.loads((FIXTURE / 'vocabulary.json').read_text())
        self.limits = stages.effective_config({})['scene']
        self.profile = stages.load_scene_profile('embedded')
        self.rules = EMBEDDED_RULES

    def errors(self, scene=None, limits=None):
        return scenes.validate(scene or self.scene, {'lesson.md': SOURCE}, limits or self.limits,
                               profile=self.profile, profile_rules=self.rules)

    def gate(self, scene, cfg=None, scene_profile=None, profile_rules=None):
        doc = {'schema_version': 2, 'blocks': [{'id': 'b', 'type': 'theory', 'text': SOURCE, 'provenance': 'source'}], 'scenes': [scene]}
        out = {}
        result = stages.validate_response('<<<BLOCKS'+json.dumps(doc)+'BLOCKS>>>', SOURCE, '.', {'lesson.md': SOURCE}, cfg or {}, document_out=out,
                                          scene_profile=scene_profile or self.profile,
                                          profile_rules=profile_rules or self.rules)
        self.assertEqual(result[1], [])
        return out, result[2]

    def test_all_vocabulary_and_actions_have_fixture_coverage(self):
        self.assertEqual(self.errors(), [])
        entity_profile, relation_profile = contracts.profile_vocabulary(self.profile)
        entity_kinds = {e['kind'] for e in self.scene['entities']}
        relation_kinds = {r['kind'] for r in self.scene['relations']}
        self.assertLessEqual(entity_kinds, contracts.CORE_ENTITY_KINDS | set(entity_profile))
        self.assertLessEqual(relation_kinds, contracts.CORE_RELATION_KINDS | set(relation_profile))
        self.assertLessEqual(set(entity_profile), entity_kinds)
        self.assertLessEqual(set(relation_profile), relation_kinds)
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

    def test_captions_and_entity_provenance(self):
        for caption in ('Data 99999', 'r10 Data', 'missing.c', 'gcc -c firmware.elf', '<b>Data</b>'):
            with self.subTest(caption=caption):
                invalid = copy.deepcopy(self.scene)
                invalid['steps'][0]['caption'] = caption
                self.assertTrue(self.errors(invalid))
        valid = copy.deepcopy(self.scene)
        valid['steps'][0]['caption'] = 'Data becomes 0x2468ACE0.'
        self.assertEqual(self.errors(valid), [])
        self.assertEqual(scenes.caption_errors(
            'Data starts as 0xDEADBEEF, then becomes 0x2468ACE0.', (scenes.normalized(SOURCE),)), [])
        self.assertEqual(scenes.caption_errors(
            'Data becomes 0x2468ACE0.', (scenes.normalized(SOURCE),)), [])
        # Exact source sentences pass even when they contain a profile command word.
        self.assertEqual(scenes.caption_errors(
            'GCC reads main.c and produces firmware.elf.', (scenes.normalized(SOURCE),), {'gcc'}), [])
        self.assertTrue(any('command-like caption must be verbatim from source' in e
                            for e in scenes.caption_errors(
                                'GCC reads main.c now.', (scenes.normalized(SOURCE),), {'gcc'})))
        # Only entities carry provenance; removing an entity provenance fails schema.
        invalid = copy.deepcopy(self.scene); invalid['entities'][0].pop('provenance')
        self.assertTrue(self.errors(invalid))
        self.assertEqual(self.gate(invalid)[0]['scenes'][0]['kind'], 'placeholder')
        # New v2 scenes carry no provenance on scene, relations or steps.
        self.assertNotIn('provenance', self.scene)
        self.assertTrue(all('provenance' not in r for r in self.scene['relations']))
        self.assertTrue(all('provenance' not in s for s in self.scene['steps']))
        # Older recorded v1 scenes with relation/step/scene provenance are accepted and normalized.
        legacy = copy.deepcopy(self.scene)
        legacy['schema_version'] = 1
        legacy['provenance'] = 'ai-generated'
        for relation in legacy['relations']:
            relation['provenance'] = 'source'
        for step in legacy['steps']:
            step['provenance'] = 'source'
        self.assertEqual(self.errors(legacy), [])
        out, warnings = self.gate(legacy)
        self.assertEqual(warnings, [])
        self.assertEqual(out['scenes'][0]['schema_version'], 2)
        self.assertNotIn('provenance', out['scenes'][0])
        self.assertTrue(all('provenance' not in r for r in out['scenes'][0]['relations']))
        self.assertTrue(all('provenance' not in s for s in out['scenes'][0]['steps']))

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
        profile = self.profile
        self.assertEqual(scenes.validate(self.scene, {'lesson.md': SOURCE}, self.limits,
                                        occurrence=self.limits['max_scenes_per_lesson'] - 1,
                                        profile=profile, profile_rules=self.rules), [])
        self.assertTrue(scenes.validate(self.scene, {'lesson.md': SOURCE}, self.limits,
                                       occurrence=self.limits['max_scenes_per_lesson'],
                                       profile=profile, profile_rules=self.rules))

    def test_scene_count_degrades_excess_and_noncanonical_placeholders(self):
        second = copy.deepcopy(self.scene); second['id'] = 'second'
        doc = {'schema_version': 2, 'blocks': [{'id': 'b', 'type': 'theory', 'text': SOURCE, 'provenance': 'source'}],
               'scenes': [self.scene, second]}
        out = {}
        _, errors, warnings, _ = stages.validate_response('<<<BLOCKS'+json.dumps(doc)+'BLOCKS>>>',
            SOURCE, '.', {'lesson.md': SOURCE}, {'scene': {'max_scenes_per_lesson': 1}}, document_out=out,
            scene_profile=self.profile, profile_rules=self.rules)
        self.assertEqual(errors, [])
        self.assertEqual([s['kind'] for s in out['scenes']], ['scene', 'placeholder'])
        self.assertTrue(any('scenes per lesson limit exceeded' in w for w in warnings))
        # An earlier invalid scene/placeholder must not consume the drawable cap.
        doc['scenes'][0] = {'id': 'invalid'}
        out = {}
        _, errors, _, _ = stages.validate_response('<<<BLOCKS'+json.dumps(doc)+'BLOCKS>>>',
            SOURCE, '.', {'lesson.md': SOURCE}, {'scene': {'max_scenes_per_lesson': 1}}, document_out=out,
            scene_profile=self.profile, profile_rules=self.rules)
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

    def test_grouped_numbers_are_one_token_and_verbatim_quotes_pass(self):
        # Regression from the token-family hunt: 436,000 / 1,5 sliced into 436 and
        # 000 / 1 and 5, so a caption quoting the source number was rejected.
        source = 'Đồng hồ chạy 436,000 chu kỳ trong 1,5 giây và ghi 2.500 kết quả.\n'
        sources = (scenes.normalized(source),)
        self.assertEqual(scenes.missing_technical_tokens(source, sources), [])
        self.assertEqual(
            scenes.caption_errors('Đồng hồ chạy 436,000 chu kỳ trong 1,5 giây.', sources), [])
        # An invented grouped number is still rejected, and plain numbers keep
        # their boundaries (a bare 436 must not match inside 436,000).
        self.assertEqual(scenes.missing_technical_tokens('kết quả 999,999 mới', sources),
                         ['999,999'])
        self.assertFalse(scenes.appears('436', ('436,000',)))

    def test_trailing_colon_and_dot_tokens_from_source_pass(self):
        # Regression from the source-fidelity property hunt: extraction trims a
        # trailing .,: (gdb addresses "80000ec:", ld comments "STM32F103C8:",
        # ranges "17–23:"), which made the verbatim source token unfindable.
        source = ('```text\n080000ec <main>:\n 80000ec: b580       push {r7, lr}\n'
                  ' 80000ee: af00       add  r7, sp, #0\n```\n'
                  '/* STM32F103C8: Flash 64 KiB. */\nDòng lệ tương ứng nằm quanh dòng 17–23:\n')
        sources = (scenes.normalized(source),)
        self.assertEqual(scenes.missing_technical_tokens(source, sources), [])
        for value in ('80000ec', 'STM32F103C8', '23'):
            with self.subTest(value=value):
                self.assertTrue(scenes.appears(value, sources))
        # The trimmed-punctuation tolerance must not punch number boundaries.
        self.assertFalse(scenes.appears('436', ('436,000',)))
        self.assertFalse(scenes.appears('000', ('436,000',)))
        # An invented address-looking token is still rejected.
        self.assertEqual(scenes.missing_technical_tokens('nhảy tới 80000ff', sources),
                         ['80000ff'])

    def test_core_only_nonembedded_topics_and_profile_parent_validation(self):
        core_scene = copy.deepcopy(self.scene)
        core_scene['entities'] = [dict(e, kind='item') for e in core_scene['entities']]
        core_scene['relations'] = [dict(r, kind='uses') for r in core_scene['relations']]
        for topic, entity_labels, relation_kind in (
                ('Git branching', ['branch A', 'branch B', 'commit'], 'flows_to'),
                ('simple mathematics', ['x', '2', 'equation'], 'contains')):
            with self.subTest(topic=topic):
                example = copy.deepcopy(core_scene)
                example['entities'] = [{'id': f'e{i}', 'kind': kind, 'label': label, 'provenance': 'source'}
                                       for i, (kind, label) in enumerate(zip(
                                           ['container', 'container', 'item'] if topic == 'Git branching'
                                           else ['data', 'data', 'container'], entity_labels))]
                example['relations'] = [{'id': 'r', 'kind': relation_kind, 'from': 'e0', 'to': 'e1'}]
                self.assertEqual(contracts.scene_errors(example), [])
        coding_profile = stages.load_scene_profile('coding')
        embedded_profile = stages.load_scene_profile('embedded')
        coding_entities, coding_relations = contracts.profile_vocabulary(coding_profile)
        embedded_entities, embedded_relations = contracts.profile_vocabulary(embedded_profile)
        self.assertEqual(set(coding_entities), {'file', 'tool', 'process'})
        self.assertEqual(embedded_entities['register'], 'data')
        self.assertEqual(embedded_entities['memory_region'], 'location')
        self.assertEqual(coding_relations, {
            'reads': 'uses', 'writes': 'flows_to', 'invokes': 'uses',
            'copies_to': 'transforms', 'maps_to': 'flows_to'})
        self.assertEqual(embedded_relations, coding_relations)
        self.assertEqual(stages.PROMPT_VERSION, '21')
        prompt = contracts.scene_prompt(self.limits, coding_profile)
        embedded_prompt = contracts.scene_prompt(self.limits, embedded_profile)
        self.assertTrue(all(k in prompt for k in contracts.CORE_ENTITY_KINDS | contracts.CORE_RELATION_KINDS))
        self.assertIn('file', prompt)
        self.assertNotIn('file:item', prompt)
        self.assertNotIn('register:data', prompt)
        self.assertIn('write only the bare kind name', prompt)
        self.assertIn('file -> item', embedded_prompt)
        for mapping in ('writes -> flows_to', 'invokes -> uses', 'maps_to -> flows_to'):
            self.assertIn(mapping, prompt)
            self.assertIn(mapping, embedded_prompt)
            self.assertNotIn(mapping.replace(' -> ', ':'), prompt)
        for mapping in ('register -> data', 'memory_region -> location',
                        'section -> container', 'symbol -> data'):
            self.assertIn(mapping, embedded_prompt)
            self.assertNotIn(mapping, prompt)
            self.assertNotIn(mapping.replace(' -> ', ':'), embedded_prompt)
        self.assertIn('file -> item', prompt)
        self.assertNotIn('file:item', prompt)
        self.assertNotIn('gene:', prompt)
        self.assertNotIn('gene ->', prompt)
        generic = contracts.scene_prompt(self.limits, {'schema_version': 1,
                                                         'profile': 'generic',
                                                         'entity_kinds': {}, 'relation_kinds': {}})
        self.assertIn('plus none (profile)', generic)
        self.assertIn('entity kind parents (viewer mapping only; never write the parent in kind): none', generic)
        invalid = copy.deepcopy(embedded_profile); invalid['entity_kinds']['register'] = 'bogus'
        self.assertTrue(contracts.errors(invalid, 'scene-vocabulary.v1.schema.json', 'profile_vocabulary'))
        with self.assertRaises(ValueError):
            contracts.profile_vocabulary(invalid)
        for collection, key, parent in (('entity_kinds', 'item', 'data'),
                                        ('entity_kinds', 'produces', 'item'),
                                        ('relation_kinds', 'item', 'uses')):
            with self.subTest(collection=collection, key=key):
                invalid = copy.deepcopy(embedded_profile); invalid[collection][key] = parent
                self.assertTrue(contracts.errors(invalid, 'scene-vocabulary.v1.schema.json', 'profile_vocabulary'))
                with self.assertRaises(ValueError):
                    contracts.profile_vocabulary(invalid)
        invalid = copy.deepcopy(embedded_profile); invalid['entity_kinds']['Bad-Key'] = 'item'
        self.assertTrue(contracts.errors(invalid, 'scene-vocabulary.v1.schema.json', 'profile_vocabulary'))
        invalid = copy.deepcopy(embedded_profile); invalid.pop('profile')
        self.assertTrue(contracts.errors(invalid, 'scene-vocabulary.v1.schema.json', 'profile_vocabulary'))
        generic = {'schema_version': 1, 'profile': 'generic', 'entity_kinds': {}, 'relation_kinds': {}}
        self.assertEqual(scenes.validate(core_scene, {'lesson.md': SOURCE}, self.limits, profile=generic, profile_rules=self.rules), [])
        out, warnings = self.gate(core_scene, scene_profile=generic)
        self.assertEqual(out['scenes'][0], core_scene)
        self.assertEqual(warnings, [])
        out, warnings = self.gate(self.scene, scene_profile=generic)
        self.assertEqual(out['scenes'][0]['kind'], 'placeholder')
        self.assertTrue(any('kind is not available to the selected profile' in w for w in warnings))
        cfg = stages.effective_config({}); cfg['backend']['model'] = None
        docs = {'universal': 'U', 'profile': 'P', 'scene_vocabulary': generic}
        master, facts = stages.stage1('lesson', Path('.'), {'lesson.md': 'lesson'}, cfg, docs, lambda *_: None)
        self.assertEqual(facts['layers'][-1], 'scene_vocabulary:generic')
        self.assertNotIn('file:item', master)
        register_scene = copy.deepcopy(self.scene)
        self.assertEqual(self.errors(register_scene), [])
        self.assertTrue(scenes.validate(register_scene, {'lesson.md': SOURCE}, self.limits, profile=generic, profile_rules=self.rules))

    def test_prompt_v20_contract_is_compact_and_deterministic(self):
        self.assertEqual(stages.PROMPT_VERSION, '21')
        cfg = stages.effective_config({})
        section = contracts.scene_prompt(cfg['scene'], stages.load_scene_profile('coding'))
        self.assertLess(len(section), 3500)
        for kind in contracts.CORE_ENTITY_KINDS | set(contracts.profile_vocabulary(stages.load_scene_profile('coding'))[0]) | contracts.CORE_RELATION_KINDS | set(contracts.profile_vocabulary(stages.load_scene_profile('coding'))[1]):
            self.assertIn(kind, section)
        prompt = stages.master_prompt('core', 'profile', cfg, stages.load_scene_profile('coding'))
        self.assertEqual(prompt.count(section), 1)
        self.assertEqual(prompt, stages.master_prompt('core', 'profile', cfg, stages.load_scene_profile('coding')))
        self.assertNotIn('technical handbook', prompt)
        self.assertIn('faithful, step-by-step learning view', prompt)
        for value in (0, -1, True, '10'):
            with self.assertRaises(ValueError):
                stages.effective_config({'scene': {'max_steps_per_scene': value}})

    def test_v18_scene_trigger_example_precedence_and_leak_check(self):
        cfg = stages.effective_config({})
        cfg['backend']['model'] = None
        profile = stages.load_scene_profile('coding')
        prompt = contracts.scene_prompt(cfg['scene'], profile)
        universal = run.universal_rules()
        self.assertIn('at least three steps and named participants', universal)
        self.assertIn('MUST emit a scene', universal)
        self.assertIn('emit none when the process is not clearly described', universal)
        self.assertIn('A process described only in text becomes a scene, not a reference diagram', universal)
        self.assertIn('outside the vocabulary', universal)
        self.assertIn('Relation labels are optional', universal)
        self.assertIn('ordinary lesson-language words', universal)
        self.assertIn('technical tokens must appear in the source', universal)
        self.assertIn('Only entities carry provenance', prompt)
        self.assertIn('scenes, relations and steps have no provenance field', prompt)
        self.assertIn('treated as ai-inferred', prompt)
        self.assertNotIn('only exact source sentences may be provenance source', prompt)
        self.assertIn(contracts.SCENE_EXAMPLE, prompt)
        self.assertNotIn('MUST emit a scene', prompt)
        example = json.loads(contracts.SCENE_EXAMPLE)
        self.assertEqual(contracts.scene_errors(example), [])
        self.assertLessEqual({e['kind'] for e in example['entities']}, contracts.CORE_ENTITY_KINDS)
        self.assertLessEqual({r['kind'] for r in example['relations']}, contracts.CORE_RELATION_KINDS)
        self.assertIn('feature merges into main', contracts.SCENE_EXAMPLE.lower())
        docs = {'universal': 'U', 'profile': 'P', 'scene_vocabulary': profile}
        root = Path(__file__).resolve().parents[1]
        for path in (root / 'samples/vi-gpio/lesson.md',
                     root / 'tests/fixtures/startup_v9_live/lesson/BAI_04_STARTUP.md'):
            with self.subTest(path=path.name):
                source = path.read_text(encoding='utf-8')
                stages.stage1(source, Path('.'), {'lesson.md': source}, cfg, docs, lambda *_: None)

class RecordedV14GpioScene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.fixture = root / 'tests' / 'fixtures' / 'vi_gpio_v14_live' / 'attempt0.raw.txt'
        cls.lesson_dir = root / 'samples' / 'vi-gpio'
        cls.md = (cls.lesson_dir / 'lesson.md').read_text(encoding='utf-8')
        cls.profile = stages.load_scene_profile('embedded')
        cls.raw_doc = schema.parse_document(cls.fixture.read_text(encoding='utf-8'))

    def validate_doc(self, doc):
        raw = '<<<BLOCKS' + json.dumps(doc, ensure_ascii=False) + 'BLOCKS>>>'
        out = {}
        blocks, errors, warnings, facts = stages.validate_response(
            raw, self.md, self.lesson_dir, {'lesson.md': self.md}, {}, document_out=out,
            scene_profile=self.profile, profile_rules=EMBEDDED_RULES)
        self.assertEqual(errors, [])
        return out, warnings

    def test_recorded_scene_validates_is_kept_and_relation_labels_are_optional(self):
        out, warnings = self.validate_doc(copy.deepcopy(self.raw_doc))
        self.assertEqual(out['scenes'][0]['kind'], 'scene')
        self.assertEqual(out['scenes'][0]['id'], 's-seq')
        self.assertFalse(any('scene[0] dropped' in warning for warning in warnings))
        no_labels = copy.deepcopy(self.raw_doc)
        for relation in no_labels['scenes'][0]['relations']:
            relation.pop('label', None)
        out, warnings = self.validate_doc(no_labels)
        self.assertEqual(out['scenes'][0]['kind'], 'scene')
        self.assertFalse(any('scene[0] dropped' in warning for warning in warnings))

    def test_changed_relation_label_allows_plain_words_but_checks_technical_tokens(self):
        doc = copy.deepcopy(self.raw_doc)
        step = doc['scenes'][0]['steps'][1]
        step['actions'].append({'action': 'change', 'target': 'r-call-setup',
                                'label': 'khởi động chương trình'})
        out, warnings = self.validate_doc(doc)
        self.assertEqual(out['scenes'][0]['kind'], 'scene')
        self.assertFalse(any('scene[0] dropped' in warning for warning in warnings))
        bad = copy.deepcopy(doc)
        bad['scenes'][0]['steps'][1]['actions'][-1]['label'] = 'khởi động GPIO99'
        out, warnings = self.validate_doc(bad)
        self.assertEqual(out['scenes'][0]['kind'], 'placeholder')
        self.assertTrue(any('scene[0] dropped' in w and
                            'relation label token absent from source: GPIO99' in w
                            for w in warnings))

    def test_technical_token_absent_in_relation_label_or_step_caption_drops_scene(self):
        for token in ('GPIO99', '0x1FF', 'missing_ident'):
            for where in ('relation', 'step'):
                with self.subTest(token=token, where=where):
                    doc = copy.deepcopy(self.raw_doc)
                    scene = doc['scenes'][0]
                    if where == 'relation':
                        scene['relations'][0]['label'] = f'gọi {token}'
                    else:
                        scene['steps'][0]['caption'] = f'Chương trình gọi setup; output ghi vào GPSET0 {token}.'
                    out, warnings = self.validate_doc(doc)
                    self.assertEqual(out['scenes'][0]['kind'], 'placeholder')
                    self.assertTrue(any('scene[0] dropped' in warning and token in warning
                                        for warning in warnings))
                    self.assertTrue(scenes.validate(scene, {'lesson.md': self.md},
                                                    stages.effective_config({})['scene'],
                                                    profile=self.profile, profile_rules=EMBEDDED_RULES))

    def test_legacy_source_provenance_on_step_and_relation_is_ignored(self):
        doc = copy.deepcopy(self.raw_doc)
        scene = doc['scenes'][0]
        scene['provenance'] = 'ai-generated'
        scene['steps'][0]['caption'] = 'Chương trình bắt đầu và cấu hình chân 17.'
        scene['steps'][0]['provenance'] = 'source'
        scene['relations'][0]['provenance'] = 'source'
        out, warnings = self.validate_doc(doc)
        self.assertEqual(out['scenes'][0]['kind'], 'scene')
        self.assertFalse(any('scene[0] dropped' in warning for warning in warnings))
        self.assertEqual(out['scenes'][0]['schema_version'], 2)
        self.assertNotIn('provenance', out['scenes'][0])
        self.assertTrue(all('provenance' not in step for step in out['scenes'][0]['steps']))
        self.assertTrue(all('provenance' not in relation for relation in out['scenes'][0]['relations']))

    def test_scene_drop_logs_every_validation_error(self):
        doc = copy.deepcopy(self.raw_doc)
        scene = doc['scenes'][0]
        scene['relations'][0]['label'] = 'gọi GPIO99'
        scene['steps'][0]['caption'] = 'Chương trình gọi setup; output ghi vào GPSET0 0x1FF.'
        errors = scenes.validate(scene, {'lesson.md': self.md},
                                 stages.effective_config({})['scene'], profile=self.profile, profile_rules=EMBEDDED_RULES)
        self.assertGreaterEqual(len(errors), 2)
        self.assertTrue(any('relation label token absent from source: GPIO99' in error for error in errors))
        self.assertTrue(any('caption token absent from source: 0x1FF' in error for error in errors))
        out, warnings = self.validate_doc(doc)
        self.assertEqual(out['scenes'][0]['kind'], 'placeholder')
        warning = next(w for w in warnings if 'scene[0] dropped' in w)
        self.assertIn('relation label token absent from source: GPIO99', warning)
        self.assertIn('caption token absent from source: 0x1FF', warning)

class RecordedV15GpioScene(unittest.TestCase):
    def test_live_v15_recorded_scene_validates_and_is_kept(self):
        root = Path(__file__).resolve().parents[1]
        lesson_dir = root / 'samples' / 'vi-gpio'
        md = (lesson_dir / 'lesson.md').read_text(encoding='utf-8')
        raw = (root / 'tests' / 'fixtures' / 'vi_gpio_v15_live' / 'attempt0.raw.txt').read_text(encoding='utf-8')
        out = {}
        blocks, errors, warnings, facts = stages.validate_response(
            raw, md, lesson_dir, {'lesson.md': md}, {}, document_out=out,
            scene_profile=stages.load_scene_profile('embedded'), profile_rules=EMBEDDED_RULES)
        self.assertEqual(errors, [])
        self.assertEqual([s['kind'] for s in out['scenes']], ['scene'])
        self.assertEqual(out['scenes'][0]['id'], 'scene_gpio_sequence')
        self.assertEqual(out['scenes'][0]['block_ids'], ['b_trinhlu'])
        self.assertFalse(any('scene[0] dropped' in warning for warning in warnings))


DUNDER_SOURCE = (
    "# Dunder symbols\n\n"
    "Prose with __bold__ and **strong** markup.\n\n"
    "```c\n"
    "extern char __data_start__;\n"
    "extern char __data_end__;\n"
    "extern char __data_load__;\n"
    "extern char __bss_start__;\n"
    "extern char __bss_end__;\n"
    "extern char __custom_symbol__;\n"
    "extern int foo__bar;\n"
    "void reset(void) { __init__(); }\n"
    "```\n"
)


class PlainTextDunderIdentifiers(unittest.TestCase):
    """Regression from the BAI_02_C_TO_ELF live run: __...__ technical identifiers
    are not Markdown emphasis, while real emphasis stays rejected."""

    def setUp(self):
        self.limits = stages.effective_config({})['scene']
        self.profile = stages.load_scene_profile('embedded')
        self.rules = EMBEDDED_RULES
        self.sources = {'lesson.md': DUNDER_SOURCE}
        self.code_sources = {'lesson.md': DUNDER_SOURCE,
                             'startup.S': '.global __vector__\n__vector__:\n'}

    def make_scene(self):
        return {
            'schema_version': 2, 'id': 's', 'kind': 'scene',
            'caption': 'Startup symbol flow', 'block_ids': ['b'],
            'entities': [
                {'id': 'e_start', 'kind': 'symbol', 'label': '__data_start__', 'provenance': 'source'},
                {'id': 'e_end', 'kind': 'symbol', 'label': '__data_end__', 'value': '__data_load__',
                 'provenance': 'source'},
                {'id': 'e_bss_start', 'kind': 'symbol', 'label': '__bss_start__', 'provenance': 'source'},
                {'id': 'e_bss_end', 'kind': 'symbol', 'label': '__bss_end__', 'provenance': 'source'},
            ],
            'relations': [
                {'id': 'r_load', 'kind': 'uses', 'from': 'e_start', 'to': 'e_end',
                 'label': 'copy __data_load__'},
            ],
            'steps': [
                {'caption': 'Copy __data_load__ to __data_start__.',
                 'actions': [
                     {'action': 'introduce', 'target': 'e_start'},
                     {'action': 'introduce', 'target': 'e_end'},
                     {'action': 'introduce', 'target': 'e_bss_start'},
                     {'action': 'introduce', 'target': 'e_bss_end'},
                     {'action': 'introduce', 'target': 'r_load'},
                     {'action': 'change', 'target': 'e_end', 'label': '__custom_symbol__'},
                     {'action': 'change', 'target': 'r_load', 'label': 'copy __bss_end__'},
                 ]},
            ],
        }

    def change_action(self, scene, target):
        return next(action for action in scene['steps'][0]['actions']
                    if action['action'] == 'change' and action['target'] == target)

    def errors(self, scene):
        return scenes.validate(scene, self.sources, self.limits,
                               profile=self.profile, profile_rules=self.rules)

    def gate(self, scene):
        doc = {'schema_version': 2, 'blocks': [
            {'id': 'b', 'type': 'theory', 'text': DUNDER_SOURCE, 'provenance': 'source'}],
            'scenes': [scene]}
        out = {}
        result = stages.validate_response(
            '<<<BLOCKS' + json.dumps(doc) + 'BLOCKS>>>', DUNDER_SOURCE, '.',
            self.sources, {}, document_out=out, scene_profile=self.profile,
            profile_rules=self.rules)
        self.assertEqual(result[1], [])
        return out, result[2]

    def test_plain_text_accepts_source_grounded_dunder_identifiers(self):
        for value in ('__data_start__', '__data_end__', '__data_load__', '__bss_start__',
                      '__bss_end__', '__custom_symbol__', 'foo__bar', '__init__'):
            with self.subTest(value=value):
                self.assertTrue(visuals.plain_text(value, self.sources))
        self.assertTrue(visuals.plain_text('ldr r0, =__data_load__', self.sources))
        self.assertTrue(visuals.plain_text('__vector__', self.code_sources))
        indented = {'lesson.md': '    void init(void) { __indented__(); }\n'}
        self.assertTrue(visuals.plain_text('__indented__', indented))
        self.assertFalse(visuals.plain_text('__missing_symbol__', self.sources))
        self.assertFalse(visuals.plain_text('__vector__', self.sources))

    def test_dunder_identifiers_validate_in_scene_fields(self):
        scene = self.make_scene()
        self.assertEqual(self.errors(scene), [])
        out, warnings = self.gate(scene)
        self.assertEqual(out['scenes'][0], scene)
        self.assertEqual(warnings, [])

    def test_absent_dunder_identifiers_fail_scene_fields(self):
        mutations = [
            ('entity label', lambda s: s['entities'][0].update(label='__missing_symbol__')),
            ('entity value', lambda s: s['entities'][1].update(value='__missing_value__')),
            ('relation label', lambda s: s['relations'][0].update(label='copy __missing_symbol__')),
            ('step action entity label',
             lambda s: self.change_action(s, 'e_end').update(label='__missing_symbol__')),
            ('step action relation label',
             lambda s: self.change_action(s, 'r_load').update(label='copy __missing_symbol__')),
        ]
        for name, mutate in mutations:
            with self.subTest(case=name):
                invalid = self.make_scene()
                mutate(invalid)
                errs = self.errors(invalid)
                self.assertTrue(any('absent from source' in error or 'markup' in error for error in errs), errs)
                out, warnings = self.gate(invalid)
                self.assertEqual(out['scenes'][0]['kind'], 'placeholder')
                self.assertTrue(warnings)

    def test_markdown_emphasis_stays_rejected_even_when_source_contains_it(self):
        normalized = (scenes.normalized(DUNDER_SOURCE),)
        self.assertTrue(scenes.appears('__bold__', normalized))
        self.assertTrue(scenes.appears('**strong**', normalized))
        for value in ('__bold__', '__bold__ markup', '**strong**', '<b>Data</b>', '`code`',
                      '[x](url)', '# heading', '- item'):
            with self.subTest(value=value):
                self.assertFalse(visuals.plain_text(value, self.sources))
        mutations = [
            ('entity label', lambda s: s['entities'][0].update(label='__bold__')),
            ('entity value', lambda s: s['entities'][1].update(value='**strong**')),
            ('relation label', lambda s: s['relations'][0].update(label='__bold__')),
            ('scene caption', lambda s: s.update(caption='Use __bold__ here.')),
            ('step caption', lambda s: s['steps'][0].update(caption='Use __bold__ here.')),
            ('step action entity label',
             lambda s: self.change_action(s, 'e_end').update(label='__bold__')),
            ('step action relation label',
             lambda s: self.change_action(s, 'r_load').update(label='**strong**')),
        ]
        for name, mutate in mutations:
            with self.subTest(case=name):
                invalid = self.make_scene()
                mutate(invalid)
                self.assertTrue(self.errors(invalid))
                out, warnings = self.gate(invalid)
                self.assertEqual(out['scenes'][0]['kind'], 'placeholder')
                self.assertTrue(warnings)

    def test_diagram_caption_caller_uses_source_grounded_dunder_rule(self):
        document = {'schema_version': 2, 'blocks': [
            {'id': 'b', 'type': 'theory', 'text': DUNDER_SOURCE, 'provenance': 'source'},
            {'id': 'd', 'type': 'diagram', 'kind': 'reference',
             'caption': 'Symbol __data_start__', 'provenance': 'ai-generated'}]}
        out = {}
        _, errors, warnings, _ = stages.validate_response(
            '<<<BLOCKS' + json.dumps(document) + 'BLOCKS>>>', DUNDER_SOURCE, '.',
            self.sources, {}, document_out=out, scene_profile=self.profile,
            profile_rules=self.rules)
        self.assertEqual(errors, [])
        self.assertEqual(out['blocks'][1]['caption'], 'Symbol __data_start__')
        self.assertFalse(any('diagram[1] dropped' in warning for warning in warnings))
        bad = copy.deepcopy(document)
        bad['blocks'][1]['caption'] = '__bold__'
        out = {}
        _, errors, warnings, _ = stages.validate_response(
            '<<<BLOCKS' + json.dumps(bad) + 'BLOCKS>>>', DUNDER_SOURCE, '.',
            self.sources, {}, document_out=out, scene_profile=self.profile,
            profile_rules=self.rules)
        self.assertEqual(errors, [])
        self.assertTrue(any('diagram[1] dropped' in warning for warning in warnings))
