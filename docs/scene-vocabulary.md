# Scene vocabulary v2: core and coding profile

The viewer contract has a small subject-agnostic core. Profiles may extend it
without changing the core; each added kind declares exactly one core parent.
The versioned machine-readable parent map is [coding.scenes.v1.json](../profiles/coding.scenes.v1.json), validated by [scene-vocabulary.v1.schema.json](../contracts/scene-vocabulary.v1.schema.json).

## Core vocabulary

Entities: `item`, `container`, `actor`, `data`, `location`, `event`.
Relations: `produces`, `transforms`, `contains`, `flows_to`, `uses`,
`depends_on`, `configures`.

These kinds describe objects, groupings, participants, information, places,
occurrences and general relationships. They fit programming, mathematics,
science and general lessons without encoding a subject's terminology.

## Coding profile extensions

| Kind | Type | Core parent |
|---|---|---|
| `file` | entity | `item` |
| `tool` | entity | `actor` |
| `process` | entity | `event` |
| `memory_region` | entity | `location` |
| `register` | entity | `data` |
| `device` | entity | `item` |
| `signal` | entity | `data` |
| `section` | entity | `container` |
| `symbol` | entity | `data` |
| `reads` | relation | `uses` |
| `writes` | relation | `transforms` |
| `invokes` | relation | `depends_on` |
| `copies_to` | relation | `transforms` |
| `maps_to` | relation | `depends_on` |

A lesson may use core kinds plus the selected profile's extensions. Invalid
parent names, attempts to redefine core kinds and unselected profile kinds are
contract errors. The prompt includes only the core and selected profile kinds.

The viewer draws a profile kind as its declared core parent whenever it has no
dedicated component. Adding a subject means adding profile kinds and parent
mappings; it never means changing the core vocabulary.

The vocabulary names meaning, not appearance or simulation. Conditions,
address arithmetic, circuits and timing remain source-grounded captions; the
viewer draws any profile kind as its core parent when no dedicated component
exists.
