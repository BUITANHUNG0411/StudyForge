import { useMemo } from "react";
import { layoutScene, stateAtStep, wrapLabel } from "./layout";
import { strings } from "./strings";
import { kindToken, tokens } from "./tokens";
import type { LessonLanguage, SceneFixture } from "./types";

interface SceneViewProps {
  fixture: SceneFixture;
  stepIndex: number;
  language: LessonLanguage;
  reducedMotion: boolean;
}

export function SceneView({ fixture, stepIndex, language, reducedMotion }: SceneViewProps) {
  const t = strings[language];
  const { scene } = fixture;
  const layout = useMemo(() => layoutScene(scene), [scene]);
  const state = useMemo(() => stateAtStep(scene, stepIndex), [scene, stepIndex]);
  const transition = reducedMotion
    ? "none"
    : `transform ${tokens.motion.stepMs}ms ${tokens.motion.ease}, opacity ${tokens.motion.stepMs}ms ${tokens.motion.ease}`;
  const { width, height, nodeHalfWidth, nodeHalfHeight, nodeDepth } = tokens.layout;

  return (
    <svg
      className="scene-svg"
      viewBox={`0 0 ${layout.width} ${layout.height}`}
      role="img"
      aria-label={t.sceneAriaLabel(strings[language].sceneTitles[fixture.key], scene.steps.length)}
      data-scene-id={scene.id}
      data-step-index={stepIndex}
    >
      <polygon
        points={`${width / 2},24 ${width - 24},${height / 2 - 18} ${width / 2},${height - 24} 24,${height / 2 - 18}`}
        fill={tokens.colors.stage}
        stroke={tokens.colors.floorLine}
        strokeWidth={1.5}
      />
      <g className="relations">
        {layout.edges.map((edge) => {
          const visible =
            state.active.has(edge.relation.id) &&
            state.active.has(edge.fromId) &&
            state.active.has(edge.toId);
          const label = state.relationLabels.get(edge.relation.id);
          const highlighted = state.highlights.has(edge.relation.id);
          const stroke = highlighted ? tokens.colors.focus : tokens.colors.relation;
          return (
            <g
              key={edge.relation.id}
              data-relation-id={edge.relation.id}
              data-core-kind={edge.coreKind}
              style={{ opacity: visible ? 1 : 0, transition }}
            >
              <path
                d={edge.path}
                fill="none"
                stroke={stroke}
                strokeWidth={2}
                strokeLinecap="round"
              />
              <polygon points={edge.arrowPoints} fill={stroke} />
              {label !== undefined ? (
                <text
                  x={edge.labelX}
                  y={edge.labelY}
                  textAnchor="middle"
                  fill={tokens.colors.relationLabel}
                  stroke={tokens.colors.surface}
                  strokeWidth={3}
                  strokeLinejoin="round"
                  paintOrder="stroke"
                  fontSize={tokens.typography.xs}
                  style={{ fontFamily: tokens.typography.sans }}
                >
                  <title>{t.aiMarker}</title>
                  {label}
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
            const highlighted = state.highlights.has(node.entity.id);
            const label = state.labels.get(node.entity.id) ?? node.entity.label;
            const value = state.values.get(node.entity.id);
            const lines = wrapLabel(value !== undefined ? `${label} = ${value}` : label);
            const colors = kindToken(node.coreKind);
            const fontSize = lines.length > 2 ? tokens.typography.xs - 0.5 : tokens.typography.xs;
            const lineHeight = 12;
            const transform = visible
              ? highlighted
                ? "translateY(-4px) scale(1.05)"
                : "translateY(0) scale(1)"
              : "translateY(10px) scale(0.96)";
            return (
              <g key={node.entity.id} transform={`translate(${node.x} ${node.y})`}>
                <g
                  data-entity-id={node.entity.id}
                  data-core-kind={node.coreKind}
                  data-provenance={node.entity.provenance}
                  style={{
                    opacity: visible ? 1 : 0,
                    transform,
                    transformBox: "fill-box",
                    transformOrigin: "center",
                    transition,
                    pointerEvents: visible ? "auto" : "none",
                  }}
                >
                  <polygon
                    points={`0,${-nodeHalfHeight} ${nodeHalfWidth},0 0,${nodeHalfHeight} ${-nodeHalfWidth},0`}
                    fill={colors.top}
                    stroke={colors.stroke}
                    strokeWidth={1.4}
                  />
                  <polygon
                    points={`${-nodeHalfWidth},0 0,${nodeHalfHeight} 0,${nodeHalfHeight + nodeDepth} ${-nodeHalfWidth},${nodeDepth}`}
                    fill={colors.side}
                    stroke={colors.stroke}
                    strokeWidth={1.2}
                  />
                  <polygon
                    points={`${nodeHalfWidth},0 0,${nodeHalfHeight} 0,${nodeHalfHeight + nodeDepth} ${nodeHalfWidth},${nodeDepth}`}
                    fill={colors.side}
                    stroke={colors.stroke}
                    strokeWidth={1.2}
                  />
                  <polygon
                    points={`0,${-nodeHalfHeight} ${nodeHalfWidth},0 0,${nodeHalfHeight} ${-nodeHalfWidth},0`}
                    fill="none"
                    stroke={tokens.colors.focus}
                    strokeWidth={2.5}
                    style={{
                      opacity: highlighted ? 1 : 0,
                      transition: reducedMotion
                        ? "none"
                        : `opacity ${tokens.motion.stepMs}ms ${tokens.motion.ease}`,
                    }}
                  />
                  <text
                    x={0}
                    y={0}
                    textAnchor="middle"
                    fill={colors.ink}
                    fontSize={fontSize}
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
                  {node.entity.provenance !== "source" ? (
                    <text
                      x={0}
                      y={nodeHalfHeight + nodeDepth + 12}
                      textAnchor="middle"
                      fill={tokens.colors.markerInk}
                      fontSize={9}
                      style={{ fontFamily: tokens.typography.sans }}
                    >
                      {t.aiMarker}
                    </text>
                  ) : null}
                </g>
              </g>
            );
          })}
      </g>
    </svg>
  );
}
