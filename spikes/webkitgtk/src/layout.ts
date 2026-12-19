import { tokens, type RelationStyle } from "./tokens";
import { formatPoint, type Point, type Rect } from "./shapes";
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
  x: number;
  y: number;
  lines: string[];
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

export interface LayoutPlane extends Rect {
  radius: number;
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

interface NodeBox extends Rect {
  id: string;
}

export function wrapLabel(text: string, maxChars = L.labelChars): string[] {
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

function boxOfNode(node: PlacedNode): NodeBox {
  return {
    id: node.entity.id,
    x: node.x - L.nodeHalfWidth,
    y: node.y - L.nodeTop,
    width: L.nodeHalfWidth * 2,
    height: L.nodeTop + L.nodeBottom,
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

function uniqueSorted(values: number[]): number[] {
  const sorted = [...values].sort((a, b) => a - b);
  const unique: number[] = [];
  for (const value of sorted) {
    if (unique.length === 0 || Math.abs(unique[unique.length - 1] - value) > 1e-6) {
      unique.push(value);
    }
  }
  return unique;
}

interface RoutingGrid {
  xs: number[];
  ys: number[];
  width: number;
  height: number;
}

function buildRoutingGrid(plane: LayoutPlane, nodes: PlacedNode[]): RoutingGrid {
  const minX = plane.x + L.routeInset;
  const maxX = plane.x + plane.width - L.routeInset;
  const minY = plane.y + L.routeInset;
  const maxY = plane.y + plane.height - L.routeInset;
  const xs: number[] = [minX, maxX];
  const ys: number[] = [minY, maxY];
  for (const node of nodes) {
    const left = node.x - L.nodeHalfWidth - L.routeClearance;
    const centerX = node.x;
    const right = node.x + L.nodeHalfWidth + L.routeClearance;
    const top = node.y - L.nodeTop - L.routeClearance;
    const centerY = node.y;
    const bottom = node.y + L.nodeBottom + L.routeClearance;
    for (const value of [left, centerX, right]) {
      if (value >= minX - 1e-6 && value <= maxX + 1e-6) xs.push(value);
    }
    for (const value of [top, centerY, bottom]) {
      if (value >= minY - 1e-6 && value <= maxY + 1e-6) ys.push(value);
    }
  }
  const uniqueXs = uniqueSorted(xs);
  const uniqueYs = uniqueSorted(ys);
  return { xs: uniqueXs, ys: uniqueYs, width: uniqueXs.length, height: uniqueYs.length };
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

function routeEdge(
  grid: RoutingGrid,
  blockers: NodeBox[],
  source: PlacedNode,
  target: PlacedNode,
  usedEdges: Set<string>,
  usedNodes: Set<number>,
): Point[] {
  const startIx = grid.xs.findIndex((value) => Math.abs(value - source.x) < 1e-6);
  const startIy = grid.ys.findIndex((value) => Math.abs(value - source.y) < 1e-6);
  const goalIx = grid.xs.findIndex((value) => Math.abs(value - target.x) < 1e-6);
  const goalIy = grid.ys.findIndex((value) => Math.abs(value - target.y) < 1e-6);
  if (startIx < 0 || startIy < 0 || goalIx < 0 || goalIy < 0) {
    return [
      { x: source.x, y: source.y },
      { x: target.x, y: target.y },
    ];
  }
  const pointIndex = (ix: number, iy: number) => iy * grid.width + ix;
  const startPointIndex = pointIndex(startIx, startIy);
  const goalPointIndex = pointIndex(goalIx, goalIy);
  if (startPointIndex === goalPointIndex) {
    return [
      { x: source.x, y: source.y },
      { x: target.x, y: target.y },
    ];
  }
  const ignoredIds = new Set([source.entity.id, target.entity.id]);
  const blockingBoxes = blockers
    .filter((box) => !ignoredIds.has(box.id))
    .map((box) => expandRect(box, L.routeBlockedInset));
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
      if (previousDirection !== 4 && previousDirection !== direction) {
        cost += L.routeTurnPenalty;
      }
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
        push({
          f: tentative + heuristic(nx, ny),
          order: orderCounter++,
          state: neighborState,
        });
      }
    }
  }
  if (solvedState === -1) {
    return [
      { x: source.x, y: source.y },
      { x: target.x, y: target.y },
    ];
  }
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
    return {
      x: grid.xs[point % grid.width],
      y: grid.ys[Math.floor(point / grid.width)],
    };
  });
  const usedPointInsideAnyNode = (point: Point): boolean =>
    blockers.some((box) => pointStrictlyInside(point.x, point.y, box));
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
  return simplifyPoints(gridPoints);
}

function simplifyPoints(points: Point[]): Point[] {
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

function arrowBoundaryRect(node: PlacedNode): Rect {
  return {
    x: node.x - L.arrowBoundaryHalfWidth,
    y: node.y - L.arrowBoundaryTop,
    width: L.arrowBoundaryHalfWidth * 2,
    height: L.arrowBoundaryTop + L.arrowBoundaryBottom,
  };
}

function isOutsideRect(point: Point, rect: Rect): boolean {
  return (
    point.x < rect.x ||
    point.x > rect.x + rect.width ||
    point.y < rect.y ||
    point.y > rect.y + rect.height
  );
}

function exitPoint(inside: Point, outside: Point, rect: Rect): Point {
  const dx = outside.x - inside.x;
  const dy = outside.y - inside.y;
  let t = 1;
  if (dx > 1e-9) t = Math.min(t, (rect.x + rect.width - inside.x) / dx);
  else if (dx < -1e-9) t = Math.min(t, (rect.x - inside.x) / dx);
  if (dy > 1e-9) t = Math.min(t, (rect.y + rect.height - inside.y) / dy);
  else if (dy < -1e-9) t = Math.min(t, (rect.y - inside.y) / dy);
  t = Math.max(0, Math.min(1, t));
  return { x: inside.x + dx * t, y: inside.y + dy * t };
}

function trimToBoundaries(points: Point[], source: PlacedNode, target: PlacedNode): Point[] {
  if (points.length < 2) return points;
  const sourceRect = arrowBoundaryRect(source);
  const targetRect = arrowBoundaryRect(target);
  let startIndex = -1;
  for (let index = 0; index < points.length - 1; index += 1) {
    if (!isOutsideRect(points[index], sourceRect) && isOutsideRect(points[index + 1], sourceRect)) {
      startIndex = index;
      break;
    }
  }
  let endIndex = -1;
  for (let index = points.length - 2; index >= 0; index -= 1) {
    if (isOutsideRect(points[index], targetRect) && !isOutsideRect(points[index + 1], targetRect)) {
      endIndex = index;
      break;
    }
  }
  if (startIndex < 0 || endIndex < 0) return points;
  const startExit = exitPoint(points[startIndex], points[startIndex + 1], sourceRect);
  const endEntry = exitPoint(points[endIndex + 1], points[endIndex], targetRect);
  const visible: Point[] = [startExit];
  for (let index = startIndex + 1; index <= endIndex; index += 1) {
    const point = points[index];
    if (isOutsideRect(point, sourceRect) && isOutsideRect(point, targetRect)) {
      const last = visible[visible.length - 1];
      if (Math.hypot(point.x - last.x, point.y - last.y) > 1e-6) visible.push(point);
    }
  }
  const last = visible[visible.length - 1];
  if (Math.hypot(endEntry.x - last.x, endEntry.y - last.y) > 1e-6) visible.push(endEntry);
  return visible.length >= 2 ? visible : points;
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

function orientation(a: Point, b: Point, c: Point): number {
  return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
}

function segmentsCross(a: Point, b: Point, c: Point, d: Point): boolean {
  const o1 = orientation(a, b, c);
  const o2 = orientation(a, b, d);
  const o3 = orientation(c, d, a);
  const o4 = orientation(c, d, b);
  return o1 * o2 < 0 && o3 * o4 < 0;
}

function segmentCrossesRect(a: Point, b: Point, rect: Rect): boolean {
  const corners: Point[] = [
    { x: rect.x, y: rect.y },
    { x: rect.x + rect.width, y: rect.y },
    { x: rect.x + rect.width, y: rect.y + rect.height },
    { x: rect.x, y: rect.y + rect.height },
  ];
  for (let index = 0; index < 4; index += 1) {
    if (segmentsCross(a, b, corners[index], corners[(index + 1) % 4])) return true;
  }
  const pointInRect = (point: Point) =>
    point.x >= rect.x &&
    point.x <= rect.x + rect.width &&
    point.y >= rect.y &&
    point.y <= rect.y + rect.height;
  return pointInRect(a) || pointInRect(b);
}

function distancePointToSegment(point: Point, a: Point, b: Point): number {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const lengthSquared = dx * dx + dy * dy || 1;
  const t = Math.max(0, Math.min(1, ((point.x - a.x) * dx + (point.y - a.y) * dy) / lengthSquared));
  return Math.hypot(point.x - (a.x + t * dx), point.y - (a.y + t * dy));
}

function placeEdgeLabel(
  edge: PlacedEdge,
  nodeBoxes: NodeBox[],
  placedLabels: Rect[],
  allEdgeSegments: Array<{ a: Point; b: Point }>,
  plane: LayoutPlane,
): LabelPlacement | null {
  const text = edge.relation.label;
  if (!text) return null;
  const lines = [text];
  const size = labelSize(lines);
  const segments: Array<{ a: Point; b: Point; length: number }> = [];
  for (let index = 0; index < edge.points.length - 1; index += 1) {
    const a = edge.points[index];
    const b = edge.points[index + 1];
    segments.push({ a, b, length: Math.hypot(b.x - a.x, b.y - a.y) });
  }
  segments.sort((left, right) => right.length - left.length);
  const nodeAvoid = nodeBoxes.map((box) => expandRect(box, 4));
  const placedAvoid = placedLabels.map((box) => expandRect(box, 3));
  const margin = 4;
  const isFree = (centerX: number, centerY: number): boolean => {
    const rect: Rect = {
      x: centerX - size.width / 2,
      y: centerY - size.height / 2,
      width: size.width,
      height: size.height,
    };
    if (
      rect.x < plane.x + margin ||
      rect.y < plane.y + margin ||
      rect.x + rect.width > plane.x + plane.width - margin ||
      rect.y + rect.height > plane.y + plane.height - margin
    ) {
      return false;
    }
    for (const box of nodeAvoid) if (overlapArea(rect, box) > 0) return false;
    for (const box of placedAvoid) if (overlapArea(rect, box) > 0) return false;
    const segmentAvoid = expandRect(rect, 2);
    for (const segment of allEdgeSegments) {
      if (segmentCrossesRect(segment.a, segment.b, segmentAvoid)) return false;
    }
    return true;
  };
  const baseOffset = size.height / 2 + 8;
  const distances = [baseOffset, baseOffset + 12, baseOffset + 26, baseOffset + 42, baseOffset + 60];
  for (const segment of segments) {
    if (segment.length < 6) continue;
    const ux = (segment.b.x - segment.a.x) / segment.length;
    const uy = (segment.b.y - segment.a.y) / segment.length;
    const perpendicularX = -uy;
    const perpendicularY = ux;
    for (const fraction of [0.5, 0.35, 0.65, 0.2, 0.8]) {
      const baseX = segment.a.x + (segment.b.x - segment.a.x) * fraction;
      const baseY = segment.a.y + (segment.b.y - segment.a.y) * fraction;
      for (const side of [1, -1]) {
        for (const distance of distances) {
          const x = baseX + perpendicularX * distance * side;
          const y = baseY + perpendicularY * distance * side;
          if (isFree(x, y)) {
            const placement = { x, y, width: size.width, height: size.height, lines };
            placedLabels.push({
              x: x - size.width / 2,
              y: y - size.height / 2,
              width: size.width,
              height: size.height,
            });
            return placement;
          }
        }
      }
    }
  }
  // Fallback: find the closest collision-free spot anywhere in the padded plane.
  let best: { x: number; y: number; distance: number } | null = null;
  const scanStep = 6;
  const minCenterX = plane.x + margin + size.width / 2;
  const maxCenterX = plane.x + plane.width - margin - size.width / 2;
  const minCenterY = plane.y + margin + size.height / 2;
  const maxCenterY = plane.y + plane.height - margin - size.height / 2;
  for (let y = minCenterY; y <= maxCenterY + 1e-6; y += scanStep) {
    for (let x = minCenterX; x <= maxCenterX + 1e-6; x += scanStep) {
      if (!isFree(x, y)) continue;
      let distance = Number.POSITIVE_INFINITY;
      for (let index = 0; index < edge.points.length - 1; index += 1) {
        distance = Math.min(
          distance,
          distancePointToSegment({ x, y }, edge.points[index], edge.points[index + 1]),
        );
      }
      if (!best || distance < best.distance) best = { x, y, distance };
    }
  }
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
  const rawNodes: PlacedNode[] = ordered.map((entry, index) => {
    const centeredRow = entry.row - (entry.rowCount - 1) / 2;
    return {
      entity: entry.entity,
      index,
      coreKind: coreEntityKind(entry.entity.kind),
      layer: entry.layer,
      row: entry.row,
      x: entry.layer * L.layerStepX + centeredRow * L.rowStepX,
      y: entry.layer * L.layerStepY + centeredRow * L.rowStepY,
      lines: wrapLabel(entry.entity.label, L.labelChars),
    };
  });
  const nodeBoxesRaw = rawNodes.map(boxOfNode);
  const minX = Math.min(...nodeBoxesRaw.map((box) => box.x));
  const maxX = Math.max(...nodeBoxesRaw.map((box) => box.x + box.width));
  const minY = Math.min(...nodeBoxesRaw.map((box) => box.y));
  const maxY = Math.max(...nodeBoxesRaw.map((box) => box.y + box.height));
  const planeRaw: LayoutPlane = {
    x: minX - L.planePadding,
    y: minY - L.planePadding,
    width: maxX - minX + L.planePadding * 2,
    height: maxY - minY + L.planePadding * 2,
    radius: L.planeRadius,
  };
  const viewBoxRaw: Rect = {
    x: planeRaw.x - L.viewBoxPadding,
    y: planeRaw.y - L.viewBoxPadding,
    width: planeRaw.width + L.viewBoxPadding * 2,
    height: planeRaw.height + L.viewBoxPadding * 2,
  };
  const shiftX = -viewBoxRaw.x;
  const shiftY = -viewBoxRaw.y;
  const nodes: PlacedNode[] = rawNodes.map((node) => ({
    ...node,
    x: node.x + shiftX,
    y: node.y + shiftY,
  }));
  const byId: Record<string, PlacedNode> = Object.fromEntries(
    nodes.map((node) => [node.entity.id, node]),
  );
  const plane: LayoutPlane = {
    ...planeRaw,
    x: planeRaw.x + shiftX,
    y: planeRaw.y + shiftY,
  };
  const viewBox: Rect = { x: 0, y: 0, width: viewBoxRaw.width, height: viewBoxRaw.height };
  const nodeBoxes = nodes.map(boxOfNode);
  const grid = buildRoutingGrid(plane, nodes);
  const usedEdges = new Set<string>();
  const usedNodes = new Set<number>();
  const routed: Array<{ edge: PlacedEdge; points: Point[] }> = [];
  scene.relations.forEach((relation, index) => {
    const source = byId[relation.from];
    const target = byId[relation.to];
    if (!source || !target) return;
    const coreKind = coreRelationKind(relation.kind);
    const style = tokens.relationStyles[coreKind];
    const rawPoints = routeEdge(grid, nodeBoxes, source, target, usedEdges, usedNodes);
    const points = trimToBoundaries(rawPoints, source, target);
    const path = roundedEdgePath(points);
    const { startArrow, endArrow } = computeArrows(points, style);
    routed.push({
      edge: {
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
      },
      points,
    });
  });
  const allEdgeSegments: Array<{ a: Point; b: Point }> = [];
  for (const item of routed) {
    for (let index = 0; index < item.points.length - 1; index += 1) {
      allEdgeSegments.push({ a: item.points[index], b: item.points[index + 1] });
    }
  }
  const placedLabels: Rect[] = [];
  for (const item of routed) {
    const label = placeEdgeLabel(item.edge, nodeBoxes, placedLabels, allEdgeSegments, plane);
    item.edge.label = label;
  }
  return {
    width: viewBox.width,
    height: viewBox.height,
    viewBox,
    plane,
    nodes,
    edges: routed.map((item) => item.edge),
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
