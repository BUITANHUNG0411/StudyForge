import type { SceneEntity, SceneRelation, SceneScene } from "../generated/contracts";
import { tokens, type SceneRelationStyle } from "../tokens";
import {
  boundingBoxOfPoints,
  convexHull,
  distanceToPolyline,
  expandRect,
  nearestPointOnPolyline,
  flatRoundedPolygonPoints,
  formatPoint,
  overlapArea,
  pointInPolygon,
  pointStrictlyInside,
  polygonHorizontalSpan,
  polygonIntersectsRect,
  projectFlatPoint,
  projectLocalPoints,
  properIntersection,
  rectCorners,
  segmentCrossesRect,
  segmentIntersectsBox,
  segmentPolygonExit,
  shapeFlatPoints,
  shapeFlatPolygon,
  translatePoints,
  type Point,
  type Rect,
} from "./shapes";
import { coreEntityKind, coreRelationKind, type EntityCoreKind, type RelationCoreKind } from "./vocabulary";

const L = tokens.scene.layout;
const T = tokens.scene.typography;
const M = tokens.scene.textMetrics;

export interface LabelPlacement {
  x: number;
  y: number;
  width: number;
  height: number;
  lines: string[];
  leader?: { x1: number; y1: number; x2: number; y2: number };
}

export interface ArrowGeometry {
  tipX: number;
  tipY: number;
  dirX: number;
  dirY: number;
}

export interface PlacedNode {
  entity: SceneEntity;
  index: number;
  coreKind: EntityCoreKind;
  layer: number;
  row: number;
  flat: Point;
  x: number;
  y: number;
  lines: string[];
  footprint: Point[];
  shape: Point[];
  topShape: Point[];
}

export interface PlacedEdge {
  relation: SceneRelation;
  index: number;
  coreKind: RelationCoreKind;
  style: SceneRelationStyle;
  fromId: string;
  toId: string;
  points: Point[];
  path: string;
  startArrow: ArrowGeometry | null;
  endArrow: ArrowGeometry | null;
  label: LabelPlacement | null;
  labels: Record<string, LabelPlacement | null>;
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
  relationChanges: Set<string>;
}

interface FlatNode {
  entity: SceneEntity;
  index: number;
  coreKind: EntityCoreKind;
  layer: number;
  row: number;
  flat: Point;
  lines: string[];
}

function greedyWrapWords(words: string[], maxChars: number): string[] {
  const lines: string[] = [];
  let current = "";
  for (const word of words) {
    if (word.length > maxChars) {
      if (current) {
        lines.push(current);
        current = "";
      }
      for (let index = 0; index < word.length; index += maxChars) {
        const chunk = word.slice(index, index + maxChars);
        if (chunk.length === maxChars && index + maxChars < word.length) lines.push(chunk);
        else current = chunk;
      }
      continue;
    }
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
  return lines.length > 0 ? lines : [""];
}

export function wrapLabel(text: string, maxChars: number = L.labelChars): string[] {
  const words = String(text).trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return [""];
  const greedy = greedyWrapWords(words, maxChars);
  if (greedy.length <= 1) return greedy;
  const longest = Math.max(...words.map((word) => word.length));
  if (longest > maxChars) return greedy;
  const targetLines = greedy.length;
  let low = longest;
  let high = maxChars;
  while (low < high) {
    const middle = Math.floor((low + high) / 2);
    if (greedyWrapWords(words, middle).length <= targetLines) high = middle;
    else low = middle + 1;
  }
  return greedyWrapWords(words, low);
}

function topFaceSpan(coreKind: EntityCoreKind, lineY: number): number {
  const topFace = projectLocalPoints(shapeFlatPoints(coreKind).outer, -L.tileHeight);
  return polygonHorizontalSpan(topFace, lineY);
}

function lineCenterY(index: number, count: number): number {
  return -L.tileHeight + (index - (count - 1) / 2) * T.nodeLineHeight;
}

function linesFitNodeShape(lines: string[], coreKind: EntityCoreKind): boolean {
  return lines.every((line, index) => {
    const span = topFaceSpan(coreKind, lineCenterY(index, lines.length));
    return line.length * M.nodeCharWidth <= span + 1e-6;
  });
}

function distributeWords(words: string[], limits: number[]): { lines: string[]; truncated: boolean } {
  const lines: string[] = [];
  let current = "";
  let lineIndex = 0;
  let truncated = false;
  const pushLine = () => {
    lines.push(current);
    current = "";
    lineIndex += 1;
  };
  for (const word of words) {
    if (lineIndex >= limits.length) {
      truncated = true;
      break;
    }
    let remaining = word;
    while (remaining.length > 0) {
      if (lineIndex >= limits.length) {
        truncated = true;
        break;
      }
      const limit = limits[lineIndex];
      const room = limit - (current ? current.length + 1 : 0);
      if (limit <= 0) {
        truncated = true;
        break;
      }
      if (remaining.length <= room) {
        current = current ? `${current} ${remaining}` : remaining;
        remaining = "";
      } else if (!current) {
        current = remaining.slice(0, room);
        remaining = remaining.slice(room);
        truncated = true;
        pushLine();
      } else {
        pushLine();
      }
    }
    if (truncated) break;
  }
  if (current && lines.length < limits.length) lines.push(current);
  return { lines, truncated };
}

export function fitNodeLabel(text: string, coreKind: EntityCoreKind): string[] {
  const normal = wrapLabel(text, L.labelChars);
  const topFace = projectLocalPoints(shapeFlatPoints(coreKind).outer, -L.tileHeight);
  const bounds = boundingBoxOfPoints(topFace);
  const maxLines = Math.max(1, Math.floor((bounds.height - 2) / T.nodeLineHeight));
  if (normal.length <= maxLines && linesFitNodeShape(normal, coreKind)) return normal;
  const capacities = (count: number) =>
    Array.from({ length: count }, (_, index) =>
      Math.max(0, Math.floor((topFaceSpan(coreKind, lineCenterY(index, count)) - 2) / M.nodeCharWidth)));
  const words = String(text).trim().split(/\s+/).filter(Boolean);
  let best: { lines: string[]; limits: number[]; shown: number } | null = null;
  let bestBalanced: { lines: string[]; limits: number[]; shown: number } | null = null;
  for (let count = maxLines; count >= 1; count -= 1) {
    const limits = capacities(count);
    const result = distributeWords(words, limits);
    if (!result.truncated && result.lines.length <= count) return result.lines;
    const shown = result.lines.reduce((sum, line) => sum + line.length, 0);
    const candidate = { ...result, limits, shown };
    if (!best || shown > best.shown) best = candidate;
    const minimum = Math.min(...limits);
    const maximum = Math.max(...limits);
    if (maximum > 0 && minimum >= maximum * 0.5 && (!bestBalanced || shown > bestBalanced.shown)) {
      bestBalanced = candidate;
    }
  }
  if (bestBalanced) best = bestBalanced;
  if (!best || best.lines.length === 0) return ["…"];
  const lines = [...best.lines];
  const lastIndex = lines.length - 1;
  const limit = Math.max(1, best.limits[Math.min(lastIndex, best.limits.length - 1)]);
  let last = lines[lastIndex].trimEnd();
  if (last.length > limit - 1) last = last.slice(0, Math.max(0, limit - 1)).trimEnd();
  lines[lastIndex] = `${last}…`;
  return lines;
}

function entityOrderByLayer(scene: SceneScene): Array<{ entity: SceneEntity; layer: number; row: number; rowCount: number }> {
  const byId = new Map(scene.entities.map((entity) => [entity.id, entity]));
  const placed = new Set<string>();
  const layers: SceneEntity[][] = [];
  for (const step of scene.steps) {
    const entities: SceneEntity[] = [];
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

function nodeObstacleBoxFlat(center: Point, coreKind: EntityCoreKind): Rect {
  const points = shapeFlatPolygonForKind(coreKind);
  const xs = points.map((point) => point.x);
  const ys = points.map((point) => point.y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const shift = L.tileHeight;
  return {
    x: center.x + minX - shift,
    y: center.y + minY - shift,
    width: maxX - minX + shift,
    height: maxY - minY + shift,
  };
}

function shapeFlatPolygonForKind(coreKind: EntityCoreKind): Point[] {
  return shapeFlatPoints(coreKind).outer;
}

function shapeSilhouettePolygonsFlat(coreKind: EntityCoreKind, center: Point): Point[][] {
  const outer = shapeFlatPoints(coreKind).outer;
  return [
    translatePoints(outer, center.x, center.y),
    translatePoints(outer, center.x - L.tileHeight, center.y - L.tileHeight),
  ];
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

function buildFlatRoutingGrid(planeBounds: Rect, nodes: FlatNode[]): RoutingGrid {
  const minX = planeBounds.x + L.routeInsetFlat;
  const maxX = planeBounds.x + planeBounds.width - L.routeInsetFlat;
  const minY = planeBounds.y + L.routeInsetFlat;
  const maxY = planeBounds.y + planeBounds.height - L.routeInsetFlat;
  const xs: number[] = [minX, maxX];
  const ys: number[] = [minY, maxY];
  for (const node of nodes) {
    const box = expandRect(nodeObstacleBoxFlat(node.flat, node.coreKind), L.routeClearanceFlat);
    for (const value of [box.x, node.flat.x, box.x + box.width]) {
      if (value >= minX - 1e-6 && value <= maxX + 1e-6) xs.push(value);
    }
    for (const value of [box.y, node.flat.y, box.y + box.height]) {
      if (value >= minY - 1e-6 && value <= maxY + 1e-6) ys.push(value);
    }
  }
  const withMid = (values: number[]): number[] => {
    const sorted = uniqueSorted(values);
    const result: number[] = [];
    for (let index = 0; index < sorted.length; index += 1) {
      result.push(sorted[index]);
      if (index + 1 < sorted.length && sorted[index + 1] - sorted[index] > 12) {
        result.push((sorted[index] + sorted[index + 1]) / 2);
      }
    }
    return result;
  };
  const uniqueXs = withMid(xs);
  const uniqueYs = withMid(ys);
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

function strictProperCrossing(a: Point, b: Point, c: Point, d: Point): boolean {
  const o1 = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
  const o2 = (b.x - a.x) * (d.y - a.y) - (b.y - a.y) * (d.x - a.x);
  if (o1 * o2 >= -1e-6) return false;
  const o3 = (d.x - c.x) * (a.y - c.y) - (d.y - c.y) * (a.x - c.x);
  const o4 = (d.x - c.x) * (b.y - c.y) - (d.y - c.y) * (b.x - c.x);
  return o3 * o4 < -1e-6;
}

function routeFlatEdge(
  grid: RoutingGrid,
  nodes: FlatNode[],
  source: FlatNode,
  target: FlatNode,
  usedEdges: Set<string>,
  usedNodes: Set<number>,
  usedSegments: Array<{ a: Point; b: Point }>,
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
    .map((node) => expandRect(nodeObstacleBoxFlat(node.flat, node.coreKind), L.routeClearanceFlat));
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
      let cost = Math.abs(neighborPoint.x - currentPoint.x) + Math.abs(neighborPoint.y - currentPoint.y);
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
      for (const segment of usedSegments) {
        if (strictProperCrossing(currentPoint, neighborPoint, segment.a, segment.b)) {
          cost += L.routeCrossPenalty;
        }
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
  const nodeBoxes = nodes.map((node) => nodeObstacleBoxFlat(node.flat, node.coreKind));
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
        usedSegments.push({ a: previous, b: point });
      }
    }
  }
  return simplifyFlatPoints(gridPoints);
}

function pointInUnionPolygons(point: Point, polygons: readonly Point[][]): boolean {
  return polygons.some((polygon) => pointInPolygon(point, polygon));
}

function segmentPolygonIntervals(a: Point, b: Point, polygon: readonly Point[]): Array<[number, number]> {
  const ts: number[] = [0, 1];
  for (let index = 0; index < polygon.length; index += 1) {
    const c = polygon[index];
    const d = polygon[(index + 1) % polygon.length];
    const hit = properIntersection(a, b, c, d);
    if (hit && hit.t > 1e-9 && hit.t < 1 - 1e-9) ts.push(hit.t);
  }
  ts.sort((x, y) => x - y);
  const unique: number[] = [];
  for (const value of ts) {
    if (unique.length === 0 || Math.abs(unique[unique.length - 1] - value) > 1e-7) unique.push(value);
  }
  const intervals: Array<[number, number]> = [];
  for (let index = 0; index < unique.length - 1; index += 1) {
    const start = unique[index];
    const end = unique[index + 1];
    if (end - start < 1e-9) continue;
    const middle = { x: a.x + (b.x - a.x) * ((start + end) / 2), y: a.y + (b.y - a.y) * ((start + end) / 2) };
    if (pointInPolygon(middle, polygon)) intervals.push([start, end]);
  }
  return intervals;
}

function mergeIntervals(intervals: Array<[number, number]>): Array<[number, number]> {
  const sorted = [...intervals].sort((a, b) => a[0] - b[0]);
  const merged: Array<[number, number]> = [];
  for (const interval of sorted) {
    const last = merged[merged.length - 1];
    if (last && interval[0] <= last[1] + 1e-7) last[1] = Math.max(last[1], interval[1]);
    else merged.push([interval[0], interval[1]]);
  }
  return merged;
}

function unionExitOnPolyline(
  points: readonly Point[],
  polygons: readonly Point[][],
): { point: Point; segmentIndex: number; t: number } | null {
  if (points.length < 2) return null;
  for (let index = 0; index < points.length - 1; index += 1) {
    const a = points[index];
    const b = points[index + 1];
    if (!pointInUnionPolygons(a, polygons)) return { point: a, segmentIndex: index, t: 0 };
    const intervals = mergeIntervals(polygons.flatMap((polygon) => segmentPolygonIntervals(a, b, polygon)));
    const cover = intervals.find((interval) => interval[0] <= 1e-7);
    if (!cover) return { point: a, segmentIndex: index, t: 0 };
    if (cover[1] < 1 - 1e-7) {
      const t = cover[1];
      return { point: { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t }, segmentIndex: index, t };
    }
  }
  return null;
}

function trimFlatToSilhouettes(
  points: Point[],
  sourcePolygons: readonly Point[][],
  targetPolygons: readonly Point[][],
): Point[] {
  if (points.length < 2) return points;
  const sourceExit = unionExitOnPolyline(points, sourcePolygons);
  const reversed = [...points].reverse();
  const targetExit = unionExitOnPolyline(reversed, targetPolygons);
  if (!sourceExit || !targetExit) return points;
  const entry = targetExit.point;
  const entrySegmentIndex = points.length - 2 - targetExit.segmentIndex;
  const visible: Point[] = [sourceExit.point];
  for (let index = sourceExit.segmentIndex + 1; index <= entrySegmentIndex; index += 1) {
    const point = points[index];
    if (pointInUnionPolygons(point, sourcePolygons) || pointInUnionPolygons(point, targetPolygons)) continue;
    const last = visible[visible.length - 1];
    if (Math.hypot(point.x - last.x, point.y - last.y) > 1e-6) visible.push(point);
  }
  const last = visible[visible.length - 1];
  if (Math.hypot(entry.x - last.x, entry.y - last.y) > 1e-6) visible.push(entry);
  if (visible.length < 2) {
    if (Math.hypot(entry.x - sourceExit.point.x, entry.y - sourceExit.point.y) > 1e-6) {
      return [sourceExit.point, entry];
    }
    return points;
  }
  return simplifyFlatPoints(visible);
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
  style: SceneRelationStyle,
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
    width: Math.max(24, Math.ceil(maxLength * M.relationCharWidth + L.relationLabelPadding * 2)),
    height: lines.length * T.relationLineHeight + L.relationLabelPadding,
  };
}

export function labelRect(label: LabelPlacement): Rect {
  return {
    x: label.x - label.width / 2,
    y: label.y - label.height / 2,
    width: label.width,
    height: label.height,
  };
}

function labelLineVariants(text: string): string[][] {
  const characters = Array.from(String(text).trim());
  if (characters.length === 0) return [[""]];
  const variants: string[][] = [];
  const seen = new Set<string>();
  const add = (lines: string[]) => {
    if (lines.length > 3) return;
    const key = lines.join("\u0000");
    if (seen.has(key)) return;
    seen.add(key);
    variants.push(lines);
  };
  const base = wrapLabel(text, L.relationLabelChars);
  add(base);
  if (characters.length > 12) {
    for (const count of [2, 3]) {
      const width = Math.max(4, Math.ceil(characters.length / count));
      add(wrapLabel(text, width));
    }
  }
  return variants;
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
  const placedAvoid = placedLabels.map((box) => expandRect(box, 3));
  const footprintBoxes = nodeFootprints.map(boundingBoxOfPoints);
  const segmentBoxes = allEdgeSegments.map((segment) => ({
    segment,
    ...boundingBoxOfPoints([segment.a, segment.b]),
  }));
  const xs = edge.points.map((point) => point.x);
  const ys = edge.points.map((point) => point.y);
  const minX = Math.min(...xs) - L.relationLabelMaxDistance;
  const maxX = Math.max(...xs) + L.relationLabelMaxDistance;
  const minY = Math.min(...ys) - L.relationLabelMaxDistance;
  const maxY = Math.max(...ys) + L.relationLabelMaxDistance;
  const midX = (Math.min(...xs) + Math.max(...xs)) / 2;
  const midY = (Math.min(...ys) + Math.max(...ys)) / 2;
  const search = (lines: string[]): { x: number; y: number; score: number; size: { width: number; height: number }; lines: string[] } | null => {
    const size = labelSize(lines);
    const isFree = (centerX: number, centerY: number): boolean => {
      const rect: Rect = {
        x: centerX - size.width / 2,
        y: centerY - size.height / 2,
        width: size.width,
        height: size.height,
      };
      if (!rectCorners(rect).every((corner) => pointInPolygon(corner, planePolygon))) return false;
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
    if (!best) best = scan(1);
    return best ? { ...best, size, lines } : null;
  };
  let chosen: ReturnType<typeof search> = null;
  for (const lines of labelLineVariants(text)) {
    const candidate = search(lines);
    if (!candidate) continue;
    const candidateArea = candidate.size.width * candidate.size.height;
    const chosenArea = chosen ? chosen.size.width * chosen.size.height : 0;
    if (!chosen || candidate.score < chosen.score - 0.75
        || (Math.abs(candidate.score - chosen.score) <= 0.75 && candidateArea < chosenArea)) {
      chosen = candidate;
    }
  }
  if (!chosen) return null;
  const placement: LabelPlacement = {
    x: chosen.x, y: chosen.y, width: chosen.size.width, height: chosen.size.height, lines: chosen.lines,
  };
  const nearest = nearestPointOnPolyline({ x: chosen.x, y: chosen.y }, edge.points);
  const distance = Math.hypot(nearest.x - chosen.x, nearest.y - chosen.y);
  if (distance > L.relationLeaderThreshold) {
    const dx = nearest.x - chosen.x;
    const dy = nearest.y - chosen.y;
    const scaleX = dx !== 0 ? chosen.size.width / 2 / Math.abs(dx) : Number.POSITIVE_INFINITY;
    const scaleY = dy !== 0 ? chosen.size.height / 2 / Math.abs(dy) : Number.POSITIVE_INFINITY;
    const scale = Math.min(1, scaleX, scaleY);
    placement.leader = {
      x1: chosen.x + dx * scale,
      y1: chosen.y + dy * scale,
      x2: nearest.x,
      y2: nearest.y,
    };
  }
  placedLabels.push(labelRect(placement));
  return placement;
}

export function layoutScene(scene: SceneScene): SceneLayout {
  const ordered = entityOrderByLayer(scene);
  const layerCount = Math.max(1, ...ordered.map((entry) => entry.layer + 1));
  const rowCount = Math.max(1, ...ordered.map((entry) => entry.rowCount));
  const hasRelationLabels = scene.relations.some((relation) => relation.label !== undefined);
  const layerPitch = hasRelationLabels ? L.labelLayerPitchFlat : L.layerPitchFlat;
  const rowPitch = hasRelationLabels ? L.labelRowPitchFlat : L.rowPitchFlat;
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
      lines: fitNodeLabel(entry.entity.label, coreEntityKind(entry.entity.kind)),
    };
  });
  const nodeBoxes = flatNodes.map((node) => nodeObstacleBoxFlat(node.flat, node.coreKind));
  const routingBounds = expandRect(boundingBoxOfPoints(nodeBoxes.flatMap(rectCorners)), L.planePaddingFlat);
  const grid = buildFlatRoutingGrid(routingBounds, flatNodes);
  const usedEdges = new Set<string>();
  const usedNodes = new Set<number>();
  const usedSegments: Array<{ a: Point; b: Point }> = [];
  const flatById = new Map(flatNodes.map((node) => [node.entity.id, node]));
  const flatRoutes: Array<{
    relation: SceneRelation;
    index: number;
    coreKind: RelationCoreKind;
    style: SceneRelationStyle;
    fromId: string;
    toId: string;
    visibleFlat: Point[];
  }> = [];
  scene.relations.forEach((relation, index) => {
    const source = flatById.get(relation.from);
    const target = flatById.get(relation.to);
    if (!source || !target) return;
    const coreKind = coreRelationKind(relation.kind);
    const style = tokens.scene.relationStyles[coreKind] as SceneRelationStyle;
    const rawFlatPoints = routeFlatEdge(grid, flatNodes, source, target, usedEdges, usedNodes, usedSegments);
    const sourcePolygons = shapeSilhouettePolygonsFlat(source.coreKind, source.flat);
    const targetPolygons = shapeSilhouettePolygonsFlat(target.coreKind, target.flat);
    const visibleFlat = trimFlatToSilhouettes(rawFlatPoints, sourcePolygons, targetPolygons);
    flatRoutes.push({
      relation,
      index,
      coreKind,
      style,
      fromId: relation.from,
      toId: relation.to,
      visibleFlat,
    });
  });
  const planePadding = hasRelationLabels ? L.planePaddingFlat : L.planePaddingCompactFlat;
  const paddedNodeBoxes = nodeBoxes.map((box) => expandRect(box, planePadding));
  const routePads = flatRoutes.flatMap((route) =>
    route.visibleFlat.flatMap((point) =>
      rectCorners(expandRect({ x: point.x, y: point.y, width: 0, height: 0 }, L.routeInsetFlat + L.planeEdgeClearanceFlat)),
    ),
  );
  const planeHullFlat = convexHull([...paddedNodeBoxes.flatMap(rectCorners), ...routePads]);
  const planePolygonFlat = flatRoundedPolygonPoints(planeHullFlat, L.planeCornerRadiusFlat, 4);
  const planeTopRaw = planePolygonFlat.map(projectFlatPoint);
  const rawBounds = boundingBoxOfPoints(planeTopRaw);
  const rawMinX = rawBounds.x;
  const rawMaxX = rawBounds.x + rawBounds.width;
  const rawMinY = rawBounds.y;
  const rawMaxY = rawBounds.y + rawBounds.height + L.planeDepth;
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
    const shapeFlat = shapeFlatPolygon(node.coreKind, node.flat);
    const shape = shapeFlat.map(project);
    const topShape = translatePoints(shape, 0, -L.tileHeight);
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
      footprint: convexHull([...shape, ...topShape]),
      shape,
      topShape,
    };
  });
  const byId: Record<string, PlacedNode> = Object.fromEntries(nodes.map((node) => [node.entity.id, node]));
  const routed: PlacedEdge[] = flatRoutes.map((route) => {
    const points = route.visibleFlat.map(project);
    const path = roundedEdgePath(points);
    const { startArrow, endArrow } = computeArrows(points, route.style);
    return {
      relation: route.relation,
      index: route.index,
      coreKind: route.coreKind,
      style: route.style,
      fromId: route.fromId,
      toId: route.toId,
      points,
      path,
      startArrow,
      endArrow,
      label: null,
      labels: {},
    };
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
    if (edge.relation.label === undefined) continue;
    edge.label = placeEdgeLabel(edge, footprints, placedLabels, allEdgeSegments, planePolygon);
    if (edge.label) edge.labels[edge.relation.label] = edge.label;
  }
  const variantOrder: Array<{ relationId: string; text: string }> = [];
  const seenVariants = new Set<string>();
  for (const step of scene.steps) {
    for (const action of step.actions) {
      if (action.action !== "change" || action.label === undefined || !action.label.trim()) continue;
      const relation = scene.relations.find((item) => item.id === action.target);
      if (!relation) continue;
      const key = `${relation.id}\u0000${action.label}`;
      if (seenVariants.has(key) || relation.label === action.label) continue;
      seenVariants.add(key);
      variantOrder.push({ relationId: relation.id, text: action.label });
    }
  }
  for (const variant of variantOrder) {
    const edge = routed.find((item) => item.relation.id === variant.relationId);
    if (!edge) continue;
    const variantEdge: PlacedEdge = {
      ...edge,
      relation: { ...edge.relation, label: variant.text },
    };
    const placement = placeEdgeLabel(variantEdge, footprints, placedLabels, allEdgeSegments, planePolygon);
    edge.labels[variant.text] = placement;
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

export function clampStep(stepIndex: number, totalSteps: number): number {
  const last = Math.max(0, totalSteps - 1);
  return Math.max(0, Math.min(last, Math.trunc(stepIndex) || 0));
}

export function stepForKey(key: string, currentStep: number, totalSteps: number): number | null {
  const bounded = clampStep(currentStep, totalSteps);
  if (key === "ArrowRight") {
    const next = Math.min(Math.max(0, totalSteps - 1), bounded + 1);
    return next === bounded ? null : next;
  }
  if (key === "ArrowLeft") {
    const next = Math.max(0, bounded - 1);
    return next === bounded ? null : next;
  }
  return null;
}

export function stateAtStep(scene: SceneScene, stepIndex: number): StepState {
  const active = new Set<string>();
  const added = new Set<string>();
  const highlights = new Set<string>();
  const labels = new Map<string, string>();
  const values = new Map<string, string | undefined>();
  const relationLabels = new Map<string, string>();
  const relationChanges = new Set<string>();
  for (const entity of scene.entities) {
    labels.set(entity.id, entity.label);
    values.set(entity.id, entity.value);
  }
  for (const relation of scene.relations) {
    if (relation.label !== undefined) relationLabels.set(relation.id, relation.label);
  }
  const bounded = clampStep(stepIndex, scene.steps.length);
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
          if (action.label !== undefined) {
            relationLabels.set(action.target, action.label);
            if (index === bounded) relationChanges.add(action.target);
          }
        } else if (entityIds.has(action.target)) {
          if (action.label !== undefined) labels.set(action.target, action.label);
          if (action.value !== undefined) values.set(action.target, action.value);
        }
      }
    }
  }
  return { active, added, highlights, labels, values, relationLabels, relationChanges };
}
