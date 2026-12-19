import assert from "node:assert/strict";
import test from "node:test";
import scenesData from "./data/scenes.json";
import { layoutScene, stateAtStep, wrapLabel } from "./layout.ts";
import { median, percentile, summarizeFrames } from "./metrics.ts";
import { tokens } from "./tokens.ts";
import { coreEntityKind, coreRelationKind, CORE_RELATION_KINDS } from "./vocabulary.ts";
import type { Scene } from "./types.ts";

interface Point {
  x: number;
  y: number;
}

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

function boxesOverlap(a: { x: number; y: number; width: number; height: number }, b: { x: number; y: number; width: number; height: number }) {
  return (
    Math.max(a.x, b.x) < Math.min(a.x + a.width, b.x + b.width) &&
    Math.max(a.y, b.y) < Math.min(a.y + a.height, b.y + b.height)
  );
}

function pointOnSegment(point: Point, a: Point, b: Point): boolean {
  const cross = (point.x - a.x) * (b.y - a.y) - (point.y - a.y) * (b.x - a.x);
  if (Math.abs(cross) > 1e-6) return false;
  const dot = (point.x - a.x) * (b.x - a.x) + (point.y - a.y) * (b.y - a.y);
  if (dot < -1e-6) return false;
  return dot <= (b.x - a.x) ** 2 + (b.y - a.y) ** 2 + 1e-6;
}

function pointInPolygon(point: Point, polygon: readonly Point[]): boolean {
  let inside = false;
  for (let index = 0, previous = polygon.length - 1; index < polygon.length; previous = index, index += 1) {
    const a = polygon[previous];
    const b = polygon[index];
    if (pointOnSegment(point, a, b)) return true;
    const crosses = a.y > point.y !== b.y > point.y && point.x < ((b.x - a.x) * (point.y - a.y)) / (b.y - a.y) + a.x;
    if (crosses) inside = !inside;
  }
  return inside;
}

function orientation(a: Point, b: Point, c: Point) {
  return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
}

function properCrossing(a: Point, b: Point, c: Point, d: Point): boolean {
  return orientation(a, b, c) * orientation(a, b, d) < 0 && orientation(c, d, a) * orientation(c, d, b) < 0;
}

function segmentsCrossInclusive(a: Point, b: Point, c: Point, d: Point): boolean {
  if (properCrossing(a, b, c, d)) return true;
  return pointOnSegment(a, c, d) || pointOnSegment(b, c, d) || pointOnSegment(c, a, b) || pointOnSegment(d, a, b);
}

function segmentIntersectsPolygon(a: Point, b: Point, polygon: readonly Point[]): boolean {
  if (pointInPolygon(a, polygon) || pointInPolygon(b, polygon)) return true;
  for (let index = 0; index < polygon.length; index += 1) {
    if (segmentsCrossInclusive(a, b, polygon[index], polygon[(index + 1) % polygon.length])) return true;
  }
  return false;
}

function segmentCrossesRect(a: Point, b: Point, rect: { x: number; y: number; width: number; height: number }): boolean {
  const corners: Point[] = [
    { x: rect.x, y: rect.y },
    { x: rect.x + rect.width, y: rect.y },
    { x: rect.x + rect.width, y: rect.y + rect.height },
    { x: rect.x, y: rect.y + rect.height },
  ];
  if (pointInPolygon(a, corners) || pointInPolygon(b, corners)) return true;
  for (let index = 0; index < 4; index += 1) {
    if (segmentsCrossInclusive(a, b, corners[index], corners[(index + 1) % 4])) return true;
  }
  return false;
}

function polygonIntersectsRect(polygon: readonly Point[], rect: { x: number; y: number; width: number; height: number }): boolean {
  const corners: Point[] = [
    { x: rect.x, y: rect.y },
    { x: rect.x + rect.width, y: rect.y },
    { x: rect.x + rect.width, y: rect.y + rect.height },
    { x: rect.x, y: rect.y + rect.height },
  ];
  if (polygon.some((point) => pointInPolygon(point, corners))) return true;
  if (corners.some((corner) => pointInPolygon(corner, polygon))) return true;
  for (let index = 0; index < polygon.length; index += 1) {
    if (segmentCrossesRect(polygon[index], polygon[(index + 1) % polygon.length], rect)) return true;
  }
  return false;
}

function pointToSegmentDistance(point: Point, a: Point, b: Point): number {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const lengthSquared = dx * dx + dy * dy || 1;
  const t = Math.max(0, Math.min(1, ((point.x - a.x) * dx + (point.y - a.y) * dy) / lengthSquared));
  return Math.hypot(point.x - (a.x + t * dx), point.y - (a.y + t * dy));
}

function distanceToPolyline(point: Point, points: readonly Point[]): number {
  let best = Number.POSITIVE_INFINITY;
  for (let index = 0; index < points.length - 1; index += 1) {
    best = Math.min(best, pointToSegmentDistance(point, points[index], points[index + 1]));
  }
  return best;
}

test("core parents follow the coding profile map", () => {
  assert.equal(coreEntityKind("process"), "event");
  assert.equal(coreEntityKind("file"), "item");
  assert.equal(coreEntityKind("register"), "data");
  assert.equal(coreRelationKind("reads"), "uses");
  assert.equal(coreRelationKind("writes"), "flows_to");
  assert.equal(coreRelationKind("configures"), "configures");
});

test("layout is deterministic, follows introduction order and projects onto the isometric plane", () => {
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
  assert.ok(first.plane.depth > 0);
  for (const node of first.nodes) {
    for (const corner of node.footprint) assert.equal(pointInPolygon(corner, first.plane.polygon), true);
  }
  for (const edge of first.edges) {
    assert.match(edge.path, /^M /);
    assert.ok(edge.points.length >= 2);
  }
});

test("edge routing avoids other tiles on projected geometry and relation styles use tokens", () => {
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
  for (const edge of layout.edges) {
    for (let index = 0; index < edge.points.length - 1; index += 1) {
      for (const node of layout.nodes) {
        if (node.entity.id === edge.fromId || node.entity.id === edge.toId) continue;
        assert.equal(
          segmentIntersectsPolygon(edge.points[index], edge.points[index + 1], node.footprint),
          false,
          `${edge.relation.id} crosses ${node.entity.id}`,
        );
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

test("recorded scenes keep projected crossings, tile intersections, labels and arrows clean", () => {
  for (const sceneCase of sceneCases) {
    const scene = sceneCase.scene;
    const layout = layoutScene(scene);
    assert.deepEqual(layout, layoutScene(scene));
    for (const node of layout.nodes) {
      for (const corner of node.footprint) {
        assert.equal(pointInPolygon(corner, layout.plane.polygon), true, `${sceneCase.key} ${node.entity.id} leaves plane`);
      }
    }
    for (const edge of layout.edges) {
      for (let index = 0; index < edge.points.length - 1; index += 1) {
        const p = edge.points[index];
        const q = edge.points[index + 1];
        const dx = q.x - p.x;
        const dy = q.y - p.y;
        if (Math.hypot(dx, dy) > 0.5) {
          const slope = Math.abs(dy / dx);
          assert.ok(Math.abs(slope - Math.tan(Math.PI / 6)) < 0.03, `${sceneCase.key} ${edge.relation.id} is not an isometric diagonal`);
        }
        for (const node of layout.nodes) {
          if (node.entity.id === edge.fromId || node.entity.id === edge.toId) continue;
          assert.equal(
            segmentIntersectsPolygon(p, q, node.footprint),
            false,
            `${sceneCase.key} ${edge.relation.id} crosses ${node.entity.id}`,
          );
        }
      }
      const direction = edge.style.arrowhead === "none" ? null : edge.style.direction;
      if (direction === "forward" || direction === "both") assert.ok(edge.endArrow, `${sceneCase.key} missing end arrow`);
      else assert.equal(edge.endArrow, null);
      if (direction === "reverse" || direction === "both") assert.ok(edge.startArrow, `${sceneCase.key} missing start arrow`);
      else assert.equal(edge.startArrow, null);
      for (const geometry of [edge.startArrow, edge.endArrow]) {
        if (!geometry) continue;
        const tip = { x: geometry.tipX, y: geometry.tipY };
        assert.ok(distanceToPolyline(tip, edge.points) < 1e-3, `${sceneCase.key} ${edge.relation.id} arrow detached`);
      }
    }
    for (let i = 0; i < layout.edges.length; i += 1) {
      for (let j = i + 1; j < layout.edges.length; j += 1) {
        const firstEdge = layout.edges[i];
        const secondEdge = layout.edges[j];
        for (let a = 0; a < firstEdge.points.length - 1; a += 1) {
          for (let b = 0; b < secondEdge.points.length - 1; b += 1) {
            assert.equal(
              properCrossing(firstEdge.points[a], firstEdge.points[a + 1], secondEdge.points[b], secondEdge.points[b + 1]),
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
      for (const corner of [
        { x: rect.x, y: rect.y },
        { x: rect.x + rect.width, y: rect.y },
        { x: rect.x + rect.width, y: rect.y + rect.height },
        { x: rect.x, y: rect.y + rect.height },
      ]) {
        assert.equal(pointInPolygon(corner, layout.plane.polygon), true, `${sceneCase.key} label leaves plane`);
      }
      for (const node of layout.nodes) {
        assert.equal(polygonIntersectsRect(node.footprint, rect), false, `${sceneCase.key} label overlaps tile ${node.entity.id}`);
      }
      for (const edgeItem of layout.edges) {
        for (let index = 0; index < edgeItem.points.length - 1; index += 1) {
          assert.equal(
            segmentCrossesRect(edgeItem.points[index], edgeItem.points[index + 1], rect),
            false,
            `${sceneCase.key} label overlaps edge ${edgeItem.relation.id}`,
          );
        }
      }
      assert.ok(
        distanceToPolyline({ x: label.x, y: label.y }, edge.points) <= tokens.layout.relationLabelMaxDistance + 1e-6,
        `${sceneCase.key} ${edge.relation.id} label is far from its edge`,
      );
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
  assert.deepEqual(wrapLabel("200 mL of room-temperature water"), ["200 mL of", "room-temperature", "water"]);
  assert.equal(median([1, 3, 2]), 2);
  assert.equal(percentile([1, 2, 3, 4, 5], 0.95), 5);
  const summary = summarizeFrames([16, 17, 40], 16.666);
  assert.equal(summary.droppedFrames, 1);
  assert.equal(summary.medianFrameMs, 17);
});
