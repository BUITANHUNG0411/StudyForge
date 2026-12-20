# Scene contract rules

Scenes turn part of a lesson into a step-by-step isometric (2.5D) structure the learner can walk through. This file sets the rules the scene schema in `contracts/` must follow. The exact field names are decided in the contract task; these rules are not.

## Division of work

- **The AI describes meaning only:** which steps a process has, which entities appear in each step, how they relate, and a short caption per step.
- **The AI never describes appearance:** no coordinates, sizes, angles, colors, styles, icons by file name, SVG, CSS or code for drawing.
- **The viewer owns appearance:** a deterministic layout function places entities, and a fixed library of viewer components draws them. The same scene data always produces the same picture.

## Vocabulary

- `contracts/scene-vocabulary.v1.schema.json` defines the small subject-agnostic
  core entity and relation kinds. Versioned profile maps live beside each
  subject profile in `profiles/<name>.scenes.v1.json`; each profile kind must
  map to exactly one valid core parent. A lesson may use core kinds and only
  the selected profile's additions.
- Adding a subject means adding profile kinds and parent mappings, never
  changing the core. The viewer draws any profile kind as its core parent when
  it has no dedicated component. Unknown or unselected kinds are rejected at
  validation; the viewer's fallback is for known profile kinds without a
  dedicated drawing component.
- Steps are ordered. A step introduces, highlights, changes or removes declared
  entities and relations.

## Fidelity

- Entity labels and values are facts and must appear verbatim in the lesson source. Relation labels are optional, including changed relation labels. Every technical token anywhere in a scene (number, hex value, register, file name, command, code identifier) must appear in the lesson source. The validator checks this mechanically, the same way it checks verbatim code.
- Step captions and relation labels are explanations: ordinary words in the lesson language need not appear in the source, while technical tokens inside them still must.
- Only entities carry provenance. Relations and steps have no provenance field; consumers treat them, and the scene as a whole, as `ai-inferred` and show the AI marker. New v2 scenes must not put provenance on the scene, relations or steps. Older recorded v1 scenes that include scene, relation or step provenance remain valid and are projected onto v2 with those fields ignored.
- A process described only in text becomes a scene, not a reference diagram. A reference diagram placeholder remains for an unusable image or for a text-described visual that cannot be expressed with the scene vocabulary.
- Diagram captions keep block provenance: only an exact source sentence is `source`; a caption that restates or combines source prose is `ai-inferred`; new wording is `ai-generated`.
- A scene never adds facts absent from the lesson. When the lesson does not describe a process clearly enough, emit no scene; the text blocks remain the complete lesson.

## Placement and limits

- Scenes are optional additions placed next to the blocks they illustrate, referenced by block ID. The block list stays complete and readable on its own.
- Limits (entities per scene, steps per scene, scenes per lesson, label length) live in `config.toml`. The validator enforces them; the viewer must handle the maximum smoothly.
- An invalid scene is dropped with a logged warning and a captioned placeholder. It never fails the lesson. The single strict-schema exception is that before validation a missing constant discriminator field (`kind: "scene"`, and `schema_version` when unambiguous) is filled with an info warning; nothing else is repaired and any other error still drops the scene.

## Testing

- Core kinds and profile extensions have contract fixtures. The viewer can add screenshot tests when it exists.
- Validator tests cover: untraceable label, invented number, unknown kind, step referencing an undeclared entity, limits exceeded, missing entity provenance, and legacy v1 scene acceptance.
- Layout is deterministic: a test renders the same scene twice and compares the output.
