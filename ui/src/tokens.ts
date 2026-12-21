export type ThemeName = "light" | "dark";

export interface SceneKindColors {
  top: string;
  side: string;
  stroke: string;
  ink: string;
}

export type SceneRelationDirection = "forward" | "reverse" | "both" | "none";
export type SceneRelationLine = "solid" | "dashed";
export type SceneArrowhead = "triangle" | "open" | "chevron" | "diamond" | "none";

export interface SceneRelationStyle {
  direction: SceneRelationDirection;
  line: SceneRelationLine;
  arrowhead: SceneArrowhead;
}

const sceneKinds = {
  light: {
    item: { top: "#dbe4f0", side: "#9aaec8", stroke: "#3f4f66", ink: "#152033" },
    container: { top: "#cfe3ff", side: "#79aaf5", stroke: "#1d4ed8", ink: "#152033" },
    actor: { top: "#e6dcff", side: "#b09cf5", stroke: "#5b21b6", ink: "#152033" },
    data: { top: "#c6f2e9", side: "#4fc7b5", stroke: "#0f5f59", ink: "#152033" },
    location: { top: "#fde8ae", side: "#eebf45", stroke: "#7a4a08", ink: "#152033" },
    event: { top: "#fcd2d9", side: "#ef8fa1", stroke: "#a51439", ink: "#152033" },
  },
  dark: {
    item: { top: "#33465f", side: "#22344c", stroke: "#a8b7cc", ink: "#eef4ff" },
    container: { top: "#1e3a63", side: "#162c4d", stroke: "#8fb3ff", ink: "#eef4ff" },
    actor: { top: "#322a5e", side: "#251f48", stroke: "#c4b5fd", ink: "#eef4ff" },
    data: { top: "#134e4a", side: "#0f3c39", stroke: "#5eead4", ink: "#ecfeff" },
    location: { top: "#4a3510", side: "#39280c", stroke: "#fbbf24", ink: "#fef3c7" },
    event: { top: "#4c1d2b", side: "#3a1622", stroke: "#fb9aab", ink: "#ffe4e6" },
  },
} satisfies Record<ThemeName, Record<string, SceneKindColors>>;

export const tokens = {
  ui: {
    modelOptionLimit: 200,
    budgets: {
      sceneFrameMs: 25.5,
      firstLessonViewMs: 250,
      readerPeakRssMiB: 800,
      appIdlePssMiB: 360,
      appRunPssMiB: 440,
      readerPeakPssMiB: 460,
      opencodePartPssMiB: 600,
    },
  },
  fonts: {
    sans: "'StudyForge Sans', 'Noto Sans', 'DejaVu Sans', sans-serif",
    mono: "'StudyForge Mono', 'Noto Sans Mono', 'DejaVu Sans Mono', monospace",
  },
  typography: {
    xs: "0.75rem",
    sm: "0.875rem",
    md: "1rem",
    lg: "1.125rem",
    xl: "1.5rem",
    lineHeight: "1.5",
  },
  spacing: {
    xs: "0.25rem",
    sm: "0.5rem",
    md: "0.75rem",
    lg: "1rem",
    xl: "1.5rem",
    xxl: "2rem",
  },
  radii: {
    sm: "0.375rem",
    md: "0.625rem",
    lg: "0.875rem",
    pill: "999px",
  },
  motion: {
    fastMs: 120,
    normalMs: 200,
    ease: "cubic-bezier(0.22, 1, 0.36, 1)",
    easeBezier: [0.22, 1, 0.36, 1] as [number, number, number, number],
  },
  themes: {
    light: {
      page: "#f3f6fb",
      surface: "#ffffff",
      surfaceMuted: "#eef3fa",
      surfaceStrong: "#e2eaf5",
      text: "#152033",
      muted: "#526078",
      border: "#c4d1e3",
      primary: "#1d4ed8",
      primaryHover: "#1e40af",
      primaryForeground: "#ffffff",
      primarySoft: "#dbeafe",
      focus: "#b45309",
      success: "#15803d",
      successSoft: "#dcfce7",
      successBorder: "#86efac",
      warning: "#92400e",
      warningSoft: "#fef3c7",
      warningBorder: "#fcd34d",
      danger: "#b91c1c",
      dangerSoft: "#fee2e2",
      dangerBorder: "#fca5a5",
      overlay: "rgba(21, 32, 51, 0.08)",
      shadow: "0 1px 3px rgba(21, 32, 51, 0.12)",
      spinnerTrack: "#cbd5e1",
    },
    dark: {
      page: "#0d1421",
      surface: "#162032",
      surfaceMuted: "#1c2a40",
      surfaceStrong: "#24344d",
      text: "#eef4ff",
      muted: "#a8b7cc",
      border: "#33465f",
      primary: "#7aa2ff",
      primaryHover: "#9bb8ff",
      primaryForeground: "#0a1220",
      primarySoft: "#1e3157",
      focus: "#fbbf24",
      success: "#86efac",
      successSoft: "#123324",
      successBorder: "#2f7a55",
      warning: "#fcd34d",
      warningSoft: "#3a2c10",
      warningBorder: "#8a641c",
      danger: "#fca5a5",
      dangerSoft: "#3a1717",
      dangerBorder: "#8f3b3b",
      overlay: "rgba(0, 0, 0, 0.35)",
      shadow: "0 1px 4px rgba(0, 0, 0, 0.45)",
      spinnerTrack: "#3b4d66",
    },
  } satisfies Record<ThemeName, Record<string, string>>,
  scene: {
    colors: {
      light: {
        planeFill: "#e7edf8",
        planeSide: "#cfdbec",
        planeLine: "#b7c7dc",
        relation: "#5b6b82",
        relationNew: "#1d4ed8",
        relationHighlight: "#b45309",
        relationLabel: "#334155",
        relationLabelHalo: "#f8fafc",
        accent: "#1d4ed8",
        highlight: "#b45309",
      },
      dark: {
        planeFill: "#1a2940",
        planeSide: "#111c2e",
        planeLine: "#3c5475",
        relation: "#94a3b8",
        relationNew: "#7aa2ff",
        relationHighlight: "#fbbf24",
        relationLabel: "#dbe5f5",
        relationLabelHalo: "#162032",
        accent: "#7aa2ff",
        highlight: "#fbbf24",
      },
    } satisfies Record<ThemeName, Record<string, string>>,
    kinds: sceneKinds,
    relationStyles: {
      produces: { direction: "forward", line: "solid", arrowhead: "triangle" },
      transforms: { direction: "forward", line: "dashed", arrowhead: "triangle" },
      contains: { direction: "none", line: "solid", arrowhead: "none" },
      flows_to: { direction: "forward", line: "solid", arrowhead: "chevron" },
      uses: { direction: "forward", line: "dashed", arrowhead: "open" },
      depends_on: { direction: "reverse", line: "dashed", arrowhead: "chevron" },
      configures: { direction: "forward", line: "solid", arrowhead: "diamond" },
    } satisfies Record<string, SceneRelationStyle>,
    relationLinePatterns: {
      solid: undefined,
      dashed: "10 7",
    } as Record<SceneRelationLine, string | undefined>,
    shapes: {
      itemHalf: 47,
      containerHalfX: 47,
      containerHalfY: 46,
      actorRadius: 57,
      dataHalfX: 59,
      dataHalfY: 52,
      locationRadius: 57,
      eventHalfX: 56,
      eventHalfY: 37,
      cornerRadius: 11,
    },
    layout: {
      isoX: 0.8660254037844386,
      isoY: 0.5,
      tileHeight: 16,
      layerPitchFlat: 146,
      rowPitchFlat: 142,
      labelLayerPitchFlat: 176,
      labelRowPitchFlat: 160,
      planePaddingFlat: 46,
      planePaddingCompactFlat: 20,
      planeCornerRadiusFlat: 12,
      planeDepth: 14,
      routeClearanceFlat: 10,
      routeInsetFlat: 10,
      planeEdgeClearanceFlat: 20,
      routeTurnPenalty: 14,
      routeCrossPenalty: 1_000_000,
      routeOverlapPenalty: 800,
      routeCornerRadius: 12,
      viewBoxPadding: 12,
      arrowLength: 12,
      arrowHalfWidth: 6.5,
      labelChars: 16,
      relationLabelChars: 16,
      relationLabelCharWidth: 6.4,
      relationLabelPadding: 4,
      relationLabelMaxDistance: 80,
      relationLeaderThreshold: 25,
      relationLeaderWidth: 1.2,
      shapeStrokeWidth: 1.6,
      shapeHighlightStrokeWidth: 2.8,
      relationStrokeWidth: 2.4,
      relationHighlightStrokeWidth: 3.4,
      arrowStrokeWidth: 2.4,
      arrowHighlightStrokeWidth: 3.2,
      labelHaloWidth: 4,
      innerFaceOpacity: 0.42,
      nodeBaselineOffset: 5,
      relationBaselineOffset: 4.5,
      highlightLiftPx: 4,
      highlightScale: 1.03,
      hiddenTranslateY: 8,
      hiddenScale: 0.94,
    },
    typography: {
      node: 14,
      nodeLineHeight: 17,
      relation: 12,
      relationLineHeight: 14,
    },
    textMetrics: {
      nodeCharWidth: 8.2,
      relationCharWidth: 8,
    },
    opacity: {
      hidden: 0,
      dimmedNode: 0.58,
      dimmedEdge: 0.32,
      full: 1,
    },
  },
} as const;

function kebab(name: string): string {
  return name.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`);
}

export function themeVariables(theme: ThemeName): Record<string, string> {
  const palette = tokens.themes[theme];
  const variables: Record<string, string> = {};
  for (const [key, value] of Object.entries(palette)) {
    variables[`--sf-${kebab(key)}`] = value;
  }
  for (const [key, value] of Object.entries(tokens.scene.colors[theme])) {
    variables[`--sf-scene-${kebab(key)}`] = value;
  }
  for (const [kind, colors] of Object.entries(tokens.scene.kinds[theme])) {
    for (const [part, value] of Object.entries(colors)) {
      variables[`--sf-scene-kind-${kind}-${part}`] = value;
    }
  }
  variables["--sf-font-sans"] = tokens.fonts.sans;
  variables["--sf-font-mono"] = tokens.fonts.mono;
  variables["--sf-radius-sm"] = tokens.radii.sm;
  variables["--sf-radius-md"] = tokens.radii.md;
  variables["--sf-radius-lg"] = tokens.radii.lg;
  variables["--sf-radius-pill"] = tokens.radii.pill;
  variables["--sf-motion-fast"] = `${tokens.motion.fastMs}ms`;
  variables["--sf-motion-normal"] = `${tokens.motion.normalMs}ms`;
  variables["--sf-motion-ease"] = tokens.motion.ease;
  return variables;
}

export function applyTheme(theme: ThemeName, root: HTMLElement = document.documentElement): void {
  for (const [name, value] of Object.entries(themeVariables(theme))) {
    root.style.setProperty(name, value);
  }
  root.dataset.theme = theme;
  root.style.colorScheme = theme;
}

export function initialTheme(): ThemeName {
  if (typeof window !== "undefined" && typeof window.matchMedia === "function") {
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  return "light";
}
