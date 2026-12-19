import type { FrameSummary } from "./types";

export function median(values: readonly number[]): number {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 0 ? (sorted[mid - 1] + sorted[mid]) / 2 : sorted[mid];
}

export function percentile(values: readonly number[], fraction: number): number {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  const rank = Math.min(sorted.length, Math.max(1, Math.ceil(fraction * sorted.length)));
  return sorted[rank - 1];
}

export function summarizeFrames(
  intervals: readonly number[],
  nominalFrameMs: number,
): FrameSummary {
  const clean = intervals.filter((value) => Number.isFinite(value) && value > 0);
  const threshold = Math.round(nominalFrameMs * 1.5 * 1000) / 1000;
  const duration = clean.reduce((sum, value) => sum + value, 0);
  return {
    nominalFrameMs,
    frameCount: clean.length,
    medianFrameMs: median(clean),
    p95FrameMs: percentile(clean, 0.95),
    droppedFrames: clean.filter((value) => value > threshold).length,
    droppedFrameThresholdMs: threshold,
    maxFrameMs: clean.length > 0 ? Math.max(...clean) : 0,
    totalDurationMs: duration,
  };
}
