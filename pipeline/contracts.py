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
    if name not in {'blocks.v1.schema.json', 'blocks.v2.schema.json', 'scene.v1.schema.json'}:
        raise ValueError('unknown contract')
    return json.loads((ROOT / name).read_text(encoding='utf-8'))


def _no_remote(uri: str) -> Resource:
    raise NoSuchResource(ref=uri)


@lru_cache(maxsize=1)
def registry() -> Registry:
    result = Registry(retrieve=_no_remote)
    for name in ('blocks.v1.schema.json', 'blocks.v2.schema.json', 'scene.v1.schema.json'):
        contract = load(name)
        Draft202012Validator.check_schema(contract)
        result = result.with_resource(contract['$id'], Resource.from_contents(contract))
    return result


def errors(value: Any, name: str, definition: str | None = None) -> list[str]:
    contract = load(name)
    if definition:
        contract = {'$ref': contract['$id'] + '#/$defs/' + definition}
    validator = Draft202012Validator(contract, registry=registry())
    return [f"{'.'.join(map(str, error.absolute_path)) or '$'}: {error.message}"
            for error in validator.iter_errors(value)]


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


def enum(definition: str, field: str, *, scene: bool = False) -> set[str]:
    name = 'scene.v1.schema.json' if scene else 'blocks.v2.schema.json'
    return set(load(name)['$defs'][definition]['properties'][field]['enum'])
