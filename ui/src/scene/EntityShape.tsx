import { tokens } from "../tokens";
import { pathFromPoints, projectLocalPoints, shapeFlatPoints } from "./shapes";
import type { EntityCoreKind } from "./vocabulary";

interface EntityShapeProps {
  coreKind: EntityCoreKind;
  highlighted: boolean;
}

function kindColor(coreKind: EntityCoreKind, part: "top" | "side" | "stroke" | "ink"): string {
  return `var(--sf-scene-kind-${coreKind}-${part})`;
}

export function EntityShape({ coreKind, highlighted }: EntityShapeProps) {
  const { outer, inner } = shapeFlatPoints(coreKind);
  const layout = tokens.scene.layout;
  const height = layout.tileHeight;
  const stroke = highlighted ? "var(--sf-scene-accent)" : kindColor(coreKind, "stroke");
  const basePath = pathFromPoints(projectLocalPoints(outer, 0));
  const topPath = pathFromPoints(projectLocalPoints(outer, -height));
  const holePath = inner ? pathFromPoints(projectLocalPoints(inner, -height)) : null;
  const strokeWidth = highlighted ? layout.shapeHighlightStrokeWidth : layout.shapeStrokeWidth;

  return (
    <g data-shape={coreKind}>
      <path d={basePath} fill={kindColor(coreKind, "side")} stroke={stroke} strokeWidth={layout.shapeStrokeWidth} strokeLinejoin="round" />
      {holePath ? (
        <>
          <path d={topPath} fill={kindColor(coreKind, "top")} stroke={stroke} strokeWidth={strokeWidth} strokeLinejoin="round" />
          <path
            d={holePath}
            fill={kindColor(coreKind, "side")}
            fillOpacity={layout.innerFaceOpacity}
            stroke={stroke}
            strokeWidth={layout.shapeStrokeWidth}
            strokeLinejoin="round"
          />
        </>
      ) : (
        <path d={topPath} fill={kindColor(coreKind, "top")} stroke={stroke} strokeWidth={strokeWidth} strokeLinejoin="round" />
      )}
    </g>
  );
}
