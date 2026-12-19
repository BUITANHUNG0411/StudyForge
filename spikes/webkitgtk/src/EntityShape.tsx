import type { EntityCoreKind } from "./types";
import {
  formatPoint,
  roundedDiamondPath,
  roundedHexagonPath,
  roundedPolygonPath,
  starPoints,
  type Point,
} from "./shapes";
import { kindToken, tokens } from "./tokens";

interface EntityShapeProps {
  coreKind: EntityCoreKind;
}

export function EntityShape({ coreKind }: EntityShapeProps) {
  const colors = kindToken(coreKind);
  const hw = tokens.layout.shapeHalfWidth;
  const hh = tokens.layout.shapeHalfHeight;
  const depth = tokens.layout.nodeDepth;
  const strokeWidth = 1.4;

  if (coreKind === "item") {
    return (
      <g data-shape="item">
        <path
          d={roundedDiamondPath(hw, hh, 12)}
          transform={`translate(0 ${depth})`}
          fill={colors.side}
          stroke={colors.stroke}
          strokeWidth={strokeWidth}
        />
        <path
          d={roundedDiamondPath(hw, hh, 12)}
          fill={colors.top}
          stroke={colors.stroke}
          strokeWidth={strokeWidth}
        />
      </g>
    );
  }

  if (coreKind === "container") {
    return (
      <g data-shape="container">
        <path
          d={roundedDiamondPath(hw, hh, 13)}
          transform={`translate(0 ${depth - 2})`}
          fill={colors.side}
          stroke={colors.stroke}
          strokeWidth={strokeWidth}
        />
        <path
          d={roundedDiamondPath(hw, hh, 13)}
          fill={colors.top}
          stroke={colors.stroke}
          strokeWidth={strokeWidth}
        />
        <path
          d={roundedDiamondPath(hw - 14, hh - 7, 9)}
          fill={tokens.colors.surface}
          fillOpacity={0.72}
          stroke={colors.stroke}
          strokeWidth={1.2}
        />
      </g>
    );
  }

  if (coreKind === "actor") {
    const bodyLeft = -(hw - 10);
    const bodyRight = hw - 10;
    const topY = -6;
    const bottomY = hh + 2;
    return (
      <g data-shape="actor">
        <path
          d={`M ${formatPoint({ x: bodyLeft, y: topY })} L ${formatPoint({ x: bodyLeft, y: bottomY })} Q ${formatPoint({ x: 0, y: bottomY + 15 })} ${formatPoint({ x: bodyRight, y: bottomY })} L ${formatPoint({ x: bodyRight, y: topY })} Z`}
          fill={colors.side}
          stroke={colors.stroke}
          strokeWidth={strokeWidth}
        />
        <ellipse
          cx={0}
          cy={topY}
          rx={hw - 10}
          ry={hh * 0.62}
          fill={colors.top}
          stroke={colors.stroke}
          strokeWidth={strokeWidth}
        />
        <path
          d={`M ${formatPoint({ x: bodyLeft + 2, y: topY + 2 })} Q ${formatPoint({ x: 0, y: topY + 12 })} ${formatPoint({ x: bodyRight - 2, y: topY + 2 })}`}
          fill="none"
          stroke={colors.stroke}
          strokeOpacity={0.5}
          strokeWidth={1}
        />
      </g>
    );
  }

  if (coreKind === "data") {
    return (
      <g data-shape="data">
        <path
          d={roundedHexagonPath(hw, hh, 10)}
          transform={`translate(0 ${depth - 7})`}
          fill={colors.side}
          stroke={colors.stroke}
          strokeWidth={strokeWidth}
        />
        <path
          d={roundedHexagonPath(hw, hh, 10)}
          fill={colors.top}
          stroke={colors.stroke}
          strokeWidth={strokeWidth}
        />
        <path
          d={`M ${formatPoint({ x: -hw + 24, y: -hh + 8 })} L ${formatPoint({ x: -hw + 34, y: -hh + 8 })} M ${formatPoint({ x: hw - 34, y: hh - 8 })} L ${formatPoint({ x: hw - 24, y: hh - 8 })}`}
          fill="none"
          stroke={colors.stroke}
          strokeOpacity={0.45}
          strokeWidth={1.2}
          strokeLinecap="round"
        />
      </g>
    );
  }

  if (coreKind === "location") {
    const pinTop = -tokens.layout.nodeTop + 2;
    const pinBottom = hh + tokens.layout.nodeDepth - 4;
    const pinHalf = hw - 8;
    const pinPath = [
      `M ${formatPoint({ x: 0, y: pinTop })}`,
      `C ${formatPoint({ x: 24, y: pinTop })} ${formatPoint({ x: pinHalf, y: -18 })} ${formatPoint({ x: pinHalf, y: 0 })}`,
      `C ${formatPoint({ x: pinHalf, y: 18 })} ${formatPoint({ x: 20, y: pinBottom - 4 })} ${formatPoint({ x: 0, y: pinBottom })}`,
      `C ${formatPoint({ x: -20, y: pinBottom - 4 })} ${formatPoint({ x: -pinHalf, y: 18 })} ${formatPoint({ x: -pinHalf, y: 0 })}`,
      `C ${formatPoint({ x: -pinHalf, y: -18 })} ${formatPoint({ x: -24, y: pinTop })} ${formatPoint({ x: 0, y: pinTop })} Z`,
    ].join(" ");
    const basePoints: Point[] = [
      { x: 0, y: 10 },
      { x: hw - 4, y: hh - 4 },
      { x: 0, y: hh + 8 },
      { x: -hw + 4, y: hh - 4 },
    ];
    return (
      <g data-shape="location">
        <path
          d={roundedPolygonPath(basePoints, 10)}
          fill={colors.side}
          stroke={colors.stroke}
          strokeWidth={strokeWidth}
        />
        <path d={pinPath} fill={colors.top} stroke={colors.stroke} strokeWidth={strokeWidth} />
        <circle cx={0} cy={-12} r={7} fill={tokens.colors.surface} fillOpacity={0.75} stroke={colors.stroke} strokeWidth={1.1} />
      </g>
    );
  }

  const starTop = starPoints(hw, hh);
  const starBottom = starPoints(hw, hh).map((point) => ({ x: point.x, y: point.y + depth - 4 }));
  return (
    <g data-shape="event">
      <path
        d={roundedPolygonPath(starBottom, 5)}
        transform="translate(0 4)"
        fill={colors.side}
        stroke={colors.stroke}
        strokeWidth={strokeWidth}
      />
      <path
        d={roundedPolygonPath(starTop, 5)}
        fill={colors.top}
        stroke={colors.stroke}
        strokeWidth={strokeWidth}
      />
    </g>
  );
}
