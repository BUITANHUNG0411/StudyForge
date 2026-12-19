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

export function roundedPolygonPath(points: readonly Point[], radius: number): string {
  if (points.length < 3) return "";
  const corners: Array<{ corner: Point; before: Point; after: Point }> = points.map((corner, index) => {
    const previous = points[(index + points.length - 1) % points.length];
    const next = points[(index + 1) % points.length];
    const prevDx = previous.x - corner.x;
    const prevDy = previous.y - corner.y;
    const nextDx = next.x - corner.x;
    const nextDy = next.y - corner.y;
    const prevLength = Math.hypot(prevDx, prevDy) || 1;
    const nextLength = Math.hypot(nextDx, nextDy) || 1;
    const trim = Math.min(radius, prevLength / 2, nextLength / 2);
    return {
      corner,
      before: {
        x: corner.x + (prevDx / prevLength) * trim,
        y: corner.y + (prevDy / prevLength) * trim,
      },
      after: {
        x: corner.x + (nextDx / nextLength) * trim,
        y: corner.y + (nextDy / nextLength) * trim,
      },
    };
  });
  let path = `M ${formatPoint(corners[0].before)}`;
  for (const entry of corners) {
    path += ` Q ${formatPoint(entry.corner)} ${formatPoint(entry.after)}`;
    const nextBefore = corners[(corners.indexOf(entry) + 1) % corners.length].before;
    path += ` L ${formatPoint(nextBefore)}`;
  }
  return `${path} Z`;
}

export function roundedDiamondPath(halfWidth: number, halfHeight: number, radius: number): string {
  return roundedPolygonPath(
    [
      { x: 0, y: -halfHeight },
      { x: halfWidth, y: 0 },
      { x: 0, y: halfHeight },
      { x: -halfWidth, y: 0 },
    ],
    radius,
  );
}

export function roundedHexagonPath(halfWidth: number, halfHeight: number, radius: number): string {
  const flat = halfWidth * 0.36;
  return roundedPolygonPath(
    [
      { x: -halfWidth + flat, y: -halfHeight },
      { x: halfWidth - flat, y: -halfHeight },
      { x: halfWidth, y: 0 },
      { x: halfWidth - flat, y: halfHeight },
      { x: -halfWidth + flat, y: halfHeight },
      { x: -halfWidth, y: 0 },
    ],
    radius,
  );
}

export function starPoints(halfWidth: number, halfHeight: number, points = 8): Point[] {
  const result: Point[] = [];
  for (let index = 0; index < points * 2; index += 1) {
    const angle = (Math.PI * index) / points - Math.PI / 2;
    const scale = index % 2 === 0 ? 1 : 0.72;
    result.push({
      x: Math.cos(angle) * halfWidth * scale,
      y: Math.sin(angle) * halfHeight * scale,
    });
  }
  return result;
}
