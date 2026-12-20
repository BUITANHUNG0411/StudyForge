import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { SceneScene } from "../../src/generated/contracts";
import { tokens } from "../../src/tokens";
import { strings } from "../../src/strings";
import {
  clampStep,
  fitNodeLabel,
  labelRect,
  layoutScene,
  stateAtStep,
  stepForKey,
  wrapLabel,
  type SceneLayout,
} from "../../src/scene/layout";
import {
  boxesOverlap,
  distanceToPolygonBoundary,
  distanceToPolyline,
  pointInPolygon,
  polygonHorizontalSpan,
  polygonIntersectsRect,
  projectFlatPoint,
  projectLocalPoints,
  properIntersection,
  rectCorners,
  segmentCrossesRect,
  segmentIntersectsPolygon,
  shapeFlatPoints,
} from "../../src/scene/shapes";
import { CORE_ENTITY_KINDS, CORE_RELATION_KINDS, coreEntityKind, coreRelationKind } from "../../src/scene/vocabulary";
import { SceneViewer } from "../../src/scene/SceneViewer";
import { EntityShape } from "../../src/scene/EntityShape";
import { recordedSceneCases } from "./scene-fixtures";

const sampleScene: SceneScene = {
  schema_version: 2,
  id: "sample_scene_id",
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
    { caption: "Introduce start", actions: [{ action: "introduce", target: "a" }] },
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

function crossProduct(a: { x: number; y: number }, b: { x: number; y: number }, c: { x: number; y: number }) {
  return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
}

function properCrossing(
  a: { x: number; y: number },
  b: { x: number; y: number },
  c: { x: number; y: number },
  d: { x: number; y: number },
) {
  return crossProduct(a, b, c) * crossProduct(a, b, d) < -1e-6 && crossProduct(c, d, a) * crossProduct(c, d, b) < -1e-6;
}

function strictlyInsidePolygon(point: { x: number; y: number }, polygon: readonly { x: number; y: number }[]): boolean {
  return pointInPolygon(point, polygon) && distanceToPolygonBoundary(point, polygon) > 1e-4;
}

function assertRecordedGeometry(sceneCase: (typeof recordedSceneCases)[number]) {
  const layout: SceneLayout = layoutScene(sceneCase.scene);
  expect(layout).toEqual(layoutScene(sceneCase.scene));
  expect(layout.edges).toHaveLength(sceneCase.scene.relations.length);
  for (const node of layout.nodes) {
    for (const corner of node.footprint) {
      expect(pointInPolygon(corner, layout.plane.polygon), `${sceneCase.key} ${node.entity.id} leaves plane`).toBe(true);
    }
  }
  for (const edge of layout.edges) {
    expect(edge.points.length).toBeGreaterThanOrEqual(2);
    expect(edge.path.startsWith("M ")).toBe(true);
    for (let index = 0; index < edge.points.length - 1; index += 1) {
      const p = edge.points[index];
      const q = edge.points[index + 1];
      const dx = q.x - p.x;
      const dy = q.y - p.y;
      if (Math.hypot(dx, dy) > 0.5) {
        expect(Math.abs(Math.abs(dy / dx) - Math.tan(Math.PI / 6)), `${sceneCase.key} ${edge.relation.id} not isometric`).toBeLessThan(0.03);
      }
      for (const node of layout.nodes) {
        if (node.entity.id === edge.fromId || node.entity.id === edge.toId) continue;
        expect(
          segmentIntersectsPolygon(p, q, node.footprint),
          `${sceneCase.key} ${edge.relation.id} crosses ${node.entity.id}`,
        ).toBe(false);
      }
      for (const fraction of [0.2, 0.4, 0.6, 0.8]) {
        const sample = { x: p.x + (q.x - p.x) * fraction, y: p.y + (q.y - p.y) * fraction };
        for (const node of layout.nodes) {
          expect(
            strictlyInsidePolygon(sample, node.shape) || strictlyInsidePolygon(sample, node.topShape),
            `${sceneCase.key} ${edge.relation.id} hidden under ${node.entity.id}`,
          ).toBe(false);
        }
      }
    }
    const direction = edge.style.arrowhead === "none" ? null : edge.style.direction;
    if (direction === "forward" || direction === "both") expect(edge.endArrow).not.toBeNull();
    else expect(edge.endArrow).toBeNull();
    if (direction === "reverse" || direction === "both") expect(edge.startArrow).not.toBeNull();
    else expect(edge.startArrow).toBeNull();
    const checkArrow = (
      geometry: { tipX: number; tipY: number; dirX: number; dirY: number } | null,
      endpointIndex: number,
      neighbourIndex: number,
      nodeId: string,
    ) => {
      if (!geometry) return;
      const tip = { x: geometry.tipX, y: geometry.tipY };
      const endpoint = edge.points[endpointIndex];
      const neighbour = edge.points[neighbourIndex];
      expect(Math.hypot(tip.x - endpoint.x, tip.y - endpoint.y)).toBeLessThan(1e-6);
      expect(distanceToPolyline(tip, edge.points)).toBeLessThan(1e-3);
      const node = layout.byId[nodeId];
      const boundaryDistance = Math.min(
        distanceToPolygonBoundary(tip, node.shape),
        distanceToPolygonBoundary(tip, node.topShape),
      );
      expect(boundaryDistance, `${sceneCase.key} ${edge.relation.id} arrow off shape`).toBeLessThan(1e-3);
      const dx = endpoint.x - neighbour.x;
      const dy = endpoint.y - neighbour.y;
      const length = Math.hypot(dx, dy) || 1;
      expect(geometry.dirX).toBeCloseTo(dx / length, 5);
      expect(geometry.dirY).toBeCloseTo(dy / length, 5);
      const arrowLength = tokens.scene.layout.arrowLength;
      const arrowHalf = tokens.scene.layout.arrowHalfWidth;
      const perpX = -geometry.dirY;
      const perpY = geometry.dirX;
      let arrowSamples = 0;
      let coveredSamples = 0;
      for (const fraction of [0.25, 0.5, 0.75, 1]) {
        const distance = arrowLength * fraction;
        for (const offset of [-arrowHalf, 0, arrowHalf]) {
          const sample = {
            x: tip.x - geometry.dirX * distance + perpX * offset,
            y: tip.y - geometry.dirY * distance + perpY * offset,
          };
          arrowSamples += 1;
          const covered = layout.nodes.some(
            (anyNode) =>
              strictlyInsidePolygon(sample, anyNode.shape) || strictlyInsidePolygon(sample, anyNode.topShape),
          );
          if (offset === 0) {
            expect(
              covered,
              `${sceneCase.key} ${edge.relation.id} arrowhead centreline hidden by a tile`,
            ).toBe(false);
          }
          if (covered) coveredSamples += 1;
        }
      }
      expect(
        coveredSamples,
        `${sceneCase.key} ${edge.relation.id} arrowhead mostly covered by tiles`,
      ).toBeLessThanOrEqual(arrowSamples * 0.25);
    };
    checkArrow(edge.startArrow, 0, 1, edge.fromId);
    checkArrow(edge.endArrow, edge.points.length - 1, edge.points.length - 2, edge.toId);
  }
  for (let i = 0; i < layout.edges.length; i += 1) {
    for (let j = i + 1; j < layout.edges.length; j += 1) {
      const first = layout.edges[i];
      const second = layout.edges[j];
      for (let a = 0; a < first.points.length - 1; a += 1) {
        for (let b = 0; b < second.points.length - 1; b += 1) {
          expect(
            properCrossing(first.points[a], first.points[a + 1], second.points[b], second.points[b + 1]),
            `${sceneCase.key} ${first.relation.id} crosses ${second.relation.id}`,
          ).toBe(false);
        }
      }
    }
  }
  const labeled = layout.edges.filter((edge) => edge.relation.label !== undefined);
  for (const edge of labeled) {
    expect(edge.label, `${sceneCase.key} ${edge.relation.id} lost its label`).not.toBeNull();
  }
  const labelRects = labeled.map((edge) => {
    const label = edge.label!;
    const rect = labelRect(label);
    for (const corner of rectCorners(rect)) {
      expect(pointInPolygon(corner, layout.plane.polygon), `${sceneCase.key} label leaves plane`).toBe(true);
    }
    for (const node of layout.nodes) {
      expect(
        polygonIntersectsRect(node.footprint, rect),
        `${sceneCase.key} label overlaps tile ${node.entity.id}`,
      ).toBe(false);
    }
    for (const edgeItem of layout.edges) {
      for (let index = 0; index < edgeItem.points.length - 1; index += 1) {
        expect(
          segmentCrossesRect(edgeItem.points[index], edgeItem.points[index + 1], rect),
          `${sceneCase.key} label overlaps edge ${edgeItem.relation.id}`,
        ).toBe(false);
      }
    }
    expect(
      distanceToPolyline({ x: label.x, y: label.y }, edge.points),
      `${sceneCase.key} ${edge.relation.id} label too far from edge`,
    ).toBeLessThanOrEqual(tokens.scene.layout.relationLabelMaxDistance + 1e-6);
    return rect;
  });
  for (let i = 0; i < labelRects.length; i += 1) {
    for (let j = i + 1; j < labelRects.length; j += 1) {
      expect(boxesOverlap(labelRects[i], labelRects[j]), `${sceneCase.key} labels overlap`).toBe(false);
    }
  }
  return layout;
}

describe("scene vocabulary, projection and shapes", () => {
  it("maps profile kinds to core parents and keeps one shape and relation style per core kind", () => {
    expect(coreEntityKind("process")).toBe("event");
    expect(coreEntityKind("file")).toBe("item");
    expect(coreEntityKind("register")).toBe("data");
    expect(coreEntityKind("file")).toBe("item");
    expect(coreEntityKind("unknown_profile_kind")).toBe("item");
    expect(coreRelationKind("reads")).toBe("uses");
    expect(coreRelationKind("writes")).toBe("flows_to");
    expect(coreRelationKind("configures")).toBe("configures");
    const shapes = CORE_ENTITY_KINDS.map((kind) => JSON.stringify(shapeFlatPoints(kind).outer));
    expect(new Set(shapes).size).toBe(CORE_ENTITY_KINDS.length);
    const styles = CORE_RELATION_KINDS.map((kind) => JSON.stringify(tokens.scene.relationStyles[kind]));
    expect(new Set(styles).size).toBe(CORE_RELATION_KINDS.length);
    expect(tokens.scene.relationStyles.depends_on.direction).toBe("reverse");
    expect(tokens.scene.relationStyles.contains.arrowhead).toBe("none");
  });

  it("projects with one isometric transform and keeps layout deterministic in introduction order", () => {
    const projected = projectFlatPoint({ x: 10, y: 0 });
    expect(projected.x).toBeCloseTo(10 * tokens.scene.layout.isoX, 6);
    expect(projected.y).toBeCloseTo(5, 6);
    const first = layoutScene(sampleScene);
    expect(first).toEqual(layoutScene(sampleScene));
    expect(first.nodes[0].coreKind).toBe("event");
    expect(first.nodes[1].coreKind).toBe("item");
    expect(first.nodes[1].layer).toBeGreaterThan(first.nodes[0].layer);
    expect(first.nodes[2].layer).toBeGreaterThan(first.nodes[1].layer);
    expect(first.viewBox.x).toBe(0);
    expect(first.viewBox.y).toBe(0);
    for (const node of first.nodes) {
      expect(pointInPolygon(node.shape[0], first.plane.polygon)).toBe(true);
    }
    for (const edge of first.edges) {
      if (edge.relation.label !== undefined) expect(edge.label).not.toBeNull();
      expect(edge.points.length).toBeGreaterThanOrEqual(2);
    }
  });
});

describe("recorded scene layout, routing, projection and clipping", () => {
  for (const sceneCase of recordedSceneCases) {
    it(`keeps ${sceneCase.key} crossings, tiles, labels and arrows clean`, () => {
      const layout = assertRecordedGeometry(sceneCase);
      if (sceneCase.key === "gpio") {
        expect(layout.edges.filter((edge) => edge.label).length).toBe(7);
      }
    });
  }

  it("places every recorded relation label and keeps the plane fitted around content", () => {
    for (const sceneCase of recordedSceneCases) {
      const layout = layoutScene(sceneCase.scene);
      const labeled = layout.edges.filter((edge) => edge.relation.label !== undefined);
      expect(labeled.every((edge) => edge.label !== null)).toBe(true);
      if (sceneCase.key === "lab") {
        // Tapered convex hull plane, not a full projected bounding rectangle.
        expect(layout.plane.polygon.length).toBeGreaterThan(4);
      }
    }
  });

  it("wraps labels deterministically and keeps long words inside the wrap width", () => {
    expect(wrapLabel("200 mL of room-temperature water")).toEqual(["200 mL of", "room-temperature", "water"]);
    expect(wrapLabel("abcdefghijklmnopqrstuvwxyz", 10)).toEqual(["abcdefghij", "klmnopqrst", "uvwxyz"]);
    expect(wrapLabel("starting temperature of each cup")).toEqual(["starting", "temperature", "of each cup"]);
    expect(wrapLabel("")).toEqual([""]);
  });

  it("fits every node label line inside its projected top face on recorded scenes", () => {
    const typography = tokens.scene.typography;
    const metrics = tokens.scene.textMetrics;
    const layoutTokens = tokens.scene.layout;
    for (const sceneCase of recordedSceneCases) {
      const layout = layoutScene(sceneCase.scene);
      for (const node of layout.nodes) {
        const text =
          node.entity.value !== undefined ? `${node.entity.label} = ${node.entity.value}` : node.entity.label;
        const lines = wrapLabel(text, layoutTokens.labelChars);
        const topFace = projectLocalPoints(shapeFlatPoints(node.coreKind).outer, -layoutTokens.tileHeight);
        lines.forEach((line, index) => {
          const lineY = -layoutTokens.tileHeight + (index - (lines.length - 1) / 2) * typography.nodeLineHeight;
          const span = polygonHorizontalSpan(topFace, lineY);
          const width = line.length * metrics.nodeCharWidth;
          expect(span + 1e-6, `${sceneCase.key} ${node.entity.id} ${line}`).toBeGreaterThanOrEqual(width);
        });
      }
    }
  });
});

describe("scene polish regressions", () => {
  it("keeps the vi-gpio pin-to-LED route direct instead of a long lower-plane detour", () => {
    const layout = layoutScene(recordedSceneCases[0].scene);
    const edge = layout.edges.find((item) => item.relation.id === "r_led_on")!;
    expect(edge.points.length).toBeLessThanOrEqual(3);
    const pathLength = edge.points.slice(1).reduce((sum, point, index) => {
      const previous = edge.points[index];
      return sum + Math.hypot(point.x - previous.x, point.y - previous.y);
    }, 0);
    const straight = Math.hypot(
      edge.points[edge.points.length - 1].x - edge.points[0].x,
      edge.points[edge.points.length - 1].y - edge.points[0].y,
    );
    expect(pathLength / straight).toBeLessThan(1.25);
    for (const id of ["r_config_pin", "r_set_high", "r_led_on"]) {
      const labeled = layout.edges.find((item) => item.relation.id === id)!;
      expect(labeled.label?.leader, `${id} should attach its detached label`).toBeTruthy();
    }
  });

  it("keeps every relation label leader attached to its own label box and edge", () => {
    for (const sceneCase of recordedSceneCases) {
      const layout = layoutScene(sceneCase.scene);
      for (const edge of layout.edges) {
        const label = edge.label;
        if (!label?.leader) continue;
        const rect = labelRect(label);
        const onBox =
          Math.abs(label.leader.x1 - rect.x) < 1e-6 || Math.abs(label.leader.x1 - (rect.x + rect.width)) < 1e-6
            ? label.leader.y1 >= rect.y - 1e-6 && label.leader.y1 <= rect.y + rect.height + 1e-6
            : Math.abs(label.leader.y1 - rect.y) < 1e-6 || Math.abs(label.leader.y1 - (rect.y + rect.height)) < 1e-6;
        expect(onBox, `${sceneCase.key} ${edge.relation.id} leader leaves label box`).toBe(true);
        expect(
          distanceToPolyline({ x: label.leader.x2, y: label.leader.y2 }, edge.points),
          `${sceneCase.key} ${edge.relation.id} leader misses its edge`,
        ).toBeLessThan(1e-3);
        expect(Math.hypot(label.leader.x2 - label.leader.x1, label.leader.y2 - label.leader.y1)).toBeGreaterThan(0);
      }
    }
  });

  it("keeps route points and arrow samples clear of the plane boundary", () => {
    const L = tokens.scene.layout;
    for (const sceneCase of recordedSceneCases) {
      const layout = layoutScene(sceneCase.scene);
      for (const edge of layout.edges) {
        for (const point of edge.points) {
          expect(
            distanceToPolygonBoundary(point, layout.plane.polygon),
            `${sceneCase.key} ${edge.relation.id} route on plane edge`,
          ).toBeGreaterThan(12);
        }
        for (const arrow of [edge.startArrow, edge.endArrow]) {
          if (!arrow) continue;
          for (const fraction of [0, 0.5, 1]) {
            for (const offset of [-L.arrowHalfWidth, 0, L.arrowHalfWidth]) {
              const sample = {
                x: arrow.tipX - arrow.dirX * L.arrowLength * fraction - arrow.dirY * offset,
                y: arrow.tipY - arrow.dirY * L.arrowLength * fraction + arrow.dirX * offset,
              };
              expect(
                distanceToPolygonBoundary(sample, layout.plane.polygon),
                `${sceneCase.key} ${edge.relation.id} arrow on plane edge`,
              ).toBeGreaterThan(12);
            }
          }
        }
      }
    }
  });

  it("renders the container tile with a single outer outline and an unstroked inner face", () => {
    const html = renderToStaticMarkup(<EntityShape coreKind="container" highlighted={false} />);
    expect(html).toContain('data-shape="container"');
    const paths = html.match(/<path[^>]*>/g) ?? [];
    expect(paths).toHaveLength(3);
    const inner = paths.find((path) => path.includes("fill-opacity"));
    expect(inner).toBeTruthy();
    expect(inner).not.toContain("stroke=");
  });

  it("fits very long node labels inside the tile face, ellipsizes the overflow and keeps the full label accessible", () => {
    const longLabel = `${"A very long entity label ".repeat(7)}end`.slice(0, 160);
    const lines = fitNodeLabel(longLabel, "item");
    expect(lines.length).toBeLessThanOrEqual(5);
    expect(lines[lines.length - 1].endsWith("…")).toBe(true);
    const L = tokens.scene.layout;
    const topFace = projectLocalPoints(shapeFlatPoints("item").outer, -L.tileHeight);
    lines.forEach((line, index) => {
      const lineY = -L.tileHeight + (index - (lines.length - 1) / 2) * tokens.scene.typography.nodeLineHeight;
      const span = polygonHorizontalSpan(topFace, lineY);
      expect(line.length * tokens.scene.textMetrics.nodeCharWidth).toBeLessThanOrEqual(span + 1e-6);
    });
    const directory = layoutScene({
      ...sampleScene,
      entities: [{ id: "long", kind: "item", label: longLabel, provenance: "source" }],
      relations: [],
      steps: [{ caption: "Introduce", actions: [{ action: "introduce", target: "long" }] }],
    });
    expect(directory.nodes[0].lines.join("")).not.toContain(longLabel);
    const html = renderToStaticMarkup(
      <SceneViewer
        scene={{
          ...sampleScene,
          entities: [{ id: "long", kind: "item", label: longLabel, provenance: "source" }],
          relations: [],
          steps: [{ caption: "Introduce", actions: [{ action: "introduce", target: "long" }] }],
        }}
        lessonMarker={strings.en.aiMarker}
        text={strings.en}
      />,
    );
    expect(html).toContain(`<title>${longLabel}</title>`);
  });

  it("places changed relation labels at their step and avoids collisions", () => {
    const changedText = "longer changed label";
    const scene: SceneScene = {
      schema_version: 2,
      id: "change_scene",
      kind: "scene",
      caption: "Changed labels",
      block_ids: ["b1"],
      entities: [
        { id: "a", kind: "item", label: "Start", provenance: "source" },
        { id: "b", kind: "item", label: "End", provenance: "source" },
      ],
      relations: [{ id: "r", kind: "flows_to", from: "a", to: "b", label: "old" }],
      steps: [
        {
          caption: "Start",
          actions: [
            { action: "introduce", target: "a" },
            { action: "introduce", target: "b" },
            { action: "introduce", target: "r" },
          ],
        },
        { caption: "Change", actions: [{ action: "change", target: "r", label: changedText }] },
      ],
    };
    const layout = layoutScene(scene);
    const edge = layout.edges[0];
    expect(edge.labels.old).toBeTruthy();
    expect(edge.labels[changedText]).toBeTruthy();
    const changedRect = labelRect(edge.labels[changedText]!);
    for (const node of layout.nodes) {
      expect(polygonIntersectsRect(node.footprint, changedRect)).toBe(false);
    }
    for (const item of layout.edges) {
      for (let index = 0; index < item.points.length - 1; index += 1) {
        expect(segmentCrossesRect(item.points[index], item.points[index + 1], changedRect)).toBe(false);
      }
    }
    expect(boxesOverlap(changedRect, labelRect(edge.labels.old!))).toBe(false);
    const state = stateAtStep(scene, 1);
    expect(state.relationChanges.has("r")).toBe(true);
    expect(state.relationLabels.get("r")).toBe(changedText);
    const inlineScene: SceneScene = {
      ...scene,
      steps: [
        {
          caption: "Change during introduction",
          actions: [
            { action: "introduce", target: "a" },
            { action: "introduce", target: "b" },
            { action: "introduce", target: "r" },
            { action: "change", target: "r", label: changedText },
          ],
        },
      ],
    };
    const html = renderToStaticMarkup(
      <SceneViewer scene={inlineScene} lessonMarker={strings.en.aiMarker} text={strings.en} />,
    );
    for (const word of changedText.split(" ")) expect(html).toContain(word);
    expect(html).not.toContain(">old<");
  });
});

describe("scene viewer state, keyboard stepping and rendering", () => {
  it("tracks introduce, highlight, change and remove state at each step", () => {
    const step0 = stateAtStep(sampleScene, 0);
    expect([...step0.active]).toEqual(["a"]);
    expect([...step0.added]).toEqual(["a"]);
    const step1 = stateAtStep(sampleScene, 1);
    expect([...step1.active].sort()).toEqual(["a", "b", "r"]);
    expect([...step1.added].sort()).toEqual(["b", "r"]);
    expect([...step1.highlights]).toEqual(["a"]);
    const step2 = stateAtStep(sampleScene, 2);
    expect([...step2.added].sort()).toEqual(["c", "d"]);

    const mutating: SceneScene = {
      ...sampleScene,
      steps: [
        {
          caption: "Setup",
          actions: [
            { action: "introduce", target: "a" },
            { action: "introduce", target: "b" },
            { action: "introduce", target: "r" },
          ],
        },
        {
          caption: "Update value and remove",
          actions: [
            { action: "change", target: "a", label: "Renamed", value: "42" },
            { action: "remove", target: "b" },
            { action: "highlight", target: "r" },
          ],
        },
      ],
    };
    const mutated = stateAtStep(mutating, 1);
    expect(mutated.labels.get("a")).toBe("Renamed");
    expect(mutated.values.get("a")).toBe("42");
    expect(mutated.active.has("b")).toBe(false);
    expect([...mutated.highlights]).toEqual(["r"]);
    expect(mutated.relationLabels.get("r")).toBeUndefined();
  });

  it("steps with arrow keys at boundaries and clamps invalid steps", () => {
    expect(stepForKey("ArrowRight", 0, 4)).toBe(1);
    expect(stepForKey("ArrowRight", 3, 4)).toBeNull();
    expect(stepForKey("ArrowLeft", 2, 4)).toBe(1);
    expect(stepForKey("ArrowLeft", 0, 4)).toBeNull();
    expect(stepForKey("ArrowDown", 1, 4)).toBeNull();
    expect(stepForKey("ArrowRight", 0, 1)).toBeNull();
    expect(clampStep(-3, 4)).toBe(0);
    expect(clampStep(9, 4)).toBe(3);
    expect(clampStep(Number.NaN, 4)).toBe(0);
  });

  it("renders one AI marker, captions in order, controls and no internal IDs", () => {
    const scene = recordedSceneCases[0].scene;
    const html = renderToStaticMarkup(
      <SceneViewer scene={scene} lessonMarker={strings.vi.aiMarker} text={strings.vi} />,
    );
    expect(html).toContain('data-testid="scene-viewer"');
    expect(html).toContain('data-testid="scene-svg"');
    expect(html).toContain(`aria-label="${scene.caption} — 4 bước"`);
    expect(html.match(/data-testid="ai-marker"/g)?.length).toBe(1);
    expect(html).toContain(strings.vi.aiMarker);
    expect(html).toContain('data-testid="scene-previous"');
    expect(html).toContain('data-testid="scene-next"');
    expect(html).toContain('data-testid="scene-step-counter"');
    expect(html).toContain("Bước 1/4");
    expect(html).toContain('data-testid="scene-step-caption"');
    const alternative = html.match(/<ol[^>]*data-testid="scene-text-alternative"[\s\S]*?<\/ol>/)?.[0] ?? "";
    for (const step of scene.steps) {
      expect(alternative).toContain(step.caption);
    }
    let cursor = -1;
    for (const step of scene.steps) {
      const index = alternative.indexOf(step.caption);
      expect(index).toBeGreaterThan(cursor);
      cursor = index;
    }
    expect(html).not.toContain(scene.id);
    expect(html).not.toContain("e_prog");
    expect(html).not.toContain("r_call_setup");
  });
});
