"""Local JSON Schema registry: the authority for boundary structures and enums."""
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource

ROOT = Path(__file__).resolve().parents[1] / 'contracts'


@lru_cache(maxsize=None)
def load(name: str) -> dict:
    """Load a bundled contract, never a model-selected file or URL."""
    if name not in {'blocks.v1.schema.json', 'blocks.v2.schema.json', 'scene.v1.schema.json', 'scene.v2.schema.json', 'scene-vocabulary.v1.schema.json', 'api.v1.schema.json'}:
        raise ValueError('unknown contract')
    return json.loads((ROOT / name).read_text(encoding='utf-8'))


def _core_kinds(definition: str) -> frozenset[str]:
    return frozenset(load('scene-vocabulary.v1.schema.json')['$defs'][definition]['enum'])


CORE_ENTITY_KINDS = _core_kinds('core_entity')
CORE_RELATION_KINDS = _core_kinds('core_relation')


def _no_remote(uri: str) -> Resource:
    raise NoSuchResource(ref=uri)


@lru_cache(maxsize=1)
def registry() -> Registry:
    result = Registry(retrieve=_no_remote)
    for name in ('blocks.v1.schema.json', 'blocks.v2.schema.json', 'scene.v1.schema.json', 'scene.v2.schema.json', 'scene-vocabulary.v1.schema.json', 'api.v1.schema.json'):
        contract = load(name)
        Draft202012Validator.check_schema(contract)
        result = result.with_resource(contract['$id'], Resource.from_contents(contract))
    return result


def profile_vocabulary(profile: dict) -> tuple[dict[str, str], dict[str, str]]:
    """Validate one profile vocabulary and return kind-to-core-parent maps."""
    errors = Draft202012Validator({'$schema': 'https://json-schema.org/draft/2020-12/schema', '$defs': load('scene-vocabulary.v1.schema.json')['$defs'], '$ref': '#/$defs/profile_vocabulary'}).iter_errors(profile)
    found = list(errors)
    if found:
        raise ValueError('invalid profile vocabulary: ' + '; '.join(error.message for error in found))
    entities, relations = profile['entity_kinds'], profile['relation_kinds']
    if (set(entities) | set(relations)) & (CORE_ENTITY_KINDS | CORE_RELATION_KINDS):
        raise ValueError('profile kinds cannot redefine core kinds')
    return entities, relations


def errors(value: Any, name: str, definition: str | None = None) -> list[str]:
    contract = load(name)
    if definition:
        contract = {'$ref': contract['$id'] + '#/$defs/' + definition}
    validator = Draft202012Validator(contract, registry=registry())
    return [f"{'.'.join(map(str, error.absolute_path)) or '$'}: {error.message}"
            for error in validator.iter_errors(value)]


def normalize_scene_constants(scene: Any, index: int = 0) -> tuple[Any, list[str]]:
    """Fill only missing constant discriminator fields; never repair scene meaning."""
    if not isinstance(scene, dict):
        return scene, []
    normalized = dict(scene)
    warnings = []
    if "kind" not in normalized and ("entities" in normalized or "steps" in normalized):
        normalized["kind"] = "scene"
        warnings.append(f'scene[{index}] filled missing kind with "scene"')
    if "schema_version" not in normalized:
        kind = normalized.get("kind")
        legacy = kind != "placeholder" and (
            "provenance" in normalized
            or any(isinstance(items, list) and any(
                isinstance(item, dict) and "provenance" in item for item in items)
                for items in (normalized.get("relations"), normalized.get("steps"))))
        if (kind == "scene" and not legacy) or (
                kind == "placeholder" and normalized.get("provenance") == "ai-generated"):
            normalized["schema_version"] = 2
            warnings.append(f"scene[{index}] filled missing schema_version with 2")
    return normalized, warnings


def upgrade_scene(scene: Any) -> Any:
    """Project a legacy v1 scene onto v2, ignoring relation/step/scene provenance."""
    if not isinstance(scene, dict) or type(scene.get('schema_version')) is not int or scene['schema_version'] != 1:
        return scene
    upgraded = dict(scene, schema_version=2)
    if scene.get('kind') != 'placeholder':
        upgraded.pop('provenance', None)
    for key in ('relations', 'steps'):
        items = upgraded.get(key)
        if isinstance(items, list):
            upgraded[key] = [
                {field: value for field, value in item.items() if field != 'provenance'}
                if isinstance(item, dict) else item
                for item in items
            ]
    return upgraded


def scene_errors(scene: Any, index: int = 0) -> list[str]:
    """Every schema error for one scene item, with its path under scenes[index]."""
    candidate = upgrade_scene(scene)
    contract = load('scene.v2.schema.json')
    definition = 'placeholder' if isinstance(candidate, dict) and candidate.get('kind') == 'placeholder' else 'scene'
    validator = Draft202012Validator(
        {'$ref': contract['$id'] + '#/$defs/' + definition}, registry=registry())
    found = []
    for error in validator.iter_errors(candidate):
        path = f'scenes[{index}]'
        for part in error.absolute_path:
            path += f'[{part}]' if isinstance(part, int) else f'.{part}'
        if error.validator == 'additionalProperties':
            message = 'Additional properties are not allowed'
        elif error.validator == 'propertyNames':
            message = 'Property name is invalid'
        else:
            message = error.message
            rendered = repr(error.instance)
            if len(rendered) > 2 and rendered in message:
                message = message.replace(rendered, '<invalid value>')
        found.append(f'{message} at {path}')
    return list(dict.fromkeys(found))


def version(document: Any) -> int:
    if not isinstance(document, dict):
        raise ValueError('top level must be an object')
    value = document.get('schema_version', 1)
    if type(value) is not int or value not in (1, 2):
        raise ValueError(f'unsupported block schema_version: {value!r}')
    return value


def envelope_errors(document: Any) -> list[str]:
    """Check the envelope independently so bad visuals can later be isolated."""
    v = version(document)
    contract = dict(load(f'blocks.v{v}.schema.json'))
    contract['properties'] = dict(contract['properties'])
    for key in ('blocks', 'scenes'):
        if key in contract['properties']:
            contract['properties'][key] = {'type': 'array'}
    return [f'{e.json_path}: {e.message}' for e in
            Draft202012Validator(contract, registry=registry()).iter_errors(document)]


def document_errors(document: Any) -> list[str]:
    return errors(document, f'blocks.v{version(document)}.schema.json')


def block_errors(block: Any, version: int = 1) -> list[str]:
    name = f'blocks.v{version}.schema.json'
    kind = block.get('type') if isinstance(block, dict) else None
    definitions = load(name)['$defs']
    found = errors(block, name, kind if isinstance(kind, str) and kind in definitions else 'block')
    if kind == 'diagram':
        found = [('invalid diagram kind: ' + e) if e.startswith('kind:') else e for e in found]
    if isinstance(block, dict) and 'role' in block and kind != 'note':
        found = ['role is only valid on note blocks'] + found
    return found


def upgrade(document: dict) -> tuple[dict, list[str]]:
    """Project valid legacy extensions onto the v2 fields; retain every known field."""
    warnings = []
    blocks = document['blocks']
    if version(document) == 1:
        blocks = []
        for index, block in enumerate(document['blocks']):
            definition = load('blocks.v1.schema.json')['$defs'][block['type']]
            known = definition['properties']
            extras = set(block) - set(known)
            if extras:
                warnings.append(f'block[{index}] legacy extension fields omitted during v2 migration')
            blocks.append({key: value for key, value in block.items() if key in known})
    result = dict(document, schema_version=2, blocks=blocks)
    if isinstance(result.get('scenes'), list):
        result['scenes'] = [upgrade_scene(scene) for scene in result['scenes']]
    return result, warnings


def enum(definition: str, field: str, *, scene: bool = False) -> set[str]:
    name = 'scene.v2.schema.json' if scene else 'blocks.v2.schema.json'
    return set(load(name)['$defs'][definition]['properties'][field]['enum'])


def block_prompt(mode: str = "full") -> str:
    """Output contract: JSON shape and field meanings only; field lists derive from blocks.v2.
    Full mode output must stay byte-identical to prompt v20."""
    if mode not in ("full", "summary"):
        raise ValueError(f"unknown block prompt mode: {mode!r}")
    definitions = load("blocks.v2.schema.json")["$defs"]
    common = {"id", "type", "provenance", "title", "level", "role"}

    def shape(field):
        if not isinstance(field, dict):
            return "value"
        if "const" in field:
            return json.dumps(field["const"], ensure_ascii=False)
        if "enum" in field:
            return "|".join(field["enum"])
        if field.get("type") == "array":
            return "[" + shape(field.get("items", {})) + "]"
        if field.get("type") == "integer":
            return "1-6" if field.get("minimum") == 1 and field.get("maximum") == 6 else "integer"
        return field.get("type", "value")

    rows = []
    for name in ("heading", "theory", "note", "code", "terminal", "table", "diagram"):
        definition = definitions[name]
        required = set(definition.get("required", []))
        parts = []
        for key, field in definition["properties"].items():
            if key in common and not (key == "role" and field) and not (name == "heading" and key in ("title", "level")):
                continue
            if field is False:
                continue
            parts.append(f"{key}{'' if key in required else '?'}:{shape(field)}")
        rows.append(f"{name} {{{', '.join(parts)}}}")
    heading_rule = (
        '- heading: thematic section title in the lesson language with provenance "ai-generated" '
        '(or "ai-inferred"); it carries no body content. Do not emit source heading blocks or per-chapter role summaries.'
        if mode == "summary" else
        '- heading requires exact source title and provenance "source"; carries no body content.'
    )
    provenance_rule = (
        '- provenance: "source" = verbatim source material only (code, source terminal input/error output, exact source diagram caption); '
        '"ai-generated" = content you write; "ai-inferred" = trivial restructuring wording. Summary prose uses ai-generated or ai-inferred.'
        if mode == "summary" else
        '- provenance: "source" = copied or faithfully condensed from the lesson; "ai-generated" = content you write; "ai-inferred" = trivial restructuring wording.'
    )
    title_rule = (
        '- title: short non-source title for a supplementary block; level: Markdown heading depth (#=1, ##=2, ...).'
        if mode == "summary" else
        '- title: exact source heading title for the first block of a section, or a short non-source title for a supplementary block; level: source Markdown heading depth (#=1, ##=2, ...).'
    )
    table_example_provenance = "ai-generated" if mode == "summary" else "source"
    prompt = """Return ONE strict, literal JSON object between the delimiters <<<BLOCKS and BLOCKS>>> and nothing else outside them:
<<<BLOCKS
{"schema_version": 2, "blocks": [ ... ], "scenes": [ ... ]}
BLOCKS>>>
The envelope MUST be valid standard JSON: double-quoted keys and strings, commas between elements, no trailing commas and no comments. Output data only, not code: do NOT use JavaScript expressions or executable syntax, including .map(), functions, arrow functions, template literals, comments, variables or evaluated expressions.
Every block has: "id" (unique string), "type", "provenance" ("source" | "ai-inferred" | "ai-generated"); optional "title" (string) and "level" (1-6).
Block fields (? optional):
""" + "\n".join(rows) + """
Field meanings:
""" + provenance_rule + """
""" + title_rule + """
""" + heading_rule + """
- code: "lang" language label, "source_file" lesson filename, "text" verbatim source text.
- terminal: "shell" label, "input" command, "output" result string; output_state is only for empty output.
- table: "header" list of strings; "rows" list of lists of literal strings (never use pipes or .map() to split rows). Example:
  {"id":"t1","type":"table","provenance":"{{TABLE_PROV}}","header":["Cách viết","Cách hiểu"],"rows":[["r2, r3","Thanh ghi"],["[r3]","Bộ nhớ"]]}
- diagram: "kind" is "embedded" (requires existing lesson-relative "asset_path") or "reference" (caption only, no asset_path)."""
    return prompt.replace("{{TABLE_PROV}}", table_example_provenance)


SCENE_EXAMPLE = (
    '{"schema_version":2,"id":"s","kind":"scene","caption":"Feature merges into main.",'
    '"block_ids":["b"],"entities":['
    '{"id":"a","kind":"container","label":"main","provenance":"source"},'
    '{"id":"b","kind":"container","label":"feature","provenance":"source"}],'
    '"relations":[{"id":"r","kind":"flows_to","from":"b","to":"a"}],'
    '"steps":[{"caption":"Feature merges into main.","actions":['
    '{"action":"introduce","target":"a"},{"action":"introduce","target":"b"},'
    '{"action":"introduce","target":"r"}]}]}'
)


def scene_prompt(limits: dict, profile: dict) -> str:
    """Scene output contract: field lists, vocabulary, field meanings, example and limits."""
    definitions = load('scene.v2.schema.json')['$defs']

    def shape(field):
        if '$ref' in field:
            return field['$ref'].rsplit('/', 1)[-1]
        if 'const' in field:
            return json.dumps(field['const'])
        if 'enum' in field:
            return '|'.join(field['enum'])
        if field.get('type') == 'array':
            return '[' + shape(field['items']) + ']'
        return field.get('type', 'value')

    entity_profile, relation_profile = profile_vocabulary(profile)
    rows = []
    for name in ('scene', 'entity', 'relation', 'step', 'action'):
        definition = definitions[name]
        fields = ', '.join(key + ('' if key in definition['required'] else '?') + ':' + shape(value)
                           for key, value in definition['properties'].items())
        rows.append(name + ' {' + fields + '}')
    profile_entities = '|'.join(sorted(entity_profile)) or 'none'
    profile_relations = '|'.join(sorted(relation_profile)) or 'none'
    entity_parents = ', '.join(f'{kind} -> {parent}'
                               for kind, parent in sorted(entity_profile.items())) or 'none'
    relation_parents = ', '.join(f'{kind} -> {parent}'
                                 for kind, parent in sorted(relation_profile.items())) or 'none'
    rows.extend((
        'entity.kind values: ' + '|'.join(sorted(CORE_ENTITY_KINDS)) + ' (core) plus ' + profile_entities + ' (profile)',
        'relation.kind values: ' + '|'.join(sorted(CORE_RELATION_KINDS)) + ' (core) plus ' + profile_relations + ' (profile)',
        'entity kind parents (viewer mapping only; never write the parent in kind): ' + entity_parents,
        'relation kind parents (viewer mapping only; never write the parent in kind): ' + relation_parents,
    ))
    return """Scenes (optional fields use ?; emit literal JSON values):
""" + '\n'.join(rows) + """
Use only the listed core and profile kind names in kind; write only the bare kind name, never the parent or a separator.
Field meanings: IDs unique; block_ids reference illustrated blocks; steps are ordered and introduce endpoints before relations; highlight/change/remove require active targets and incident relations are removed before entities; only change accepts label/value and relations have no value. Only entities carry provenance; scenes, relations and steps have no provenance field and are treated as ai-inferred with the AI marker.
Example (core kinds):
""" + SCENE_EXAMPLE + """
Limits: """ + ', '.join(f'{key}={value}' for key, value in limits.items())
