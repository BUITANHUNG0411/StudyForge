import type { EntityCoreKind, RelationCoreKind } from "./types";

export interface KindColorToken {
  top: string;
  side: string;
  stroke: string;
  ink: string;
}

export type RelationDirection = "forward" | "reverse" | "both" | "none";
export type RelationLine = "solid" | "dashed";
export type ArrowheadKind = "triangle" | "open" | "chevron" | "diamond" | "none";

export interface RelationStyle {
  direction: RelationDirection;
  line: RelationLine;
  arrowhead: ArrowheadKind;
}

const relationStyles: Record<RelationCoreKind, RelationStyle> = {
  produces: { direction: "forward", line: "solid", arrowhead: "triangle" },
  transforms: { direction: "forward", line: "dashed", arrowhead: "triangle" },
  contains: { direction: "none", line: "solid", arrowhead: "none" },
  flows_to: { direction: "forward", line: "solid", arrowhead: "chevron" },
  uses: { direction: "forward", line: "dashed", arrowhead: "open" },
  depends_on: { direction: "reverse", line: "dashed", arrowhead: "chevron" },
  configures: { direction: "forward", line: "solid", arrowhead: "diamond" },
};

const relationLinePatterns: Record<RelationLine, string | undefined> = {
  solid: undefined,
  dashed: "7 5",
};

export const tokens = {
  colors: {
    page: "#eef2f8",
    stage: "#dfe7f4",
    surface: "#ffffff",
    surfaceMuted: "#f8fafc",
    text: "#172033",
    muted: "#52607a",
    border: "#c4cfdf",
    accent: "#1d4ed8",
    accentSoft: "#dbeafe",
    focus: "#b45309",
    markerBg: "#fef3c7",
    markerInk: "#7c2d12",
    markerBorder: "#f59e0b",
    relation: "#475569",
    relationNew: "#1d4ed8",
    relationLabel: "#334155",
    floorLine: "#c7d3e8",
    planeFill: "#e7edf8",
    planeSide: "#d3deee",
    shadow: "rgba(23, 32, 51, 0.28)",
  },
  kind: {
    item: { top: "#cbd5e1", side: "#94a3b8", stroke: "#475569", ink: "#172033" },
    container: { top: "#bfdbfe", side: "#60a5fa", stroke: "#1d4ed8", ink: "#172033" },
    actor: { top: "#ddd6fe", side: "#a78bfa", stroke: "#6d28d9", ink: "#172033" },
    data: { top: "#99f6e4", side: "#2dd4bf", stroke: "#0f766e", ink: "#172033" },
    location: { top: "#fde68a", side: "#fbbf24", stroke: "#b45309", ink: "#172033" },
    event: { top: "#fecdd3", side: "#fb7185", stroke: "#be123c", ink: "#172033" },
  } satisfies Record<EntityCoreKind, KindColorToken>,
  // Relation direction, line pattern and arrowhead are declared once per core relation kind.
  relationStyles,
  relationLinePatterns,
  layout: {
    layerStepX: 156,
    layerStepY: 40,
    rowStepX: -56,
    rowStepY: 108,
    nodeHalfWidth: 60,
    nodeTop: 34,
    nodeBottom: 45,
    nodeDepth: 12,
    shapeHalfWidth: 56,
    shapeHalfHeight: 28,
    planePadding: 56,
    planeRadius: 26,
    viewBoxPadding: 20,
    routeClearance: 10,
    routeInset: 8,
    routeBlockedInset: 4,
    routeTurnPenalty: 14,
    routeCrossPenalty: 500,
    routeOverlapPenalty: 800,
    routeCornerRadius: 10,
    arrowLength: 10,
    arrowHalfWidth: 5.5,
    arrowBoundaryHalfWidth: 58,
    arrowBoundaryTop: 32,
    arrowBoundaryBottom: 42,
    labelChars: 16,
    relationLabelChars: 16,
    relationLabelLineHeight: 13,
    relationLabelCharWidth: 6.1,
    relationLabelPadding: 5,
    relationLabelOffset: 9,
  },
  spacing: {
    xxs: 4,
    xs: 8,
    sm: 12,
    md: 16,
    lg: 20,
    xl: 28,
  },
  radii: {
    sm: 6,
    md: 10,
    lg: 16,
    pill: 999,
  },
  typography: {
    sans: "'Noto Sans', 'DejaVu Sans', sans-serif",
    mono: "'Noto Sans Mono', 'DejaVu Sans Mono', monospace",
    xs: 11,
    sm: 12,
    md: 14,
    lg: 17,
    xl: 22,
    node: 10.5,
    relation: 10.5,
  },
  opacity: {
    hidden: 0,
    dimmedNode: 0.62,
    dimmedEdge: 0.34,
    full: 1,
  },
  motion: {
    stepMs: 240,
    captionMs: 180,
    ease: "cubic-bezier(0.22, 1, 0.36, 1)",
    easeBezier: [0.22, 1, 0.36, 1] as [number, number, number, number],
  },
  shadows: {
    panel: "0 1px 3px rgba(23, 32, 51, 30)",
  },
} as const;

export const kindToken = (kind: EntityCoreKind): KindColorToken => tokens.kind[kind];
