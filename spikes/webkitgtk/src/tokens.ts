import type { EntityCoreKind } from "./types";

export interface KindColorToken {
  top: string;
  side: string;
  stroke: string;
  ink: string;
}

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
    relationActive: "#1d4ed8",
    relationLabel: "#334155",
    floorLine: "#c7d3e8",
    shadow: "rgba(23, 32, 51, 0.14)",
  },
  kind: {
    item: { top: "#cbd5e1", side: "#94a3b8", stroke: "#475569", ink: "#172033" },
    container: { top: "#bfdbfe", side: "#60a5fa", stroke: "#1d4ed8", ink: "#172033" },
    actor: { top: "#ddd6fe", side: "#a78bfa", stroke: "#6d28d9", ink: "#172033" },
    data: { top: "#99f6e4", side: "#2dd4bf", stroke: "#0f766e", ink: "#172033" },
    location: { top: "#fde68a", side: "#fbbf24", stroke: "#b45309", ink: "#172033" },
    event: { top: "#fecdd3", side: "#fb7185", stroke: "#be123c", ink: "#172033" },
  } satisfies Record<EntityCoreKind, KindColorToken>,
  layout: {
    width: 820,
    height: 580,
    gridColumns: 4,
    gridDx: 130,
    gridDy: 78,
    nodeHalfWidth: 68,
    nodeHalfHeight: 32,
    nodeDepth: 14,
    relationBend: 22,
    arrowLength: 9,
    arrowHalfWidth: 5,
    labelChars: 17,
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
