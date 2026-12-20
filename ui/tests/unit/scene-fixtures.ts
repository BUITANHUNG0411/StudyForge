import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import type { BlocksDocument, SceneDocument, SceneScene } from "../../src/generated/contracts";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "..", "..", "..");

const FIXTURES: Record<string, string> = {
  "vi-gpio.md": "tests/fixtures/vi_gpio_v15_live/attempt0.raw.txt",
  "04-maths-formulas.md": "tests/fixtures/eval_v16_live/04-maths-formulas.attempt0.raw.txt",
  "06-long-lab.md": "tests/fixtures/eval_v16_live/06-long-lab-rerun.attempt0.raw.txt",
};

function upgradeScene(scene: Record<string, unknown>): SceneDocument {
  if (scene.schema_version !== 1) return scene as unknown as SceneDocument;
  const upgraded: Record<string, unknown> = { ...scene, schema_version: 2 };
  delete upgraded.provenance;
  if (Array.isArray(upgraded.relations)) {
    upgraded.relations = upgraded.relations.map((relation) => {
      const { provenance: _provenance, ...rest } = relation as Record<string, unknown>;
      return rest;
    });
  }
  if (Array.isArray(upgraded.steps)) {
    upgraded.steps = upgraded.steps.map((step) => {
      const { provenance: _provenance, ...rest } = step as Record<string, unknown>;
      return rest;
    });
  }
  return upgraded as unknown as SceneDocument;
}

export function recordedDocument(lessonName: string): BlocksDocument {
  const relative = FIXTURES[lessonName];
  if (!relative) throw new Error(`no recorded fixture for ${lessonName}`);
  const raw = readFileSync(path.join(repoRoot, relative), "utf8");
  const match = raw.match(/<<<BLOCKS\s*([\s\S]*?)\s*BLOCKS>>>/);
  if (!match) throw new Error(`recorded fixture has no BLOCKS region: ${relative}`);
  const body = match[1]
    .replace(/^```\w*\s*/, "")
    .replace(/\s*```$/, "")
    .trim();
  const parsed = JSON.parse(body) as { blocks: BlocksDocument["blocks"]; scenes?: Record<string, unknown>[] };
  return {
    schema_version: 2,
    blocks: parsed.blocks,
    scenes: (parsed.scenes ?? []).map(upgradeScene),
  };
}

export interface RecordedSceneCase {
  key: "gpio" | "maths" | "lab";
  lesson: string;
  language: "vi" | "en";
  scene: SceneScene;
}

export const recordedSceneCases: RecordedSceneCase[] = [
  { key: "gpio", lesson: "vi-gpio.md", language: "vi", scene: recordedDocument("vi-gpio.md").scenes?.[0] as SceneScene },
  {
    key: "maths",
    lesson: "04-maths-formulas.md",
    language: "vi",
    scene: recordedDocument("04-maths-formulas.md").scenes?.[0] as SceneScene,
  },
  { key: "lab", lesson: "06-long-lab.md", language: "en", scene: recordedDocument("06-long-lab.md").scenes?.[0] as SceneScene },
];
