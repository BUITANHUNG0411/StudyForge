import { tokens } from "../tokens";
import type { EntityCoreKind } from "./vocabulary";

export interface Point {
  x: number;
  y: number;
}

export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

export function formatNumber(value: number): string {
  return `${Math.round(value * 100) / 100}`;
}

export function formatPoint(point: Point): string {
  return `${formatNumber(point.x)} ${formatNumber(point.y)}`;
}

export function pathFromPoints(points: readonly Point[], close = true): string {
  if (points.length === 0) return "";
  let path = `M ${formatPoint(points[0])}`;
  for (let index = 1; index < points.length; index += 1) {
    path += ` L ${formatPoint(points[index])}`;
  }
  return close ? `${path} Z` : path;
}

// One isometric projection for the whole scene: flat ground (X, Y) to screen.
export function projectFlatPoint(point: Point): Point {
  const { isoX, isoY } = tokens.scene.layout;
  return {
    x: (point.x - point.y) * isoX,
    y: (point.x + point.y) * isoY,
  };
}

export function projectLocalPoints(points: readonly Point[], yOffset = 0): Point[] {
  return points.map((point) => {
    const projected = projectFlatPoint(point);
    return { x: projected.x, y: projected.y + yOffset };
  });
}

export function translatePoints(points: readonly Point[], dx: number, dy: number): Point[] {
  return points.map((point) => ({ x: point.x + dx, y: point.y + dy }));
}

export function flatRoundedPolygonPoints(points: readonly Point[], radius: number, segments = 4): Point[] {
  if (points.length < 3) return [...points];
  const result: Point[] = [];
  for (let index = 0; index < points.length; index += 1) {
    const previous = points[(index + points.length - 1) % points.length];
    const corner = points[index];
    const next = points[(index + 1) % points.length];
    const prevDx = previous.x - corner.x;
    const prevDy = previous.y - corner.y;
    const nextDx = next.x - corner.x;
    const nextDy = next.y - corner.y;
    const prevLength = Math.hypot(prevDx, prevDy) || 1;
    const nextLength = Math.hypot(nextDx, nextDy) || 1;
    const trim = Math.min(radius, prevLength / 2, nextLength / 2);
    const before = {
      x: corner.x + (prevDx / prevLength) * trim,
      y: corner.y + (prevDy / prevLength) * trim,
    };
    const after = {
      x: corner.x + (nextDx / nextLength) * trim,
      y: corner.y + (nextDy / nextLength) * trim,
    };
    for (let step = 0; step <= segments; step += 1) {
      const t = step / segments;
      const u = 1 - t;
      result.push({
        x: u * u * before.x + 2 * u * t * corner.x + t * t * after.x,
        y: u * u * before.y + 2 * u * t * corner.y + t * t * after.y,
      });
    }
  }
  const deduped: Point[] = [];
  for (const point of result) {
    const previous = deduped[deduped.length - 1];
    if (!previous || Math.hypot(point.x - previous.x, point.y - previous.y) > 1e-6) deduped.push(point);
  }
  if (deduped.length > 1) {
    const first = deduped[0];
    const last = deduped[deduped.length - 1];
    if (Math.hypot(first.x - last.x, first.y - last.y) < 1e-6) deduped.pop();
  }
  return deduped;
}

export function flatRoundedRectPoints(halfWidth: number, halfHeight: number, radius: number, segments = 4): Point[] {
  return flatRoundedPolygonPoints(
    [
      { x: -halfWidth, y: -halfHeight },
      { x: halfWidth, y: -halfHeight },
      { x: halfWidth, y: halfHeight },
      { x: -halfWidth, y: halfHeight },
    ],
    radius,
    segments,
  );
}

export function flatCirclePoints(radius: number, count = 32): Point[] {
  const points: Point[] = [];
  for (let index = 0; index < count; index += 1) {
    const angle = (Math.PI * 2 * index) / count;
    points.push({ x: Math.cos(angle) * radius, y: Math.sin(angle) * radius });
  }
  return points;
}

function regularPolygonPoints(radius: number, sides: number, offset: number): Point[] {
  const points: Point[] = [];
  for (let index = 0; index < sides; index += 1) {
    const angle = offset + (Math.PI * 2 * index) / sides;
    points.push({ x: Math.cos(angle) * radius, y: Math.sin(angle) * radius });
  }
  return points;
}

export function shapeFlatPoints(coreKind: EntityCoreKind): { outer: Point[]; inner?: Point[] } {
  const S = tokens.scene.shapes;
  if (coreKind === "item") {
    return { outer: flatRoundedRectPoints(S.itemHalf, S.itemHalf, S.cornerRadius, 4) };
  }
  if (coreKind === "container") {
    return {
      outer: flatRoundedRectPoints(S.containerHalfX, S.containerHalfY, S.cornerRadius, 4),
      inner: flatRoundedRectPoints(S.containerHalfX * 0.55, S.containerHalfY * 0.47, 8, 3),
    };
  }
  if (coreKind === "actor") {
    return { outer: flatCirclePoints(S.actorRadius, 32) };
  }
  if (coreKind === "data") {
    return {
      outer: flatRoundedPolygonPoints(
        [
          { x: -S.dataHalfX, y: 0 },
          { x: -S.dataHalfX * 0.52, y: -S.dataHalfY },
          { x: S.dataHalfX * 0.52, y: -S.dataHalfY },
          { x: S.dataHalfX, y: 0 },
          { x: S.dataHalfX * 0.52, y: S.dataHalfY },
          { x: -S.dataHalfX * 0.52, y: S.dataHalfY },
        ],
        6,
        3,
      ),
    };
  }
  if (coreKind === "location") {
    return { outer: flatRoundedPolygonPoints(regularPolygonPoints(S.locationRadius, 8, Math.PI / 8), 5, 3) };
  }
  return { outer: flatRoundedRectPoints(S.eventHalfX, S.eventHalfY, S.eventHalfY, 4) };
}

export function shapeFlatPolygon(coreKind: EntityCoreKind, center: Point): Point[] {
  return translatePoints(shapeFlatPoints(coreKind).outer, center.x, center.y);
}

export function convexHull(points: readonly Point[]): Point[] {
  const sorted = [...points].sort((a, b) => a.x - b.x || a.y - b.y);
  if (sorted.length <= 1) return sorted;
  const cross = (origin: Point, a: Point, b: Point) =>
    (a.x - origin.x) * (b.y - origin.y) - (a.y - origin.y) * (b.x - origin.x);
  const lower: Point[] = [];
  for (const point of sorted) {
    while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], point) <= 0) {
      lower.pop();
    }
    lower.push(point);
  }
  const upper: Point[] = [];
  for (let index = sorted.length - 1; index >= 0; index -= 1) {
    const point = sorted[index];
    while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], point) <= 0) {
      upper.pop();
    }
    upper.push(point);
  }
  lower.pop();
  upper.pop();
  return lower.concat(upper);
}

export function boundingBoxOfPoints(points: readonly Point[]): Rect {
  const xs = points.map((point) => point.x);
  const ys = points.map((point) => point.y);
  const minX = Math.min(...xs);
  const minY = Math.min(...ys);
  return { x: minX, y: minY, width: Math.max(...xs) - minX, height: Math.max(...ys) - minY };
}

export function expandRect(rect: Rect, amount: number): Rect {
  return {
    x: rect.x - amount,
    y: rect.y - amount,
    width: rect.width + amount * 2,
    height: rect.height + amount * 2,
  };
}

export function rectCorners(rect: Rect): Point[] {
  return [
    { x: rect.x, y: rect.y },
    { x: rect.x + rect.width, y: rect.y },
    { x: rect.x + rect.width, y: rect.y + rect.height },
    { x: rect.x, y: rect.y + rect.height },
  ];
}

export function boxesOverlap(a: Rect, b: Rect): boolean {
  return (
    Math.max(a.x, b.x) < Math.min(a.x + a.width, b.x + b.width) &&
    Math.max(a.y, b.y) < Math.min(a.y + a.height, b.y + b.height)
  );
}

export function overlapArea(a: Rect, b: Rect): number {
  const width = Math.max(0, Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x));
  const height = Math.max(0, Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y));
  return width * height;
}

export function pointOnSegment(point: Point, a: Point, b: Point): boolean {
  const lengthSquared = (b.x - a.x) ** 2 + (b.y - a.y) ** 2;
  if (lengthSquared < 1e-12) return Math.hypot(point.x - a.x, point.y - a.y) < 1e-6;
  const cross = (point.x - a.x) * (b.y - a.y) - (point.y - a.y) * (b.x - a.x);
  if (Math.abs(cross) > 1e-6) return false;
  const dot = (point.x - a.x) * (b.x - a.x) + (point.y - a.y) * (b.y - a.y);
  if (dot < -1e-6) return false;
  return dot <= lengthSquared + 1e-6;
}

export function pointInPolygon(point: Point, polygon: readonly Point[]): boolean {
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

export function pointStrictlyInside(px: number, py: number, rect: Rect): boolean {
  return px > rect.x && px < rect.x + rect.width && py > rect.y && py < rect.y + rect.height;
}

export function properIntersection(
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

export function segmentsIntersectInclusive(a: Point, b: Point, c: Point, d: Point): boolean {
  if (properIntersection(a, b, c, d) !== null) return true;
  return (
    pointOnSegment(a, c, d) ||
    pointOnSegment(b, c, d) ||
    pointOnSegment(c, a, b) ||
    pointOnSegment(d, a, b)
  );
}

export function segmentIntersectsPolygon(a: Point, b: Point, polygon: readonly Point[]): boolean {
  if (pointInPolygon(a, polygon) || pointInPolygon(b, polygon)) return true;
  for (let index = 0; index < polygon.length; index += 1) {
    if (segmentsIntersectInclusive(a, b, polygon[index], polygon[(index + 1) % polygon.length])) return true;
  }
  return false;
}

export function segmentCrossesRect(a: Point, b: Point, rect: Rect): boolean {
  const corners = rectCorners(rect);
  if (pointInPolygon(a, corners) || pointInPolygon(b, corners)) return true;
  for (let index = 0; index < 4; index += 1) {
    if (segmentsIntersectInclusive(a, b, corners[index], corners[(index + 1) % 4])) return true;
  }
  return false;
}

export function polygonIntersectsRect(polygon: readonly Point[], rect: Rect): boolean {
  const corners = rectCorners(rect);
  if (polygon.some((point) => pointInPolygon(point, corners))) return true;
  if (corners.some((corner) => pointInPolygon(corner, polygon))) return true;
  for (let index = 0; index < polygon.length; index += 1) {
    const a = polygon[index];
    const b = polygon[(index + 1) % polygon.length];
    if (segmentCrossesRect(a, b, rect)) return true;
  }
  return false;
}

export function segmentIntersectsBox(a: Point, b: Point, box: Rect): boolean {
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

export function distancePointToSegment(point: Point, a: Point, b: Point): number {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const lengthSquared = dx * dx + dy * dy || 1;
  const t = Math.max(0, Math.min(1, ((point.x - a.x) * dx + (point.y - a.y) * dy) / lengthSquared));
  return Math.hypot(point.x - (a.x + t * dx), point.y - (a.y + t * dy));
}

export function distanceToPolyline(point: Point, points: readonly Point[]): number {
  let best = Number.POSITIVE_INFINITY;
  for (let index = 0; index < points.length - 1; index += 1) {
    best = Math.min(best, distancePointToSegment(point, points[index], points[index + 1]));
  }
  return best;
}

export function nearestPointOnPolyline(point: Point, points: readonly Point[]): Point {
  let best = points[0] ?? point;
  let bestDistance = Number.POSITIVE_INFINITY;
  for (let index = 0; index < points.length - 1; index += 1) {
    const a = points[index];
    const b = points[index + 1];
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const lengthSquared = dx * dx + dy * dy;
    const t = lengthSquared > 1e-12
      ? Math.max(0, Math.min(1, ((point.x - a.x) * dx + (point.y - a.y) * dy) / lengthSquared))
      : 0;
    const candidate = { x: a.x + dx * t, y: a.y + dy * t };
    const distance = Math.hypot(candidate.x - point.x, candidate.y - point.y);
    if (distance < bestDistance) {
      bestDistance = distance;
      best = candidate;
    }
  }
  return best;
}

export function segmentPolygonExit(inside: Point, outside: Point, polygon: readonly Point[]): Point {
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

export function distanceToPolygonBoundary(point: Point, polygon: readonly Point[]): number {
  let best = Number.POSITIVE_INFINITY;
  for (let index = 0; index < polygon.length; index += 1) {
    best = Math.min(best, distancePointToSegment(point, polygon[index], polygon[(index + 1) % polygon.length]));
  }
  return best;
}

export function polygonHorizontalSpan(polygon: readonly Point[], y: number): number {
  let minX = Number.POSITIVE_INFINITY;
  let maxX = Number.NEGATIVE_INFINITY;
  for (let index = 0; index < polygon.length; index += 1) {
    const a = polygon[index];
    const b = polygon[(index + 1) % polygon.length];
    if (Math.abs(a.y - y) < 1e-6) {
      minX = Math.min(minX, a.x);
      maxX = Math.max(maxX, a.x);
    }
    if ((a.y <= y && b.y >= y) || (b.y <= y && a.y >= y)) {
      if (Math.abs(b.y - a.y) < 1e-9) {
        minX = Math.min(minX, a.x, b.x);
        maxX = Math.max(maxX, a.x, b.x);
      } else {
        const t = (y - a.y) / (b.y - a.y);
        if (t >= -1e-6 && t <= 1 + 1e-6) {
          const x = a.x + (b.x - a.x) * t;
          minX = Math.min(minX, x);
          maxX = Math.max(maxX, x);
        }
      }
    }
  }
  return minX <= maxX ? maxX - minX : 0;
}
