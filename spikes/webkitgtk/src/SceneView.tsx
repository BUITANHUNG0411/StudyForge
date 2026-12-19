import { useMemo } from "react";
import { EntityShape } from "./EntityShape";
import { layoutScene, stateAtStep, wrapLabel, type ArrowGeometry } from "./layout";
import { strings } from "./strings";
import { tokens } from "./tokens";
import type { ArrowheadKind } from "./tokens";
import type { LessonLanguage, SceneFixture } from "./types";

interface SceneViewProps {
  fixture: SceneFixture;
  stepIndex: number;
  language: LessonLanguage;
  reducedMotion: boolean;
}

interface ArrowHeadProps {
  geometry: ArrowGeometry | null;
  kind: ArrowheadKind;
  color: string;
}

function ArrowHead({ geometry, kind, color }: ArrowHeadProps) {
  if (!geometry || kind === "none") return null;
  const { tipX, tipY, dirX, dirY } = geometry;
  const length = tokens.layout.arrowLength;
  const half = tokens.layout.arrowHalfWidth;
  const perpX = -dirY;
  const perpY = dirX;
  const baseX = tipX - dirX * length;
  const baseY = tipY - dirY * length;
  if (kind === "triangle") {
    return (
      <polygon
        points={`${tipX},${tipY} ${baseX + perpX * half},${baseY + perpY * half} ${baseX - perpX * half},${baseY - perpY * half}`}
        fill={color}
      />
    );
  }
  if (kind === "diamond") {
    const midX = tipX - dirX * length * 0.55;
    const midY = tipY - dirY * length * 0.55;
    return (
      <polygon
        points={`${tipX},${tipY} ${midX + perpX * half},${midY + perpY * half} ${baseX},${baseY} ${midX - perpX * half},${midY - perpY * half}`}
        fill={color}
      />
    );
  }
  if (kind === "chevron") {
    const arm = length * 0.78;
    const chevron = (offset: number) => {
      const cx = tipX - dirX * offset;
      const cy = tipY - dirY * offset;
      const bx = cx - dirX * arm;
      const by = cy - dirY * arm;
      return `M ${bx + perpX * half},${by + perpY * half} L ${cx},${cy} L ${bx - perpX * half},${by - perpY * half}`;
    };
    return (
      <path
        d={`${chevron(0)} ${chevron(length * 0.48)}`}
        fill="none"
        stroke={color}
        strokeWidth={1.7}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    );
  }
  const arm = length * 0.95;
  const armBaseX = tipX - dirX * arm;
  const armBaseY = tipY - dirY * arm;
  return (
    <path
      d={`M ${armBaseX + perpX * half},${armBaseY + perpY * half} L ${tipX},${tipY} L ${armBaseX - perpX * half},${armBaseY - perpY * half}`}
      fill="none"
      stroke={color}
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  );
}

export function SceneView({ fixture, stepIndex, language, reducedMotion }: SceneViewProps) {
  const t = strings[language];
  const { scene } = fixture;
  const layout = useMemo(() => layoutScene(scene), [scene]);
  const state = useMemo(() => stateAtStep(scene, stepIndex), [scene, stepIndex]);
  const transition = reducedMotion
    ? "none"
    : `transform ${tokens.motion.stepMs}ms ${tokens.motion.ease}, opacity ${tokens.motion.stepMs}ms ${tokens.motion.ease}`;
  const { plane, viewBox } = layout;

  return (
    <svg
      className="scene-svg"
      viewBox={`${viewBox.x} ${viewBox.y} ${viewBox.width} ${viewBox.height}`}
      role="img"
      aria-label={t.sceneAriaLabel(t.sceneTitles[fixture.key], scene.steps.length)}
      data-scene-id={scene.id}
      data-step-index={stepIndex}
    >
      <g className="scene-plane">
        <rect
          x={plane.x}
          y={plane.y + 6}
          width={plane.width}
          height={plane.height}
          rx={plane.radius}
          fill={tokens.colors.planeSide}
        />
        <rect
          x={plane.x}
          y={plane.y}
          width={plane.width}
          height={plane.height}
          rx={plane.radius}
          fill={tokens.colors.planeFill}
          stroke={tokens.colors.floorLine}
          strokeWidth={1.5}
        />
      </g>
      <g className="highlight-rings">
        {layout.nodes.map((node) => {
          const visible = state.active.has(node.entity.id);
          const emphasized =
            visible && (state.added.has(node.entity.id) || state.highlights.has(node.entity.id));
          return (
            <g key={`ring-${node.entity.id}`} transform={`translate(${node.x} ${node.y})`}>
              <ellipse
                cx={0}
                cy={4}
                rx={tokens.layout.shapeHalfWidth + 6}
                ry={tokens.layout.shapeHalfHeight + 8}
                fill="none"
                stroke={tokens.colors.accent}
                strokeWidth={2.2}
                style={{
                  opacity: emphasized ? tokens.opacity.full : tokens.opacity.hidden,
                  transition: reducedMotion
                    ? "none"
                    : `opacity ${tokens.motion.stepMs}ms ${tokens.motion.ease}`,
                  pointerEvents: "none",
                }}
              />
            </g>
          );
        })}
      </g>
      <g className="relations">
        {layout.edges.map((edge) => {
          const active =
            state.active.has(edge.relation.id) &&
            state.active.has(edge.fromId) &&
            state.active.has(edge.toId);
          const isNew = active && state.added.has(edge.relation.id);
          const isHighlighted = active && state.highlights.has(edge.relation.id);
          const emphasized = isNew || isHighlighted;
          const opacity = !active
            ? tokens.opacity.hidden
            : emphasized
              ? tokens.opacity.full
              : tokens.opacity.dimmedEdge;
          const color =
            emphasized && isHighlighted && !isNew ? tokens.colors.focus : isNew ? tokens.colors.relationNew : tokens.colors.relation;
          const label = isNew ? edge.label : null;
          const dash = tokens.relationLinePatterns[edge.style.line];
          return (
            <g
              key={edge.relation.id}
              data-relation-id={edge.relation.id}
              data-core-kind={edge.coreKind}
              data-direction={edge.style.direction}
              data-line={edge.style.line}
              data-arrowhead={edge.style.arrowhead}
              style={{ opacity, transition }}
            >
              <path
                d={edge.path}
                fill="none"
                stroke={color}
                strokeWidth={emphasized ? 2.5 : 1.9}
                strokeDasharray={dash}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <ArrowHead geometry={edge.startArrow} kind={edge.style.arrowhead} color={color} />
              <ArrowHead geometry={edge.endArrow} kind={edge.style.arrowhead} color={color} />
              {label ? (
                <text
                  x={label.x}
                  y={label.y}
                  textAnchor="middle"
                  fill={tokens.colors.relationLabel}
                  stroke={tokens.colors.surface}
                  strokeWidth={3.2}
                  strokeLinejoin="round"
                  paintOrder="stroke"
                  fontSize={tokens.typography.relation}
                  style={{ fontFamily: tokens.typography.sans }}
                >
                  {label.lines.map((line, index) => (
                    <tspan
                      key={`${edge.relation.id}-label-${index}`}
                      x={label.x}
                      y={
                        label.y +
                        (index - (label.lines.length - 1) / 2) * tokens.layout.relationLabelLineHeight +
                        4
                      }
                    >
                      {line}
                    </tspan>
                  ))}
                </text>
              ) : null}
            </g>
          );
        })}
      </g>
      <g className="entities">
        {[...layout.nodes]
          .sort((a, b) => a.y - b.y || a.index - b.index)
          .map((node) => {
            const visible = state.active.has(node.entity.id);
            const isNew = visible && state.added.has(node.entity.id);
            const isHighlighted = visible && state.highlights.has(node.entity.id);
            const emphasized = isNew || isHighlighted;
            const opacity = !visible
              ? tokens.opacity.hidden
              : emphasized
                ? tokens.opacity.full
                : tokens.opacity.dimmedNode;
            const label = state.labels.get(node.entity.id) ?? node.entity.label;
            const value = state.values.get(node.entity.id);
            const lines = wrapLabel(value !== undefined ? `${label} = ${value}` : label);
            const lineHeight = tokens.layout.relationLabelLineHeight;
            const transform = !visible
              ? "translateY(10px) scale(0.94)"
              : emphasized
                ? "translateY(-2px) scale(1.045)"
                : "translateY(0) scale(1)";
            return (
              <g key={node.entity.id} transform={`translate(${node.x} ${node.y})`}>
                <g
                  data-entity-id={node.entity.id}
                  data-core-kind={node.coreKind}
                  data-provenance={node.entity.provenance}
                  style={{
                    opacity,
                    transform,
                    transformBox: "fill-box",
                    transformOrigin: "center",
                    transition,
                    pointerEvents: visible ? "auto" : "none",
                  }}
                >
                  <EntityShape coreKind={node.coreKind} />
                  <text
                    x={0}
                    y={0}
                    textAnchor="middle"
                    fill={tokens.kind[node.coreKind].ink}
                    fontSize={tokens.typography.node}
                    style={{ fontFamily: tokens.typography.sans }}
                  >
                    {lines.map((line, index) => (
                      <tspan
                        key={`${node.entity.id}-line-${index}`}
                        x={0}
                        y={(index - (lines.length - 1) / 2) * lineHeight + 4}
                      >
                        {line}
                      </tspan>
                    ))}
                  </text>
                </g>
              </g>
            );
          })}
      </g>
    </svg>
  );
}
