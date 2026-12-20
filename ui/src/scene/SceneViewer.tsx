import { useCallback, useId, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { motion, useReducedMotion } from "motion/react";
import type { SceneScene } from "../generated/contracts";
import { tokens } from "../tokens";
import type { UiStrings } from "../strings";
import { AiMarker } from "../reader/BlockView";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { EntityShape } from "./EntityShape";
import { fitNodeLabel, layoutScene, stateAtStep, stepForKey, type ArrowGeometry } from "./layout";
import { formatPoint, translatePoints } from "./shapes";

const L = tokens.scene.layout;
const T = tokens.scene.typography;

interface ArrowHeadProps {
  geometry: ArrowGeometry | null;
  kind: "triangle" | "open" | "chevron" | "diamond" | "none";
  color: string;
  emphasized: boolean;
}

function pointsAttribute(points: Array<{ x: number; y: number }>): string {
  return points.map(formatPoint).join(" ");
}

function ArrowHead({ geometry, kind, color, emphasized }: ArrowHeadProps) {
  if (!geometry || kind === "none") return null;
  const { tipX, tipY, dirX, dirY } = geometry;
  const length = L.arrowLength;
  const half = L.arrowHalfWidth;
  const perpX = -dirY;
  const perpY = dirX;
  const baseX = tipX - dirX * length;
  const baseY = tipY - dirY * length;
  const strokeWidth = emphasized ? L.arrowHighlightStrokeWidth : L.arrowStrokeWidth;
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
        strokeWidth={strokeWidth}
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
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  );
}

export interface SceneViewerProps {
  scene: SceneScene;
  lessonMarker: string;
  text: UiStrings;
}

export function SceneViewer({ scene, lessonMarker, text }: SceneViewerProps) {
  const [stepIndex, setStepIndex] = useState(0);
  const reducedMotion = Boolean(useReducedMotion());
  const headingId = useId();
  const containerRef = useRef<HTMLElement>(null);
  const layout = useMemo(() => layoutScene(scene), [scene]);
  const boundedStep = Math.max(0, Math.min(scene.steps.length - 1, stepIndex));
  const state = useMemo(() => stateAtStep(scene, boundedStep), [scene, boundedStep]);
  const totalSteps = scene.steps.length;
  const currentStep = scene.steps[boundedStep] ?? scene.steps[0];
  const transition = reducedMotion
    ? "none"
    : `transform ${tokens.motion.normalMs}ms ${tokens.motion.ease}, opacity ${tokens.motion.normalMs}ms ${tokens.motion.ease}`;
  const { plane, viewBox } = layout;
  const planeBottom = translatePoints(plane.polygon, 0, plane.depth);
  const opacityTokens = tokens.scene.opacity;

  const onKeyDown = useCallback(
    (event: KeyboardEvent<HTMLElement>) => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      const next = stepForKey(event.key, boundedStep, totalSteps);
      if (next === null) return;
      event.preventDefault();
      setStepIndex(next);
    },
    [boundedStep, totalSteps],
  );

  const onPointerDown = useCallback((event: PointerEvent<HTMLElement>) => {
    const target = event.target as Element | null;
    if (target?.closest("button, a, input, select, textarea")) return;
    containerRef.current?.focus();
  }, []);

  return (
    <aside
      ref={containerRef}
      className="reader-scene my-4 rounded-lg border border-primary bg-primary-soft/20 p-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
      data-testid="scene-viewer"
      data-step-index={boundedStep}
      data-reduced-motion={reducedMotion ? "true" : "false"}
      data-scene-kind={scene.kind}
      tabIndex={0}
      aria-labelledby={headingId}
      onKeyDown={onKeyDown}
      onPointerDown={onPointerDown}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{text.sceneLabel}</p>
          <h3 id={headingId} className="mt-0.5 text-base font-bold" data-testid="scene-caption">
            {scene.caption}
          </h3>
        </div>
        <AiMarker text={lessonMarker} />
      </div>

      <div className="mt-3 rounded-md border border-border bg-surface-muted p-2 sm:p-3">
        <svg
          className="scene-svg block h-auto w-full"
          viewBox={`${viewBox.x} ${viewBox.y} ${viewBox.width} ${viewBox.height}`}
          role="img"
          aria-label={text.sceneAriaLabel(scene.caption, totalSteps)}
          data-testid="scene-svg"
          data-step-index={boundedStep}
          data-reduced-motion={reducedMotion ? "true" : "false"}
        >
          <g className="scene-plane">
            <polygon
              points={pointsAttribute(planeBottom)}
              style={{ fill: "var(--sf-scene-plane-side)", stroke: "var(--sf-scene-plane-side)" }}
              strokeWidth={L.shapeStrokeWidth}
              strokeLinejoin="round"
            />
            <polygon
              points={pointsAttribute(plane.polygon)}
              style={{ fill: "var(--sf-scene-plane-fill)", stroke: "var(--sf-scene-plane-line)" }}
              strokeWidth={L.shapeStrokeWidth}
              strokeLinejoin="round"
            />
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
                ? opacityTokens.hidden
                : emphasized
                  ? opacityTokens.full
                  : opacityTokens.dimmedEdge;
              const color =
                isHighlighted && !isNew
                  ? "var(--sf-scene-relation-highlight)"
                  : isNew
                    ? "var(--sf-scene-relation-new)"
                    : "var(--sf-scene-relation)";
              const isChanged = state.relationChanges.has(edge.relation.id);
              const labelText = isNew || isChanged
                ? (state.relationLabels.get(edge.relation.id) ?? edge.relation.label)
                : undefined;
              const placement = labelText !== undefined
                ? (edge.labels[labelText] ?? (labelText === edge.relation.label ? edge.label : null))
                : null;
              const label = labelText ? placement : null;
              const dash = tokens.scene.relationLinePatterns[edge.style.line];
              return (
                <g
                  key={edge.relation.id}
                  data-relation-core={edge.coreKind}
                  data-direction={edge.style.direction}
                  data-line={edge.style.line}
                  data-arrowhead={edge.style.arrowhead}
                  data-state={!active ? "hidden" : emphasized ? "emphasized" : "dimmed"}
                  style={{ opacity, transition }}
                >
                  <path
                    d={edge.path}
                    fill="none"
                    stroke={color}
                    strokeWidth={emphasized ? L.relationHighlightStrokeWidth : L.relationStrokeWidth}
                    strokeDasharray={dash}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                  <ArrowHead geometry={edge.startArrow} kind={edge.style.arrowhead} color={color} emphasized={emphasized} />
                  <ArrowHead geometry={edge.endArrow} kind={edge.style.arrowhead} color={color} emphasized={emphasized} />
                  {label?.leader ? (
                    <path
                      d={`M ${label.leader.x1} ${label.leader.y1} L ${label.leader.x2} ${label.leader.y2}`}
                      fill="none"
                      stroke={color}
                      strokeWidth={L.relationLeaderWidth}
                      strokeLinecap="round"
                      opacity={0.7}
                      data-testid="relation-label-leader"
                    />
                  ) : null}
                  {label ? (
                    <text
                      x={label.x}
                      y={label.y}
                      textAnchor="middle"
                      style={{
                        fill: "var(--sf-scene-relation-label)",
                        stroke: "var(--sf-scene-relation-label-halo)",
                        fontFamily: tokens.fonts.sans,
                      }}
                      strokeWidth={L.labelHaloWidth}
                      strokeLinejoin="round"
                      paintOrder="stroke"
                      fontSize={T.relation}
                      fontWeight={700}
                    >
                      {label.lines.map((line, index) => (
                        <tspan
                          key={`${edge.relation.id}-label-${index}`}
                          x={label.x}
                          y={label.y + (index - (label.lines.length - 1) / 2) * T.relationLineHeight + L.relationBaselineOffset}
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
                  ? opacityTokens.hidden
                  : emphasized
                    ? opacityTokens.full
                    : opacityTokens.dimmedNode;
                const entityLabel = state.labels.get(node.entity.id) ?? node.entity.label;
                const value = state.values.get(node.entity.id);
                const fullLabel = value !== undefined ? `${entityLabel} = ${value}` : entityLabel;
                const lines = fitNodeLabel(fullLabel, node.coreKind);
                const topFaceCenterY = -L.tileHeight;
                const transform = !visible
                  ? `translateY(${L.hiddenTranslateY}px) scale(${L.hiddenScale})`
                  : emphasized
                    ? `translateY(-${L.highlightLiftPx}px) scale(${L.highlightScale})`
                    : "translateY(0) scale(1)";
                return (
                  <g key={node.entity.id} transform={`translate(${node.x} ${node.y})`}>
                    <g
                      data-entity-core={node.coreKind}
                      data-state={!visible ? "hidden" : emphasized ? "emphasized" : "dimmed"}
                      style={{
                        opacity,
                        transform,
                        transformBox: "fill-box",
                        transformOrigin: "center",
                        transition,
                        pointerEvents: visible ? "auto" : "none",
                      }}
                    >
                      <EntityShape coreKind={node.coreKind} highlighted={emphasized} />
                      <title>{fullLabel}</title>
                      <text
                        x={0}
                        y={0}
                        textAnchor="middle"
                        style={{
                          fill: `var(--sf-scene-kind-${node.coreKind}-ink)`,
                          fontFamily: tokens.fonts.sans,
                        }}
                        fontSize={T.node}
                        fontWeight={700}
                      >
                        {lines.map((line, index) => (
                          <tspan
                            key={`${node.entity.id}-line-${index}`}
                            x={0}
                            y={
                              topFaceCenterY +
                              (index - (lines.length - 1) / 2) * T.nodeLineHeight +
                              L.nodeBaselineOffset
                            }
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
      </div>

      <div className="mt-3 rounded-md border border-border bg-surface p-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Badge variant="primary" data-testid="scene-step-counter">
            {text.sceneStepLabel(boundedStep + 1, totalSteps)}
          </Badge>
        </div>
        <div aria-live="polite" aria-atomic="true">
          <motion.div
            key={boundedStep}
            initial={{ opacity: 0, y: reducedMotion ? 0 : 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{
              duration: reducedMotion ? 0 : tokens.motion.fastMs / 1000,
              ease: tokens.motion.easeBezier,
            }}
          >
            <p className="mt-2 text-sm leading-relaxed" data-testid="scene-step-caption">
              {currentStep?.caption}
            </p>
          </motion.div>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setStepIndex((current) => Math.max(0, current - 1))}
            disabled={boundedStep === 0}
            data-testid="scene-previous"
          >
            {text.scenePrevious}
          </Button>
          <Button
            type="button"
            variant="default"
            size="sm"
            onClick={() => setStepIndex((current) => Math.min(totalSteps - 1, current + 1))}
            disabled={boundedStep >= totalSteps - 1}
            data-testid="scene-next"
          >
            {text.sceneNext}
          </Button>
          <span className="text-xs text-muted-foreground">{text.sceneKeyboardHint}</span>
        </div>
        <ol className="sr-only" data-testid="scene-text-alternative" aria-label={text.sceneStepListLabel}>
          {scene.steps.map((step, index) => (
            <li key={index}>{step.caption}</li>
          ))}
        </ol>
      </div>
    </aside>
  );
}
