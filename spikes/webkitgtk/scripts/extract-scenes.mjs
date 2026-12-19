import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "../../..");
const outputPath = path.resolve(here, "../src/data/scenes.json");

const specs = [
  {
    key: "gpio",
    language: "vi",
    fixture: "tests/fixtures/vi_gpio_v15_live/attempt0.raw.txt",
  },
  {
    key: "maths",
    language: "vi",
    fixture: "tests/fixtures/eval_v16_live/04-maths-formulas.attempt0.raw.txt",
  },
  {
    key: "lab",
    language: "en",
    fixture: "tests/fixtures/eval_v16_live/06-long-lab-rerun.attempt0.raw.txt",
  },
];

function parseDelimitedResponse(text) {
  const startMarker = "<<<BLOCKS";
  const endMarker = "BLOCKS>>>";
  const markerStart = text.indexOf(startMarker);
  const markerEnd = text.indexOf(endMarker, markerStart + startMarker.length);
  if (markerStart < 0 || markerEnd < 0) {
    throw new Error("response is missing BLOCKS delimiters");
  }
  const bodyStart = text.indexOf("{", markerStart);
  const bodyEnd = text.lastIndexOf("}", markerEnd);
  if (bodyStart < 0 || bodyEnd < bodyStart) {
    throw new Error("response does not contain a JSON object");
  }
  return JSON.parse(text.slice(bodyStart, bodyEnd + 1));
}

function normalizeScene(scene) {
  if (!Array.isArray(scene.entities) || !Array.isArray(scene.relations) || !Array.isArray(scene.steps)) {
    throw new Error("unexpected scene shape");
  }
  return {
    schema_version: 2,
    id: scene.id,
    kind: "scene",
    caption: scene.caption,
    block_ids: scene.block_ids,
    entities: scene.entities.map((entity) => {
      const normalized = {
        id: entity.id,
        kind: entity.kind,
        label: entity.label,
        provenance: entity.provenance,
      };
      if (entity.value !== undefined) normalized.value = entity.value;
      return normalized;
    }),
    relations: scene.relations.map((relation) => {
      const normalized = {
        id: relation.id,
        kind: relation.kind,
        from: relation.from,
        to: relation.to,
      };
      if (relation.label !== undefined) normalized.label = relation.label;
      return normalized;
    }),
    steps: scene.steps.map((step) => ({
      caption: step.caption,
      actions: step.actions.map((action) => {
        const normalized = { action: action.action, target: action.target };
        if (action.label !== undefined) normalized.label = action.label;
        if (action.value !== undefined) normalized.value = action.value;
        return normalized;
      }),
    })),
  };
}

const scenes = [];
for (const spec of specs) {
  const raw = await readFile(path.join(repoRoot, spec.fixture), "utf8");
  const document = parseDelimitedResponse(raw);
  if (!Array.isArray(document.scenes) || document.scenes.length !== 1) {
    throw new Error(`${spec.fixture}: expected exactly one scene, found ${document.scenes?.length}`);
  }
  const scene = normalizeScene(document.scenes[0]);
  scenes.push({
    key: spec.key,
    language: spec.language,
    fixture: spec.fixture,
    scene,
  });
}

await writeFile(
  outputPath,
  `${JSON.stringify({ scenes }, null, 2)}\n`,
  "utf8",
);
console.log(`Wrote ${outputPath} (${scenes.map((item) => `${item.key}:${item.scene.steps.length} steps`).join(", ")})`);
