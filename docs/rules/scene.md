# Scene contract rules

Scenes turn part of a lesson into a step-by-step isometric (2.5D) structure the learner can walk through. This file sets the rules the scene schema in `contracts/` must follow. The exact field names are decided in the contract task; these rules are not.

## Division of work

- **The AI describes meaning only:** which steps a process has, which entities appear in each step, how they relate, and a short caption per step.
- **The AI never describes appearance:** no coordinates, sizes, angles, colors, styles, icons by file name, SVG, CSS or code for drawing.
- **The viewer owns appearance:** a deterministic layout function places entities, and a fixed library of viewer components draws them. The same scene data always produces the same picture.

## Vocabulary

- Entity kinds and relation kinds come from a fixed, versioned vocabulary defined in `contracts/` (for example: file, tool, process, memory region, register, device, signal; and relations such as produces, reads, writes, contains, flows to, configures). Subject profiles may add kinds only by extending the vocabulary in `contracts/`, never in a prompt alone.
- Every kind has a viewer component. An unknown kind renders as a generic labelled box and logs a warning; it never breaks the scene.
- Steps are ordered. A step introduces, highlights, changes or removes entities and relations already declared in the scene.

## Fidelity

- Every entity label, value, number, hex value, register, file name and command in a scene must appear in the lesson source. The validator checks this mechanically, the same way it checks verbatim code.
- A scene or step that restructures source content is `ai-inferred`; any wording not traceable to the source makes it `ai-generated`. Both show the AI marker in the viewer.
- A scene never adds facts absent from the lesson. When the lesson does not describe a process clearly enough, emit no scene; the text blocks remain the complete lesson.

## Placement and limits

- Scenes are optional additions placed next to the blocks they illustrate, referenced by block ID. The block list stays complete and readable on its own.
- Limits (entities per scene, steps per scene, scenes per lesson, label length) live in `config.toml`. The validator enforces them; the viewer must handle the maximum smoothly.
- An invalid scene is dropped with a logged warning and a captioned placeholder. It never fails the lesson.

## Testing

- Every vocabulary kind has a fixture scene and a screenshot test in the viewer.
- Validator tests cover: untraceable label, invented number, unknown kind, step referencing an undeclared entity, limits exceeded, and missing provenance.
- Layout is deterministic: a test renders the same scene twice and compares the output.
