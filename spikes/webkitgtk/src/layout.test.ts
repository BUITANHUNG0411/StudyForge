import assert from "node:assert/strict";
import test from "node:test";
import { layoutScene, stateAtStep, wrapLabel } from "./layout.ts";
import { median, percentile, summarizeFrames } from "./metrics.ts";
import { coreEntityKind, coreRelationKind } from "./vocabulary.ts";
import type { Scene } from "./types.ts";

const sampleScene: Scene = {
  schema_version: 2,
  id: "sample",
  kind: "scene",
  caption: "Sample scene",
  block_ids: ["b1"],
  entities: [
    { id: "a", kind: "process", label: "Start", provenance: "source" },
    { id: "b", kind: "file", label: "main.c", value: "source", provenance: "source" },
  ],
  relations: [{ id: "r", kind: "reads", from: "b", to: "a" }],
  steps: [
    {
      caption: "Introduce start",
      actions: [{ action: "introduce", target: "a" }],
    },
    {
      caption: "Introduce file and relation",
      actions: [
        { action: "introduce", target: "b" },
        { action: "introduce", target: "r" },
        { action: "highlight", target: "a" },
      ],
    },
  ],
};

test("core parents follow the coding profile map", () => {
  assert.equal(coreEntityKind("process"), "event");
  assert.equal(coreEntityKind("file"), "item");
  assert.equal(coreEntityKind("register"), "data");
  assert.equal(coreRelationKind("reads"), "uses");
  assert.equal(coreRelationKind("writes"), "flows_to");
  assert.equal(coreRelationKind("configures"), "configures");
});

test("layout is deterministic and positions every entity and relation", () => {
  const first = layoutScene(sampleScene);
  const second = layoutScene(sampleScene);
  assert.deepEqual(first, second);
  assert.equal(first.nodes.length, 2);
  assert.equal(first.edges.length, 1);
  assert.equal(first.nodes[0].coreKind, "event");
  assert.equal(first.nodes[1].coreKind, "item");
  assert.match(first.edges[0].path, /^M /);
  assert.ok(first.nodes.every((node) => node.x > 0 && node.x < first.width));
  assert.ok(first.nodes.every((node) => node.y > 0 && node.y < first.height));
});

test("step state follows introduce, highlight and change actions", () => {
  const step0 = stateAtStep(sampleScene, 0);
  assert.deepEqual([...step0.active], ["a"]);
  const step1 = stateAtStep(sampleScene, 1);
  assert.deepEqual([...step1.active].sort(), ["a", "b", "r"]);
  assert.deepEqual([...step1.highlights], ["a"]);
});

test("wrapping and frame statistics are deterministic", () => {
  assert.deepEqual(wrapLabel("200 mL of room-temperature water"), [
    "200 mL of",
    "room-temperature",
    "water",
  ]);
  assert.equal(median([1, 3, 2]), 2);
  assert.equal(percentile([1, 2, 3, 4, 5], 0.95), 5);
  const summary = summarizeFrames([16, 17, 40], 16.666);
  assert.equal(summary.droppedFrames, 1);
  assert.equal(summary.medianFrameMs, 17);
});
