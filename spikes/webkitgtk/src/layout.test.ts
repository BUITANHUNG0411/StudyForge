import assert from "node:assert/strict";
import test from "node:test";
import { layoutScene, stateAtStep, wrapLabel } from "./layout.ts";
import { median, percentile, summarizeFrames } from "./metrics.ts";
import { tokens } from "./tokens.ts";
import { coreEntityKind, coreRelationKind, CORE_RELATION_KINDS } from "./vocabulary.ts";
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
    { id: "c", kind: "symbol", label: "result", provenance: "source" },
  ],
  relations: [
    { id: "r", kind: "reads", from: "b", to: "a" },
    { id: "d", kind: "configures", from: "a", to: "c", label: "sets result" },
  ],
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
    {
      caption: "Introduce result and relation",
      actions: [
        { action: "introduce", target: "c" },
        { action: "introduce", target: "d" },
      ],
    },
  ],
};

function boxesOverlap(
  a: { x: number; y: number; width: number; height: number },
  b: { x: number; y: number; width: number; height: number },
): boolean {
  return (
    Math.max(a.x, b.x) < Math.min(a.x + a.width, b.x + b.width) &&
    Math.max(a.y, b.y) < Math.min(a.y + a.height, b.y + b.height)
  );
}

test("core parents follow the coding profile map", () => {
  assert.equal(coreEntityKind("process"), "event");
  assert.equal(coreEntityKind("file"), "item");
  assert.equal(coreEntityKind("register"), "data");
  assert.equal(coreRelationKind("reads"), "uses");
  assert.equal(coreRelationKind("writes"), "flows_to");
  assert.equal(coreRelationKind("configures"), "configures");
});

test("layout is deterministic, follows introduction order and fits the plane", () => {
  const first = layoutScene(sampleScene);
  const second = layoutScene(sampleScene);
  assert.deepEqual(first, second);
  assert.equal(first.nodes.length, 3);
  assert.equal(first.edges.length, 2);
  assert.equal(first.nodes[0].coreKind, "event");
  assert.equal(first.nodes[1].coreKind, "item");
  assert.ok(first.byId.b.layer > first.byId.a.layer);
  assert.ok(first.byId.c.layer > first.byId.b.layer);
  assert.ok(first.byId.b.x > first.byId.a.x);
  assert.ok(first.byId.c.x > first.byId.b.x);
  assert.equal(first.viewBox.x, 0);
  assert.equal(first.viewBox.y, 0);
  for (const node of first.nodes) {
    assert.ok(node.x - tokens.layout.nodeHalfWidth >= first.plane.x);
    assert.ok(node.x + tokens.layout.nodeHalfWidth <= first.plane.x + first.plane.width);
    assert.ok(node.y - tokens.layout.nodeTop >= first.plane.y);
    assert.ok(node.y + tokens.layout.nodeBottom <= first.plane.y + first.plane.height);
  }
  for (const edge of first.edges) {
    assert.match(edge.path, /^M /);
    assert.ok(edge.points.length >= 2);
  }
  const boxes = first.edges
    .map((edge) => edge.label)
    .filter((label): label is NonNullable<typeof label> => Boolean(label))
    .map((label) => ({
      x: label.x - label.width / 2,
      y: label.y - label.height / 2,
      width: label.width,
      height: label.height,
    }));
  for (const box of boxes) {
    assert.ok(box.x >= first.plane.x);
    assert.ok(box.y >= first.plane.y);
    assert.ok(box.x + box.width <= first.plane.x + first.plane.width);
    assert.ok(box.y + box.height <= first.plane.y + first.plane.height);
  }
  for (let i = 0; i < boxes.length; i += 1) {
    for (let j = i + 1; j < boxes.length; j += 1) {
      assert.equal(boxesOverlap(boxes[i], boxes[j]), false);
    }
  }
});

test("edge routing avoids other tiles and relation styles use tokens", () => {
  const chain: Scene = {
    schema_version: 2,
    id: "chain",
    kind: "scene",
    caption: "Chain",
    block_ids: ["b"],
    entities: [
      { id: "a", kind: "item", label: "a", provenance: "source" },
      { id: "b", kind: "item", label: "b", provenance: "source" },
      { id: "c", kind: "item", label: "c", provenance: "source" },
    ],
    relations: [
      { id: "r1", kind: "depends_on", from: "a", to: "c" },
      { id: "r2", kind: "produces", from: "a", to: "b" },
    ],
    steps: [
      { caption: "A", actions: [{ action: "introduce", target: "a" }] },
      { caption: "B", actions: [{ action: "introduce", target: "b" }, { action: "introduce", target: "r2" }] },
      { caption: "C", actions: [{ action: "introduce", target: "c" }, { action: "introduce", target: "r1" }] },
    ],
  };
  const layout = layoutScene(chain);
  const boxes = new Map(
    layout.nodes.map((node) => [
      node.entity.id,
      {
        x: node.x - tokens.layout.nodeHalfWidth,
        y: node.y - tokens.layout.nodeTop,
        width: tokens.layout.nodeHalfWidth * 2,
        height: tokens.layout.nodeTop + tokens.layout.nodeBottom,
      },
    ]),
  );
  for (const edge of layout.edges) {
    for (let index = 0; index < edge.points.length - 1; index += 1) {
      const p = edge.points[index];
      const q = edge.points[index + 1];
      for (const [id, box] of boxes) {
        if (id === edge.fromId || id === edge.toId) continue;
        const minX = Math.max(Math.min(p.x, q.x), box.x + 2);
        const maxX = Math.min(Math.max(p.x, q.x), box.x + box.width - 2);
        const minY = Math.max(Math.min(p.y, q.y), box.y + 2);
        const maxY = Math.min(Math.max(p.y, q.y), box.y + box.height - 2);
        assert.ok(minX >= maxX || minY >= maxY, `${edge.relation.id} crosses ${id}`);
      }
    }
  }
  const depends = layout.edges.find((edge) => edge.relation.id === "r1");
  assert.ok(depends);
  assert.equal(depends.coreKind, "depends_on");
  assert.equal(depends.style.direction, "reverse");
  assert.ok(depends.startArrow);
  assert.equal(depends.endArrow, null);
  const produces = layout.edges.find((edge) => edge.relation.id === "r2");
  assert.ok(produces);
  assert.equal(produces.startArrow, null);
  assert.ok(produces.endArrow);
  const styles = CORE_RELATION_KINDS.map((kind) => JSON.stringify(tokens.relationStyles[kind]));
  assert.equal(new Set(styles).size, CORE_RELATION_KINDS.length);
});

test("step state follows introduce, highlight, change and current-step additions", () => {
  const step0 = stateAtStep(sampleScene, 0);
  assert.deepEqual([...step0.active], ["a"]);
  assert.deepEqual([...step0.added], ["a"]);
  const step1 = stateAtStep(sampleScene, 1);
  assert.deepEqual([...step1.active].sort(), ["a", "b", "r"]);
  assert.deepEqual([...step1.added].sort(), ["b", "r"]);
  assert.deepEqual([...step1.highlights], ["a"]);
  const step2 = stateAtStep(sampleScene, 2);
  assert.deepEqual([...step2.added].sort(), ["c", "d"]);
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
