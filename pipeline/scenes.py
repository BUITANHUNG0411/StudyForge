"""Source fidelity and ordered lifecycle checks for declarative scenes."""
import re
import unicodedata

from pipeline import contracts, schema, visuals

# A complete token includes signs/paths/flags and decimal/hex values. Boundaries
# prevent accepting r1 inside r10 or 0x04 inside 0x0400. No expression is evaluated.
TOKEN = re.compile(r'[\w./$#:+-]+', re.UNICODE)


def _command_words(profile_rules):
    words = set()
    if isinstance(profile_rules, dict):
        for key in ("command_words", "scene_command_words"):
            values = profile_rules.get(key, [])
            if isinstance(values, list):
                words.update(value.casefold() for value in values if isinstance(value, str) and value)
    return words


def normalized(text: str) -> str:
    return unicodedata.normalize('NFC', text.replace('\r\n', '\n'))


def appears(value: str, sources: tuple[str, ...]) -> bool:
    value = normalized(value)
    if not value.strip():
        return False
    left = r'(?<![\w./$#:+-])' if re.match(r'[\w./$#:+-]', value[0]) else ''
    if re.match(r'^[+-]?\d', value):
        left += r'(?<!\d,)'
    right = r'(?![\w/$#:+-]|\.[\w]|,\d)' if re.match(r'[\w./$#:+-]', value[-1]) else ''
    return any(re.search(left + re.escape(value) + right, source) for source in sources)


def _is_technical_token(token: str, command_words=()) -> bool:
    """Technical tokens anywhere in a scene must come from the lesson source;
    ordinary prose words in the lesson language may be explanations."""
    if not token or token in {"-", "+"}:
        return False
    if any(ch.isdigit() for ch in token):
        return True
    if any(ch in './_$#:+-' for ch in token):
        return True
    if re.search(r'[a-z][A-Z]|[A-Z][A-Z]', token):
        return True
    return token.casefold() in command_words


def missing_technical_tokens(text: str, sources: tuple[str, ...], command_words=()) -> list[str]:
    missing = []
    for raw_token in TOKEN.findall(normalized(text)):
        token = raw_token.rstrip('.:')
        if _is_technical_token(token, command_words) and not appears(token, sources) and token not in missing:
            missing.append(token)
    return missing


def caption_errors(text: str, provenance: str, sources: tuple[str, ...], command_words=()) -> list[str]:
    if not visuals.plain_text(text):
        return ['caption markup/control characters rejected']
    exact = schema.exact_source_sentence(text, sources)
    if provenance == 'source':
        return [] if exact else ['source caption must be an exact source sentence']
    if exact:
        return []
    errors = [f'caption token absent from source: {token}'
              for token in missing_technical_tokens(text, sources, command_words)]
    # Command-like captions are profile-defined: only a command word from the
    # selected profile's list triggers the verbatim requirement; standalone
    # punctuation such as a minus sign in a maths expression is not a flag.
    if any(word.rstrip('.:').casefold() in command_words
           for word in TOKEN.findall(normalized(text))):
        errors.append('command-like caption must be verbatim from source')
    return errors


def validate(scene: dict, source_texts: dict[str, str], limits: dict, *, occurrence: int = 0,
             profile: dict | None = None, profile_rules: dict | None = None) -> list[str]:
    """Return rejection reasons; callers drop failures, never repair scene meaning."""
    schema_errors = contracts.scene_errors(scene)
    if schema_errors:
        return schema_errors
    if scene['kind'] == 'placeholder':
        # Only our deterministic fallback text is exempt from source fidelity.
        allowed = {'Illustration unavailable.', 'Không thể hiển thị hình minh họa.'}
        return [] if scene['caption'] in allowed else ['non-canonical placeholder caption']
    if occurrence >= limits['max_scenes_per_lesson']:
        return ['scenes per lesson limit exceeded']
    if len(scene['entities']) > limits['max_entities_per_scene']:
        return ['entities per scene limit exceeded']
    if len(scene['relations']) > limits['max_relations_per_scene']:
        return ['relations per scene limit exceeded']
    if len(scene['steps']) > limits['max_steps_per_scene']:
        return ['steps per scene limit exceeded']
    sources = tuple(normalized(s) for s in source_texts.values())
    command_words = _command_words(profile_rules)
    profile_entities, profile_relations = contracts.profile_vocabulary(profile or {
        'schema_version': 1, 'profile': 'generic', 'entity_kinds': {}, 'relation_kinds': {}})
    entities, relations, ids = {}, {}, set()
    errors = caption_errors(scene['caption'], scene['provenance'], sources, command_words)
    if len(scene['caption']) > limits['max_caption_length']:
        errors.append('caption length limit exceeded')
    for collection, target, allowed in (
            (scene['entities'], entities, contracts.CORE_ENTITY_KINDS | set(profile_entities)),
            (scene['relations'], relations, contracts.CORE_RELATION_KINDS | set(profile_relations))):
        for item in collection:
            if item['kind'] not in allowed:
                errors.append('kind is not available to the selected profile')
            if item['id'] in ids:
                errors.append('duplicate declared ID')
            ids.add(item['id'])
            target[item['id']] = item
            if collection is scene['entities']:
                for key in ('label', 'value'):
                    if key in item:
                        if len(item[key]) > limits['max_label_length' if key == 'label' else 'max_value_length']:
                            errors.append(f'{key} length limit exceeded')
                        if not visuals.plain_text(item[key]) or not appears(item[key], sources):
                            errors.append(f'{key} absent from source or contains markup')
            else:
                label = item.get('label')
                if label is not None:
                    if len(label) > limits['max_label_length']:
                        errors.append('label length limit exceeded')
                    if not visuals.plain_text(label):
                        errors.append('relation label markup/control characters rejected')
                    errors.extend(f'relation label token absent from source: {token}'
                                  for token in missing_technical_tokens(label, sources, command_words))
    for relation in relations.values():
        if relation['from'] not in entities or relation['to'] not in entities:
            errors.append('relation endpoint is not a declared entity')
        if relation['provenance'] == 'source':
            errors.append('restructured relation requires AI provenance')
    active = set()
    generated = False
    for step in scene['steps']:
        errors += caption_errors(step['caption'], step['provenance'], sources, command_words)
        if step['provenance'] == 'source':
            errors.append('restructured step requires AI provenance')
        generated |= step['provenance'] == 'ai-generated'
        if len(step['caption']) > limits['max_caption_length']:
            errors.append('caption length limit exceeded')
        if len(step['actions']) > limits['max_actions_per_step']:
            errors.append('actions per step limit exceeded')
        for action in step['actions']:
            target = action['target']
            if target not in ids:
                errors.append('action target is undeclared')
                continue
            operation = action['action']
            if operation == 'introduce':
                if target in active:
                    errors.append('target already active')
                elif target in relations and any(relations[target][key] not in active for key in ('from', 'to')):
                    errors.append('relation endpoints must be active before introduction')
                else:
                    active.add(target)
            elif target not in active:
                errors.append('action target is not active')
            elif operation == 'remove':
                if target in entities and any(rid in active and target in (r['from'], r['to']) for rid, r in relations.items()):
                    errors.append('remove incident relations before entity')
                else:
                    active.remove(target)
            elif operation == 'change':
                if target in relations and 'value' in action:
                    errors.append('relations have no value')
                for key in ('label', 'value'):
                    if key in action:
                        if len(action[key]) > limits['max_label_length' if key == 'label' else 'max_value_length']:
                            errors.append(f'{key} length limit exceeded')
                        if target in relations:
                            if key == 'value':
                                continue
                            if not visuals.plain_text(action[key]):
                                errors.append('relation label markup/control characters rejected')
                            errors.extend(f'relation label token absent from source: {token}'
                                          for token in missing_technical_tokens(action[key], sources, command_words))
                        elif not visuals.plain_text(action[key]) or not appears(action[key], sources):
                            errors.append(f'changed {key} absent from source or contains markup')
    generated |= any(item['provenance'] == 'ai-generated' for item in scene['entities'] + scene['relations'])
    if generated and scene['provenance'] != 'ai-generated':
        errors.append('scene must propagate ai-generated provenance')
    return list(dict.fromkeys(errors))
