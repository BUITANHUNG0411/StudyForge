export type ThemeName = "light" | "dark";

export const tokens = {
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
