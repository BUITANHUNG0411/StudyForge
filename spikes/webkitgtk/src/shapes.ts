import { tokens } from "./tokens";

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
  const { isoX, isoY } = tokens.layout;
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

export function flatRoundedPolygonPoints(
  points: readonly Point[],
  radius: number,
  segments = 4,
): Point[] {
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
  return result;
}

export function flatRoundedRectPoints(
  halfWidth: number,
  halfHeight: number,
  radius: number,
  segments = 4,
): Point[] {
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
