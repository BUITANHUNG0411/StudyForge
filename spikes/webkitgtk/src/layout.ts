import { tokens, type RelationStyle } from "./tokens";
import {
  convexHull,
  flatRoundedRectPoints,
  formatPoint,
  projectFlatPoint,
  projectLocalPoints,
  translatePoints,
  type Point,
  type Rect,
} from "./shapes";
import type { Entity, EntityCoreKind, Relation, RelationCoreKind, Scene } from "./types";
import { coreEntityKind, coreRelationKind } from "./vocabulary";

const L = tokens.layout;

export interface LabelPlacement {
  x: number;
  y: number;
  width: number;
  height: number;
  lines: string[];
}

export interface ArrowGeometry {
  tipX: number;
  tipY: number;
  dirX: number;
  dirY: number;
}

export interface PlacedNode {
  entity: Entity;
  index: number;
  coreKind: EntityCoreKind;
  layer: number;
  row: number;
  flat: Point;
  x: number;
  y: number;
  lines: string[];
  footprint: Point[];
}

export interface PlacedEdge {
  relation: Relation;
  index: number;
  coreKind: RelationCoreKind;
  style: RelationStyle;
  fromId: string;
  toId: string;
  points: Point[];
  path: string;
  startArrow: ArrowGeometry | null;
  endArrow: ArrowGeometry | null;
  label: LabelPlacement | null;
}

export interface LayoutPlane {
  polygon: Point[];
  depth: number;
}

export interface SceneLayout {
  width: number;
  height: number;
  viewBox: Rect;
  plane: LayoutPlane;
  nodes: PlacedNode[];
  edges: PlacedEdge[];
  byId: Record<string, PlacedNode>;
}

export interface StepState {
  active: Set<string>;
  added: Set<string>;
  highlights: Set<string>;
  labels: Map<string, string>;
  values: Map<string, string | undefined>;
  relationLabels: Map<string, string>;
}

interface FlatNode {
  entity: Entity;
  index: number;
  coreKind: EntityCoreKind;
  layer: number;
  row: number;
  flat: Point;
  lines: string[];
}

export function wrapLabel(text: string, maxChars: number = L.labelChars): string[] {
  const words = text.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return [""];
  const lines: string[] = [];
  let current = "";
  for (const word of words) {
    if (!current) {
      current = word;
    } else if (`${current} ${word}`.length <= maxChars) {
      current = `${current} ${word}`;
    } else {
      lines.push(current);
      current = word;
    }
  }
  if (current) lines.push(current);
  return lines;
}

function entityOrderByLayer(scene: Scene): Array<{ entity: Entity; layer: number; row: number; rowCount: number }> {
  const byId = new Map(scene.entities.map((entity) => [entity.id, entity]));
  const placed = new Set<string>();
  const layers: Entity[][] = [];
  for (const step of scene.steps) {
    const entities: Entity[] = [];
    for (const action of step.actions) {
      if (action.action !== "introduce") continue;
      const entity = byId.get(action.target);
      if (entity && !placed.has(entity.id)) {
        placed.add(entity.id);
        entities.push(entity);
      }
    }
    if (entities.length > 0) layers.push(entities);
  }
  const remaining = scene.entities.filter((entity) => !placed.has(entity.id));
  if (remaining.length > 0) layers.push(remaining);
  return layers.flatMap((layer, layerIndex) =>
    layer.map((entity, row) => ({
      entity,
      layer: layerIndex,
      row,
      rowCount: layer.length,
    })),
  );
}

const FOOTPRINT_LOCAL_FLAT = convexHull(
  [
    { x: -L.tileHalfFlat, y: -L.tileHalfFlat },
    { x: L.tileHalfFlat, y: -L.tileHalfFlat },
    { x: L.tileHalfFlat, y: L.tileHalfFlat },
    { x: -L.tileHalfFlat, y: L.tileHalfFlat },
    { x: -L.tileHalfFlat - L.tileHeight, y: -L.tileHalfFlat - L.tileHeight },
    { x: L.tileHalfFlat - L.tileHeight, y: -L.tileHalfFlat - L.tileHeight },
    { x: L.tileHalfFlat - L.tileHeight, y: L.tileHalfFlat - L.tileHeight },
    { x: -L.tileHalfFlat - L.tileHeight, y: L.tileHalfFlat - L.tileHeight },
  ],
);

function footprintFlatPolygon(center: Point): Point[] {
  return translatePoints(FOOTPRINT_LOCAL_FLAT, center.x, center.y);
}

function nodeObstacleBoxFlat(center: Point): Rect {
  const half = L.tileHalfFlat;
  return {
    x: center.x - half - L.tileHeight,
    y: center.y - half - L.tileHeight,
    width: half * 2 + L.tileHeight,
    height: half * 2 + L.tileHeight,
  };
}

function expandRect(rect: Rect, amount: number): Rect {
  return {
    x: rect.x - amount,
    y: rect.y - amount,
    width: rect.width + amount * 2,
    height: rect.height + amount * 2,
  };
}

function pointStrictlyInside(px: number, py: number, rect: Rect): boolean {
  return px > rect.x && px < rect.x + rect.width && py > rect.y && py < rect.y + rect.height;
}

function pointOnSegment(point: Point, a: Point, b: Point): boolean {
  const cross = (point.x - a.x) * (b.y - a.y) - (point.y - a.y) * (b.x - a.x);
  if (Math.abs(cross) > 1e-6) return false;
  const dot = (point.x - a.x) * (b.x - a.x) + (point.y - a.y) * (b.y - a.y);
  if (dot < -1e-6) return false;
  const lengthSquared = (b.x - a.x) ** 2 + (b.y - a.y) ** 2;
  return dot <= lengthSquared + 1e-6;
}

function pointInPolygon(point: Point, polygon: readonly Point[]): boolean {
  let inside = false;
  for (let index = 0, previous = polygon.length - 1; index < polygon.length; previous = index, index += 1) {
    const a = polygon[previous];
    const b = polygon[index];
    if (pointOnSegment(point, a, b)) return true;
    const crosses =
      a.y > point.y !== b.y > point.y &&
      point.x < ((b.x - a.x) * (point.y - a.y)) / (b.y - a.y) + a.x;
    if (crosses) inside = !inside;
  }
  return inside;
}

function properIntersection(
  a: Point,
  b: Point,
  c: Point,
  d: Point,
): { t: number; u: number } | null {
  const rX = b.x - a.x;
  const rY = b.y - a.y;
  const sX = d.x - c.x;
  const sY = d.y - c.y;
  const denominator = rX * sY - rY * sX;
  if (Math.abs(denominator) < 1e-9) return null;
  const t = ((c.x - a.x) * sY - (c.y - a.y) * sX) / denominator;
  const u = ((c.x - a.x) * rY - (c.y - a.y) * rX) / denominator;
  if (t < -1e-6 || t > 1 + 1e-6 || u < -1e-6 || u > 1 + 1e-6) return null;
  return { t, u };
}

function segmentsIntersectInclusive(a: Point, b: Point, c: Point, d: Point): boolean {
  if (properIntersection(a, b, c, d) !== null) return true;
  return (
    pointOnSegment(a, c, d) ||
    pointOnSegment(b, c, d) ||
    pointOnSegment(c, a, b) ||
    pointOnSegment(d, a, b)
  );
}

function segmentCrossesRect(a: Point, b: Point, rect: Rect): boolean {
  const corners: Point[] = [
    { x: rect.x, y: rect.y },
    { x: rect.x + rect.width, y: rect.y },
    { x: rect.x + rect.width, y: rect.y + rect.height },
    { x: rect.x, y: rect.y + rect.height },
  ];
  if (pointInPolygon(a, corners) || pointInPolygon(b, corners)) return true;
  for (let index = 0; index < 4; index += 1) {
    if (segmentsIntersectInclusive(a, b, corners[index], corners[(index + 1) % 4])) return true;
  }
  return false;
}

function polygonIntersectsRect(polygon: readonly Point[], rect: Rect): boolean {
  if (polygon.some((point) => pointInPolygon(point, [
    { x: rect.x, y: rect.y },
    { x: rect.x + rect.width, y: rect.y },
    { x: rect.x + rect.width, y: rect.y + rect.height },
    { x: rect.x, y: rect.y + rect.height },
  ]))) {
    return true;
  }
  const corners: Point[] = [
    { x: rect.x, y: rect.y },
    { x: rect.x + rect.width, y: rect.y },
    { x: rect.x + rect.width, y: rect.y + rect.height },
    { x: rect.x, y: rect.y + rect.height },
  ];
  if (corners.some((corner) => pointInPolygon(corner, polygon))) return true;
  for (let index = 0; index < polygon.length; index += 1) {
    const a = polygon[index];
    const b = polygon[(index + 1) % polygon.length];
    if (segmentCrossesRect(a, b, rect)) return true;
  }
  return false;
}

function segmentIntersectsBox(a: Point, b: Point, box: Rect): boolean {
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

function uniqueSorted(values: number[]): number[] {
  const sorted = [...values].sort((a, b) => a - b);
  const unique: number[] = [];
  for (const value of sorted) {
    if (unique.length === 0 || Math.abs(unique[unique.length - 1] - value) > 1e-6) unique.push(value);
  }
  return unique;
}

interface RoutingGrid {
  xs: number[];
  ys: number[];
  width: number;
  height: number;
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
}

function buildFlatRoutingGrid(plane: Rect, nodes: FlatNode[]): RoutingGrid {
  const minX = plane.x + L.routeInsetFlat;
  const maxX = plane.x + plane.width - L.routeInsetFlat;
  const minY = plane.y + L.routeInsetFlat;
  const maxY = plane.y + plane.height - L.routeInsetFlat;
  const xs: number[] = [minX, maxX];
  const ys: number[] = [minY, maxY];
  for (const node of nodes) {
    const box = expandRect(nodeObstacleBoxFlat(node.flat), L.routeClearanceFlat);
    for (const value of [box.x, node.flat.x, box.x + box.width]) {
      if (value >= minX - 1e-6 && value <= maxX + 1e-6) xs.push(value);
    }
    for (const value of [box.y, node.flat.y, box.y + box.height]) {
      if (value >= minY - 1e-6 && value <= maxY + 1e-6) ys.push(value);
    }
  }
  const uniqueXs = uniqueSorted(xs);
  const uniqueYs = uniqueSorted(ys);
  return { xs: uniqueXs, ys: uniqueYs, width: uniqueXs.length, height: uniqueYs.length, minX, maxX, minY, maxY };
}

function simplifyFlatPoints(points: Point[]): Point[] {
  if (points.length <= 2) return points;
  const unique: Point[] = [];
  for (const point of points) {
    const last = unique[unique.length - 1];
    if (!last || Math.abs(last.x - point.x) > 1e-6 || Math.abs(last.y - point.y) > 1e-6) unique.push(point);
  }
  if (unique.length <= 2) return unique;
  const simplified: Point[] = [unique[0]];
  for (let index = 1; index < unique.length - 1; index += 1) {
    const previous = simplified[simplified.length - 1];
    const current = unique[index];
    const next = unique[index + 1];
    const horizontal = Math.abs(previous.y - current.y) < 1e-6 && Math.abs(current.y - next.y) < 1e-6;
    const vertical = Math.abs(previous.x - current.x) < 1e-6 && Math.abs(current.x - next.x) < 1e-6;
    if (!horizontal && !vertical) simplified.push(current);
  }
  simplified.push(unique[unique.length - 1]);
  return simplified;
}

function routeFlatEdge(
  grid: RoutingGrid,
  nodes: FlatNode[],
  source: FlatNode,
  target: FlatNode,
  usedEdges: Set<string>,
  usedNodes: Set<number>,
): Point[] {
  const startIx = grid.xs.findIndex((value) => Math.abs(value - source.flat.x) < 1e-6);
  const startIy = grid.ys.findIndex((value) => Math.abs(value - source.flat.y) < 1e-6);
  const goalIx = grid.xs.findIndex((value) => Math.abs(value - target.flat.x) < 1e-6);
  const goalIy = grid.ys.findIndex((value) => Math.abs(value - target.flat.y) < 1e-6);
  if (startIx < 0 || startIy < 0 || goalIx < 0 || goalIy < 0) {
    return [source.flat, target.flat];
  }
  const pointIndex = (ix: number, iy: number) => iy * grid.width + ix;
  const startPointIndex = pointIndex(startIx, startIy);
  const goalPointIndex = pointIndex(goalIx, goalIy);
  if (startPointIndex === goalPointIndex) return [source.flat, target.flat];
  const ignoredIds = new Set([source.entity.id, target.entity.id]);
  const blockingBoxes = nodes
    .filter((node) => !ignoredIds.has(node.entity.id))
    .map((node) => expandRect(nodeObstacleBoxFlat(node.flat), L.routeClearanceFlat));
  const pointFree = (px: number, py: number): boolean =>
    blockingBoxes.every((box) => !pointStrictlyInside(px, py, box));
  const segmentFree = (a: Point, b: Point): boolean =>
    blockingBoxes.every((box) => !segmentIntersectsBox(a, b, box));
  const totalPoints = grid.width * grid.height;
  const gScore = new Float64Array(totalPoints * 5).fill(Number.POSITIVE_INFINITY);
  const cameFrom = new Int32Array(totalPoints * 5).fill(-1);
  const closed = new Uint8Array(totalPoints * 5);
  const startState = startPointIndex * 5 + 4;
  gScore[startState] = 0;
  const dxs = [1, -1, 0, 0];
  const dys = [0, 0, 1, -1];
  const heuristic = (ix: number, iy: number) =>
    Math.abs(grid.xs[goalIx] - grid.xs[ix]) + Math.abs(grid.ys[goalIy] - grid.ys[iy]);
  const heap: Array<{ f: number; order: number; state: number }> = [];
  let orderCounter = 0;
  const push = (entry: { f: number; order: number; state: number }) => {
    heap.push(entry);
    let index = heap.length - 1;
    while (index > 0) {
      const parent = Math.floor((index - 1) / 2);
      const parentEntry = heap[parent];
      if (parentEntry.f < entry.f || (parentEntry.f === entry.f && parentEntry.order < entry.order)) break;
      heap[index] = parentEntry;
      index = parent;
    }
    heap[index] = entry;
  };
  const pop = () => {
    const top = heap[0];
    const last = heap.pop();
    if (!top || !last) return undefined;
    if (heap.length > 0) {
      heap[0] = last;
      let index = 0;
      while (true) {
        const left = index * 2 + 1;
        const right = left + 1;
        let smallest = index;
        for (const child of [left, right]) {
          if (child >= heap.length) continue;
          const currentEntry = heap[smallest];
          const childEntry = heap[child];
          if (
            childEntry.f < currentEntry.f ||
            (childEntry.f === currentEntry.f && childEntry.order < currentEntry.order)
          ) {
            smallest = child;
          }
        }
        if (smallest === index) break;
        const temp = heap[index];
        heap[index] = heap[smallest];
        heap[smallest] = temp;
        index = smallest;
      }
    }
    return top;
  };
  push({ f: heuristic(startIx, startIy), order: orderCounter++, state: startState });
  let solvedState = -1;
  while (heap.length > 0) {
    const entry = pop();
    if (!entry) break;
    const state = entry.state;
    if (closed[state]) continue;
    closed[state] = 1;
    const point = Math.floor(state / 5);
    const previousDirection = state % 5;
    if (point === goalPointIndex) {
      solvedState = state;
      break;
    }
    const ix = point % grid.width;
    const iy = Math.floor(point / grid.width);
    for (let direction = 0; direction < 4; direction += 1) {
      const nx = ix + dxs[direction];
      const ny = iy + dys[direction];
      if (nx < 0 || ny < 0 || nx >= grid.width || ny >= grid.height) continue;
      const currentPoint = { x: grid.xs[ix], y: grid.ys[iy] };
      const neighborPoint = { x: grid.xs[nx], y: grid.ys[ny] };
      if (!pointFree(neighborPoint.x, neighborPoint.y)) continue;
      if (!segmentFree(currentPoint, neighborPoint)) continue;
      const neighborPointIndex = pointIndex(nx, ny);
      const neighborState = neighborPointIndex * 5 + direction;
      if (closed[neighborState]) continue;
      let cost =
        Math.abs(neighborPoint.x - currentPoint.x) + Math.abs(neighborPoint.y - currentPoint.y);
      if (previousDirection !== 4 && previousDirection !== direction) cost += L.routeTurnPenalty;
      const edgeKey = `${Math.min(point, neighborPointIndex)}-${Math.max(point, neighborPointIndex)}`;
      if (usedEdges.has(edgeKey)) cost += L.routeOverlapPenalty;
      if (
        neighborPointIndex !== goalPointIndex &&
        neighborPointIndex !== startPointIndex &&
        usedNodes.has(neighborPointIndex)
      ) {
        cost += L.routeCrossPenalty;
      }
      const tentative = gScore[state] + cost;
      if (tentative < gScore[neighborState]) {
        gScore[neighborState] = tentative;
        cameFrom[neighborState] = state;
        push({ f: tentative + heuristic(nx, ny), order: orderCounter++, state: neighborState });
      }
    }
  }
  if (solvedState === -1) return [source.flat, target.flat];
  const reversedStates: number[] = [];
  let cursor = solvedState;
  while (cursor !== -1) {
    reversedStates.push(cursor);
    if (cursor === startState) break;
    cursor = cameFrom[cursor];
  }
  const states = reversedStates.reverse();
  const gridPoints: Point[] = states.map((state) => {
    const point = Math.floor(state / 5);
    return { x: grid.xs[point % grid.width], y: grid.ys[Math.floor(point / grid.width)] };
  });
  const nodeBoxes = nodes.map((node) => nodeObstacleBoxFlat(node.flat));
  const usedPointInsideAnyNode = (point: Point): boolean =>
    nodeBoxes.some((box) => pointStrictlyInside(point.x, point.y, box));
  for (let index = 0; index < gridPoints.length; index += 1) {
    const point = gridPoints[index];
    const pointId = pointIndex(
      grid.xs.findIndex((value) => Math.abs(value - point.x) < 1e-6),
      grid.ys.findIndex((value) => Math.abs(value - point.y) < 1e-6),
    );
    if (!usedPointInsideAnyNode(point)) usedNodes.add(pointId);
    if (index > 0) {
      const previous = gridPoints[index - 1];
      if (!usedPointInsideAnyNode(previous) && !usedPointInsideAnyNode(point)) {
        const previousId = pointIndex(
          grid.xs.findIndex((value) => Math.abs(value - previous.x) < 1e-6),
          grid.ys.findIndex((value) => Math.abs(value - previous.y) < 1e-6),
        );
        usedEdges.add(`${Math.min(previousId, pointId)}-${Math.max(previousId, pointId)}`);
      }
    }
  }
  return simplifyFlatPoints(gridPoints);
}

function segmentPolygonExit(inside: Point, outside: Point, polygon: readonly Point[]): Point {
  let bestT = Number.POSITIVE_INFINITY;
  for (let index = 0; index < polygon.length; index += 1) {
    const a = polygon[index];
    const b = polygon[(index + 1) % polygon.length];
    const hit = properIntersection(inside, outside, a, b);
    if (hit && hit.t >= -1e-6 && hit.t <= 1 + 1e-6 && hit.t < bestT) bestT = hit.t;
  }
  if (!Number.isFinite(bestT)) return outside;
  const t = Math.max(0, Math.min(1, bestT));
  return { x: inside.x + (outside.x - inside.x) * t, y: inside.y + (outside.y - inside.y) * t };
}

function trimFlatToFootprints(
  points: Point[],
  sourcePolygon: Point[],
  targetPolygon: Point[],
): Point[] {
  if (points.length < 2) return points;
  let startIndex = -1;
  for (let index = 0; index < points.length - 1; index += 1) {
    if (pointInPolygon(points[index], sourcePolygon) && !pointInPolygon(points[index + 1], sourcePolygon)) {
      startIndex = index;
      break;
    }
  }
  let endIndex = -1;
  for (let index = points.length - 2; index >= 0; index -= 1) {
    if (!pointInPolygon(points[index], targetPolygon) && pointInPolygon(points[index + 1], targetPolygon)) {
      endIndex = index;
      break;
    }
  }
  if (startIndex < 0 || endIndex < 0) return points;
  const startExit = segmentPolygonExit(points[startIndex], points[startIndex + 1], sourcePolygon);
  const endEntry = segmentPolygonExit(points[endIndex + 1], points[endIndex], targetPolygon);
  const visible: Point[] = [startExit];
  for (let index = startIndex + 1; index <= endIndex; index += 1) {
    const point = points[index];
    if (!pointInPolygon(point, sourcePolygon) && !pointInPolygon(point, targetPolygon)) {
      const last = visible[visible.length - 1];
      if (Math.hypot(point.x - last.x, point.y - last.y) > 1e-6) visible.push(point);
    }
  }
  const last = visible[visible.length - 1];
  if (Math.hypot(endEntry.x - last.x, endEntry.y - last.y) > 1e-6) visible.push(endEntry);
  return visible.length >= 2 ? simplifyFlatPoints(visible) : points;
}

function roundedEdgePath(points: Point[]): string {
  if (points.length === 0) return "";
  if (points.length === 1) return `M ${formatPoint(points[0])}`;
  if (points.length === 2) return `M ${formatPoint(points[0])} L ${formatPoint(points[1])}`;
  const radiusBase = L.routeCornerRadius;
  let path = `M ${formatPoint(points[0])}`;
  for (let index = 1; index < points.length - 1; index += 1) {
    const previous = points[index - 1];
    const current = points[index];
    const next = points[index + 1];
    const prevLength = Math.hypot(current.x - previous.x, current.y - previous.y) || 1;
    const nextLength = Math.hypot(next.x - current.x, next.y - current.y) || 1;
    const radius = Math.min(radiusBase, prevLength / 2, nextLength / 2);
    const before = {
      x: current.x + ((previous.x - current.x) / prevLength) * radius,
      y: current.y + ((previous.y - current.y) / prevLength) * radius,
    };
    const after = {
      x: current.x + ((next.x - current.x) / nextLength) * radius,
      y: current.y + ((next.y - current.y) / nextLength) * radius,
    };
    path += ` L ${formatPoint(before)} Q ${formatPoint(current)} ${formatPoint(after)}`;
  }
  path += ` L ${formatPoint(points[points.length - 1])}`;
  return path;
}

function computeArrows(
  points: Point[],
  style: RelationStyle,
): { startArrow: ArrowGeometry | null; endArrow: ArrowGeometry | null } {
  if (style.arrowhead === "none" || points.length < 2) return { startArrow: null, endArrow: null };
  const wantsStart = style.direction === "reverse" || style.direction === "both";
  const wantsEnd = style.direction === "forward" || style.direction === "both";
  const first = points[0];
  const second = points[1];
  const last = points[points.length - 1];
  const penultimate = points[points.length - 2];
  const startDx = first.x - second.x;
  const startDy = first.y - second.y;
  const startLength = Math.hypot(startDx, startDy) || 1;
  const endDx = last.x - penultimate.x;
  const endDy = last.y - penultimate.y;
  const endLength = Math.hypot(endDx, endDy) || 1;
  return {
    startArrow: wantsStart
      ? { tipX: first.x, tipY: first.y, dirX: startDx / startLength, dirY: startDy / startLength }
      : null,
    endArrow: wantsEnd
      ? { tipX: last.x, tipY: last.y, dirX: endDx / endLength, dirY: endDy / endLength }
      : null,
  };
}

function labelSize(lines: string[]): { width: number; height: number } {
  const maxLength = Math.max(...lines.map((line) => line.length));
  return {
    width: Math.max(24, Math.ceil(maxLength * L.relationLabelCharWidth + L.relationLabelPadding * 2)),
    height: lines.length * L.relationLabelLineHeight + L.relationLabelPadding,
  };
}

function overlapArea(a: Rect, b: Rect): number {
  const width = Math.max(0, Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x));
  const height = Math.max(0, Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y));
  return width * height;
}

function distancePointToSegment(point: Point, a: Point, b: Point): number {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const lengthSquared = dx * dx + dy * dy || 1;
  const t = Math.max(0, Math.min(1, ((point.x - a.x) * dx + (point.y - a.y) * dy) / lengthSquared));
  return Math.hypot(point.x - (a.x + t * dx), point.y - (a.y + t * dy));
}

function distanceToPolyline(point: Point, points: readonly Point[]): number {
  let best = Number.POSITIVE_INFINITY;
  for (let index = 0; index < points.length - 1; index += 1) {
    best = Math.min(best, distancePointToSegment(point, points[index], points[index + 1]));
  }
  return best;
}

function placeEdgeLabel(
  edge: PlacedEdge,
  nodeFootprints: Point[][],
  placedLabels: Rect[],
  allEdgeSegments: Array<{ a: Point; b: Point }>,
  planePolygon: Point[],
): LabelPlacement | null {
  const text = edge.relation.label;
  if (!text) return null;
  const lines = wrapLabel(text, L.relationLabelChars);
  const size = labelSize(lines);
  const placedAvoid = placedLabels.map((box) => expandRect(box, 3));
  const footprintBoxes = nodeFootprints.map((polygon) => {
    const xs = polygon.map((point) => point.x);
    const ys = polygon.map((point) => point.y);
    return { x: Math.min(...xs), y: Math.min(...ys), width: Math.max(...xs) - Math.min(...xs), height: Math.max(...ys) - Math.min(...ys) };
  });
  const segmentBoxes = allEdgeSegments.map((segment) => ({
    segment,
    x: Math.min(segment.a.x, segment.b.x),
    y: Math.min(segment.a.y, segment.b.y),
    width: Math.abs(segment.a.x - segment.b.x),
    height: Math.abs(segment.a.y - segment.b.y),
  }));
  const isFree = (centerX: number, centerY: number): boolean => {
    const rect: Rect = {
      x: centerX - size.width / 2,
      y: centerY - size.height / 2,
      width: size.width,
      height: size.height,
    };
    const corners: Point[] = [
      { x: rect.x, y: rect.y },
      { x: rect.x + rect.width, y: rect.y },
      { x: rect.x + rect.width, y: rect.y + rect.height },
      { x: rect.x, y: rect.y + rect.height },
    ];
    if (!corners.every((corner) => pointInPolygon(corner, planePolygon))) return false;
    for (let index = 0; index < nodeFootprints.length; index += 1) {
      if (overlapArea(rect, footprintBoxes[index]) <= 0) continue;
      if (polygonIntersectsRect(nodeFootprints[index], rect)) return false;
    }
    for (const box of placedAvoid) if (overlapArea(rect, box) > 0) return false;
    const segmentAvoid = expandRect(rect, 2);
    for (const item of segmentBoxes) {
      if (overlapArea(segmentAvoid, item) <= 0) continue;
      if (segmentCrossesRect(item.segment.a, item.segment.b, segmentAvoid)) return false;
    }
    return true;
  };
  let minOwnDistance = 0;
  for (let index = 0; index < edge.points.length - 1; index += 1) {
    const a = edge.points[index];
    const b = edge.points[index + 1];
    const length = Math.hypot(b.x - a.x, b.y - a.y);
    if (length < 1e-6) continue;
    const normalX = -(b.y - a.y) / length;
    const normalY = (b.x - a.x) / length;
    const halfExtent = (size.width / 2) * Math.abs(normalX) + (size.height / 2) * Math.abs(normalY);
    minOwnDistance = Math.max(minOwnDistance, halfExtent + 2);
  }
  const xs = edge.points.map((point) => point.x);
  const ys = edge.points.map((point) => point.y);
  const minX = Math.min(...xs) - L.relationLabelMaxDistance;
  const maxX = Math.max(...xs) + L.relationLabelMaxDistance;
  const minY = Math.min(...ys) - L.relationLabelMaxDistance;
  const maxY = Math.max(...ys) + L.relationLabelMaxDistance;
  const midX = (Math.min(...xs) + Math.max(...xs)) / 2;
  const midY = (Math.min(...ys) + Math.max(...ys)) / 2;
  const scan = (step: number): { x: number; y: number; score: number } | null => {
    let best: { x: number; y: number; score: number } | null = null;
    for (let y = minY; y <= maxY + 1e-6; y += step) {
      for (let x = minX; x <= maxX + 1e-6; x += step) {
        const distance = distanceToPolyline({ x, y }, edge.points);
        if (distance > L.relationLabelMaxDistance + 1e-6) continue;
        if (distance < minOwnDistance) continue;
        if (best && distance > best.score + 0.75) continue;
        if (!isFree(x, y)) continue;
        const score = distance + Math.hypot(x - midX, y - midY) * 0.01;
        if (!best || score < best.score) best = { x, y, score };
      }
    }
    return best;
  };
  let best = scan(4);
  if (!best) best = scan(2);
  if (!best) return null;
  const placement = { x: best.x, y: best.y, width: size.width, height: size.height, lines };
  placedLabels.push({
    x: best.x - size.width / 2,
    y: best.y - size.height / 2,
    width: size.width,
    height: size.height,
  });
  return placement;
}

export function layoutScene(scene: Scene): SceneLayout {
  const ordered = entityOrderByLayer(scene);
  const layerCount = Math.max(1, ...ordered.map((entry) => entry.layer + 1));
  const rowCount = Math.max(1, ...ordered.map((entry) => entry.rowCount));
  const boxSpan = L.tileHalfFlat * 2 + L.tileHeight;
  const minFlatSum = (layerCount - 1) * L.layerPitchMinFlat + (rowCount - 1) * L.rowPitchMinFlat;
  const flatBudget = Math.max(
    minFlatSum,
    (L.targetViewBoxWidth - L.viewBoxPadding * 2) / L.isoX -
      L.planePaddingFlat * 4 -
      boxSpan * 2,
  );
  const hasRelationLabels = scene.relations.some((relation) => relation.label !== undefined);
  let rowExtraSum = 0;
  let layerExtraSum = 0;
  if (hasRelationLabels) {
    const desiredRowExtra = Math.max(0, (L.rowPitchLabelFlat - L.rowPitchMinFlat) * (rowCount - 1));
    rowExtraSum = Math.min(flatBudget - minFlatSum, desiredRowExtra);
    layerExtraSum = flatBudget - minFlatSum - rowExtraSum;
  }
  const rowPitch = L.rowPitchMinFlat + (rowCount > 1 ? rowExtraSum / (rowCount - 1) : 0);
  const layerPitch = L.layerPitchMinFlat + (layerCount > 1 ? layerExtraSum / (layerCount - 1) : 0);
  const flatNodes: FlatNode[] = ordered.map((entry, index) => {
    const centeredRow = entry.row - (entry.rowCount - 1) / 2;
    return {
      entity: entry.entity,
      index,
      coreKind: coreEntityKind(entry.entity.kind),
      layer: entry.layer,
      row: entry.row,
      flat: {
        x: entry.layer * layerPitch,
        y: centeredRow * rowPitch,
      },
      lines: wrapLabel(entry.entity.label, L.labelChars),
    };
  });
  const nodeBoxesFlat = flatNodes.map((node) => nodeObstacleBoxFlat(node.flat));
  const contentMinX = Math.min(...nodeBoxesFlat.map((box) => box.x));
  const contentMaxX = Math.max(...nodeBoxesFlat.map((box) => box.x + box.width));
  const contentMinY = Math.min(...nodeBoxesFlat.map((box) => box.y));
  const contentMaxY = Math.max(...nodeBoxesFlat.map((box) => box.y + box.height));
  const planeFlat: Rect = {
    x: contentMinX - L.planePaddingFlat,
    y: contentMinY - L.planePaddingFlat,
    width: contentMaxX - contentMinX + L.planePaddingFlat * 2,
    height: contentMaxY - contentMinY + L.planePaddingFlat * 2,
  };
  const planeCenterFlat = {
    x: planeFlat.x + planeFlat.width / 2,
    y: planeFlat.y + planeFlat.height / 2,
  };
  const planeLocalFlat = flatRoundedRectPoints(
    planeFlat.width / 2,
    planeFlat.height / 2,
    L.planeCornerRadiusFlat,
    4,
  );
  const planeCenterProjectedRaw = projectFlatPoint(planeCenterFlat);
  const planeTopRaw = projectLocalPoints(planeLocalFlat).map((point) => ({
    x: point.x + planeCenterProjectedRaw.x,
    y: point.y + planeCenterProjectedRaw.y,
  }));
  const rawMinX = Math.min(...planeTopRaw.map((point) => point.x));
  const rawMaxX = Math.max(...planeTopRaw.map((point) => point.x));
  const rawMinY = Math.min(...planeTopRaw.map((point) => point.y));
  const rawMaxY = Math.max(...planeTopRaw.map((point) => point.y)) + L.planeDepth;
  const viewBox: Rect = {
    x: 0,
    y: 0,
    width: rawMaxX - rawMinX + L.viewBoxPadding * 2,
    height: rawMaxY - rawMinY + L.viewBoxPadding * 2,
  };
  const shiftX = -rawMinX + L.viewBoxPadding;
  const shiftY = -rawMinY + L.viewBoxPadding;
  const project = (flatPoint: Point): Point => {
    const projected = projectFlatPoint(flatPoint);
    return { x: projected.x + shiftX, y: projected.y + shiftY };
  };
  const planePolygon = planeTopRaw.map((point) => ({ x: point.x + shiftX, y: point.y + shiftY }));
  const nodes: PlacedNode[] = flatNodes.map((node) => {
    const screenCenter = project(node.flat);
    const footprintAbsFlat = footprintFlatPolygon(node.flat);
    return {
      entity: node.entity,
      index: node.index,
      coreKind: node.coreKind,
      layer: node.layer,
      row: node.row,
      flat: node.flat,
      x: screenCenter.x,
      y: screenCenter.y,
      lines: node.lines,
      footprint: footprintAbsFlat.map(project),
    };
  });
  const byId: Record<string, PlacedNode> = Object.fromEntries(nodes.map((node) => [node.entity.id, node]));
  const flatById = new Map(flatNodes.map((node) => [node.entity.id, node]));
  const grid = buildFlatRoutingGrid(planeFlat, flatNodes);
  const usedEdges = new Set<string>();
  const usedNodes = new Set<number>();
  const routed: PlacedEdge[] = [];
  scene.relations.forEach((relation, index) => {
    const source = flatById.get(relation.from);
    const target = flatById.get(relation.to);
    if (!source || !target) return;
    const coreKind = coreRelationKind(relation.kind);
    const style = tokens.relationStyles[coreKind];
    const rawFlatPoints = routeFlatEdge(grid, flatNodes, source, target, usedEdges, usedNodes);
    const sourcePolygon = footprintFlatPolygon(source.flat);
    const targetPolygon = footprintFlatPolygon(target.flat);
    const visibleFlat = trimFlatToFootprints(rawFlatPoints, sourcePolygon, targetPolygon);
    const points = visibleFlat.map(project);
    const path = roundedEdgePath(points);
    const { startArrow, endArrow } = computeArrows(points, style);
    routed.push({
      relation,
      index,
      coreKind,
      style,
      fromId: relation.from,
      toId: relation.to,
      points,
      path,
      startArrow,
      endArrow,
      label: null,
    });
  });
  const allEdgeSegments: Array<{ a: Point; b: Point }> = [];
  for (const edge of routed) {
    for (let index = 0; index < edge.points.length - 1; index += 1) {
      allEdgeSegments.push({ a: edge.points[index], b: edge.points[index + 1] });
    }
  }
  const placedLabels: Rect[] = [];
  const footprints = nodes.map((node) => node.footprint);
  for (const edge of routed) {
    edge.label = placeEdgeLabel(edge, footprints, placedLabels, allEdgeSegments, planePolygon);
  }
  return {
    width: viewBox.width,
    height: viewBox.height,
    viewBox,
    plane: { polygon: planePolygon, depth: L.planeDepth },
    nodes,
    edges: routed,
    byId,
  };
}

export function stateAtStep(scene: Scene, stepIndex: number): StepState {
  const active = new Set<string>();
  const added = new Set<string>();
  const highlights = new Set<string>();
  const labels = new Map<string, string>();
  const values = new Map<string, string | undefined>();
  const relationLabels = new Map<string, string>();
  for (const entity of scene.entities) {
    labels.set(entity.id, entity.label);
    values.set(entity.id, entity.value);
  }
  for (const relation of scene.relations) {
    if (relation.label !== undefined) relationLabels.set(relation.id, relation.label);
  }
  const bounded = Math.max(0, Math.min(scene.steps.length - 1, stepIndex));
  const entityIds = new Set(scene.entities.map((entity) => entity.id));
  const relationIds = new Set(scene.relations.map((relation) => relation.id));
  for (let index = 0; index <= bounded; index += 1) {
    const step = scene.steps[index];
    if (!step) continue;
    for (const action of step.actions) {
      if (action.action === "introduce") {
        active.add(action.target);
        if (index === bounded) added.add(action.target);
      } else if (action.action === "remove") {
        active.delete(action.target);
      } else if (action.action === "highlight") {
        if (index === bounded) highlights.add(action.target);
      } else if (action.action === "change") {
        if (relationIds.has(action.target)) {
          if (action.label !== undefined) relationLabels.set(action.target, action.label);
        } else if (entityIds.has(action.target)) {
          if (action.label !== undefined) labels.set(action.target, action.label);
          if (action.value !== undefined) values.set(action.target, action.value);
        }
      }
    }
  }
  return { active, added, highlights, labels, values, relationLabels };
}
