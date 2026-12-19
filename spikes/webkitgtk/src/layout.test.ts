import assert from "node:assert/strict";
import test from "node:test";
import scenesData from "./data/scenes.json";
import { layoutScene, stateAtStep, wrapLabel, type SceneLayout } from "./layout.ts";
import { median, percentile, summarizeFrames } from "./metrics.ts";
import { tokens } from "./tokens.ts";
import { coreEntityKind, coreRelationKind, CORE_RELATION_KINDS } from "./vocabulary.ts";
import type { Scene } from "./types.ts";

const sceneCases = (scenesData as { scenes: Array<{ key: string; scene: Scene }> }).scenes;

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

function pointOfBox(x: number, y: number) {
  return { x, y };
}

function orientation(a: { x: number; y: number }, b: { x: number; y: number }, c: { x: number; y: number }) {
  return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
}

function properCrossing(
  a: { x: number; y: number },
  b: { x: number; y: number },
  c: { x: number; y: number },
  d: { x: number; y: number },
): boolean {
  return orientation(a, b, c) * orientation(a, b, d) < 0 && orientation(c, d, a) * orientation(c, d, b) < 0;
}

function segmentIntersectsBox(
  a: { x: number; y: number },
  b: { x: number; y: number },
  box: { x: number; y: number; width: number; height: number },
): boolean {
  const minX = box.x;
  const maxX = box.x + box.width;
  const minY = box.y;
  const maxY = box.y + box.height;
  if (Math.max(a.x, b.x) < minX || Math.min(a.x, b.x) > maxX) return false;
  if (Math.max(a.y, b.y) < minY || Math.min(a.y, b.y) > maxY) return false;
  if (Math.abs(b.y - a.y) < 1e-9) return a.y > minY && a.y < maxY;
  if (Math.abs(b.x - a.x) < 1e-9) return a.x > minX && a.x < maxX;
  return true;
}

function pointToSegmentDistance(
  point: { x: number; y: number },
  a: { x: number; y: number },
  b: { x: number; y: number },
): number {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const lengthSquared = dx * dx + dy * dy || 1;
  const t = Math.max(0, Math.min(1, ((point.x - a.x) * dx + (point.y - a.y) * dy) / lengthSquared));
  return Math.hypot(point.x - (a.x + t * dx), point.y - (a.y + t * dy));
}

function nodeBoxes(layout: SceneLayout) {
  return new Map(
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
  const boxes = nodeBoxes(layout);
  for (const edge of layout.edges) {
    for (let index = 0; index < edge.points.length - 1; index += 1) {
      const p = edge.points[index];
      const q = edge.points[index + 1];
      for (const [id, box] of boxes) {
        if (id === edge.fromId || id === edge.toId) continue;
        assert.equal(segmentIntersectsBox(p, q, box), false, `${edge.relation.id} crosses ${id}`);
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

test("recorded scenes route around tiles without crossing edges and place labels cleanly", () => {
  for (const sceneCase of sceneCases) {
    const scene = sceneCase.scene;
    const layout = layoutScene(scene);
    const first = layoutScene(scene);
    assert.deepEqual(layout, first);
    const boxes = nodeBoxes(layout);
    for (const node of layout.nodes) {
      const box = boxes.get(node.entity.id);
      assert.ok(box);
      assert.ok(box.x >= layout.plane.x);
      assert.ok(box.y >= layout.plane.y);
      assert.ok(box.x + box.width <= layout.plane.x + layout.plane.width);
      assert.ok(box.y + box.height <= layout.plane.y + layout.plane.height);
    }
    for (const edge of layout.edges) {
      for (let index = 0; index < edge.points.length - 1; index += 1) {
        const p = edge.points[index];
        const q = edge.points[index + 1];
        for (const [id, box] of boxes) {
          if (id === edge.fromId || id === edge.toId) continue;
          assert.equal(segmentIntersectsBox(p, q, box), false, `${sceneCase.key} ${edge.relation.id} crosses ${id}`);
        }
      }
      const arrow = edge.style.arrowhead === "none" ? null : edge.style.direction;
      if (arrow === "forward" || arrow === "both") assert.ok(edge.endArrow, `${sceneCase.key} missing end arrow`);
      else assert.equal(edge.endArrow, null);
      if (arrow === "reverse" || arrow === "both") assert.ok(edge.startArrow, `${sceneCase.key} missing start arrow`);
      else assert.equal(edge.startArrow, null);
      for (const geometry of [edge.startArrow, edge.endArrow]) {
        if (!geometry) continue;
        let distance = Infinity;
        for (let index = 0; index < edge.points.length - 1; index += 1) {
          distance = Math.min(
            distance,
            pointToSegmentDistance(
              { x: geometry.tipX, y: geometry.tipY },
              edge.points[index],
              edge.points[index + 1],
            ),
          );
        }
        assert.ok(distance < 1e-3, `${sceneCase.key} ${edge.relation.id} arrow detached by ${distance}`);
      }
    }
    for (let i = 0; i < layout.edges.length; i += 1) {
      for (let j = i + 1; j < layout.edges.length; j += 1) {
        const firstEdge = layout.edges[i];
        const secondEdge = layout.edges[j];
        for (let a = 0; a < firstEdge.points.length - 1; a += 1) {
          for (let b = 0; b < secondEdge.points.length - 1; b += 1) {
            assert.equal(
              properCrossing(
                firstEdge.points[a],
                firstEdge.points[a + 1],
                secondEdge.points[b],
                secondEdge.points[b + 1],
              ),
              false,
              `${sceneCase.key} ${firstEdge.relation.id} crosses ${secondEdge.relation.id}`,
            );
          }
        }
      }
    }
    const labeled = layout.edges.filter((edge) => edge.relation.label !== undefined);
    for (const edge of labeled) {
      assert.ok(edge.label, `${sceneCase.key} ${edge.relation.id} lost its label`);
    }
    const labelRects = labeled.map((edge) => {
      const label = edge.label!;
      const rect = {
        x: label.x - label.width / 2,
        y: label.y - label.height / 2,
        width: label.width,
        height: label.height,
      };
      assert.ok(rect.x >= layout.plane.x);
      assert.ok(rect.y >= layout.plane.y);
      assert.ok(rect.x + rect.width <= layout.plane.x + layout.plane.width);
      assert.ok(rect.y + rect.height <= layout.plane.y + layout.plane.height);
      for (const box of boxes.values()) assert.equal(boxesOverlap(rect, box), false, `${sceneCase.key} label overlaps tile`);
      for (const edgeItem of layout.edges) {
        for (let index = 0; index < edgeItem.points.length - 1; index += 1) {
          assert.equal(
            segmentIntersectsBox(edgeItem.points[index], edgeItem.points[index + 1], rect),
            false,
            `${sceneCase.key} label overlaps edge ${edgeItem.relation.id}`,
          );
        }
      }
      return rect;
    });
    for (let i = 0; i < labelRects.length; i += 1) {
      for (let j = i + 1; j < labelRects.length; j += 1) {
        assert.equal(boxesOverlap(labelRects[i], labelRects[j]), false);
      }
    }
  }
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
