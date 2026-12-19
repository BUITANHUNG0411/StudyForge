import type { EntityCoreKind } from "./types";
import {
  flatCirclePoints,
  flatRoundedPolygonPoints,
  flatRoundedRectPoints,
  pathFromPoints,
  projectLocalPoints,
  type Point,
} from "./shapes";
import { kindToken, tokens } from "./tokens";

interface EntityShapeProps {
  coreKind: EntityCoreKind;
  highlighted: boolean;
}

function regularPolygonPoints(radius: number, sides: number, offset: number): Point[] {
  const points: Point[] = [];
  for (let index = 0; index < sides; index += 1) {
    const angle = offset + (Math.PI * 2 * index) / sides;
    points.push({ x: Math.cos(angle) * radius, y: Math.sin(angle) * radius });
  }
  return points;
}

function shapeFlatPoints(coreKind: EntityCoreKind): { outer: Point[]; inner?: Point[] } {
  const half = tokens.layout.tileHalfFlat;
  if (coreKind === "item") {
    return { outer: flatRoundedRectPoints(half - 1, half - 1, 9, 4) };
  }
  if (coreKind === "container") {
    return {
      outer: flatRoundedRectPoints(half - 1, half - 2, 9, 4),
      inner: flatRoundedRectPoints(16, 15, 6, 3),
    };
  }
  if (coreKind === "actor") {
    return { outer: flatCirclePoints(28, 32) };
  }
  if (coreKind === "data") {
    return {
      outer: flatRoundedPolygonPoints(
        [
          { x: -half * 0.94, y: 0 },
          { x: -half * 0.52, y: -half * 0.86 },
          { x: half * 0.52, y: -half * 0.86 },
          { x: half * 0.94, y: 0 },
          { x: half * 0.52, y: half * 0.86 },
          { x: -half * 0.52, y: half * 0.86 },
        ],
        5,
        3,
      ),
    };
  }
  if (coreKind === "location") {
    return {
      outer: flatRoundedPolygonPoints(
        regularPolygonPoints(half - 1, 8, Math.PI / 8),
        4,
        3,
      ),
    };
  }
  return {
    outer: flatRoundedRectPoints(half - 1, half * 0.66, half * 0.66, 4),
  };
}

export function EntityShape({ coreKind, highlighted }: EntityShapeProps) {
  const colors = kindToken(coreKind);
  const { outer, inner } = shapeFlatPoints(coreKind);
  const height = tokens.layout.tileHeight;
  const stroke = highlighted ? tokens.colors.accent : colors.stroke;
  const basePath = pathFromPoints(projectLocalPoints(outer, 0));
  const topPath = pathFromPoints(projectLocalPoints(outer, -height));
  const holePath = inner ? pathFromPoints(projectLocalPoints(inner, -height)) : null;

  return (
    <g data-shape={coreKind}>
      <path
        d={basePath}
        fill={colors.side}
        stroke={stroke}
        strokeWidth={1.3}
        strokeLinejoin="round"
      />
      {holePath ? (
        <>
          <path
            d={topPath}
            fill={colors.top}
            stroke={stroke}
            strokeWidth={highlighted ? 2.2 : 1.5}
            strokeLinejoin="round"
          />
          <path
            d={holePath}
            fill={colors.side}
            fillOpacity={0.42}
            stroke={stroke}
            strokeWidth={1.2}
            strokeLinejoin="round"
          />
        </>
      ) : (
        <path
          d={topPath}
          fill={colors.top}
          stroke={stroke}
          strokeWidth={highlighted ? 2.2 : 1.5}
          strokeLinejoin="round"
        />
      )}
    </g>
  );
}
