import { tokens } from "./tokens";

export function applyTokens(): void {
  const root = document.documentElement.style;
  root.setProperty("--color-page", tokens.colors.page);
  root.setProperty("--color-stage", tokens.colors.stage);
  root.setProperty("--color-surface", tokens.colors.surface);
  root.setProperty("--color-surface-muted", tokens.colors.surfaceMuted);
  root.setProperty("--color-text", tokens.colors.text);
  root.setProperty("--color-muted", tokens.colors.muted);
  root.setProperty("--color-border", tokens.colors.border);
  root.setProperty("--color-accent", tokens.colors.accent);
  root.setProperty("--color-accent-soft", tokens.colors.accentSoft);
  root.setProperty("--color-focus", tokens.colors.focus);
  root.setProperty("--color-marker-bg", tokens.colors.markerBg);
  root.setProperty("--color-marker-ink", tokens.colors.markerInk);
  root.setProperty("--color-marker-border", tokens.colors.markerBorder);
  root.setProperty("--color-floor-line", tokens.colors.floorLine);
  root.setProperty("--shadow-panel", tokens.shadows.panel);
  for (const [key, value] of Object.entries(tokens.spacing)) {
    root.setProperty(`--space-${key}`, `${value}px`);
  }
  for (const [key, value] of Object.entries(tokens.radii)) {
    root.setProperty(`--radius-${key}`, `${value}px`);
  }
  root.setProperty("--font-sans", tokens.typography.sans);
  root.setProperty("--font-mono", tokens.typography.mono);
  for (const key of ["xs", "sm", "md", "lg", "xl"] as const) {
    root.setProperty(`--text-${key}`, `${tokens.typography[key]}px`);
  }
  root.setProperty("--motion-step", `${tokens.motion.stepMs}ms`);
  root.setProperty("--motion-caption", `${tokens.motion.captionMs}ms`);
  root.setProperty("--motion-ease", tokens.motion.ease);
}
