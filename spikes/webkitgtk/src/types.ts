export type LessonLanguage = "en" | "vi";

export type Provenance = "source" | "ai-inferred" | "ai-generated";

export type EntityCoreKind =
  | "item"
  | "container"
  | "actor"
  | "data"
  | "location"
  | "event";

export type RelationCoreKind =
  | "produces"
  | "transforms"
  | "contains"
  | "flows_to"
  | "uses"
  | "depends_on"
  | "configures";

export interface Entity {
  id: string;
  kind: string;
  label: string;
  value?: string;
  provenance: Provenance;
}

export interface Relation {
  id: string;
  kind: string;
  from: string;
  to: string;
  label?: string;
}

export type ActionKind = "introduce" | "highlight" | "change" | "remove";

export interface Action {
  action: ActionKind;
  target: string;
  label?: string;
  value?: string;
}

export interface Step {
  caption: string;
  actions: Action[];
}

export interface Scene {
  schema_version: 2;
  id: string;
  kind: "scene";
  caption: string;
  block_ids: string[];
  entities: Entity[];
  relations: Relation[];
  steps: Step[];
}

export type SceneKey = "gpio" | "maths" | "lab";

export interface SceneFixture {
  key: SceneKey;
  language: LessonLanguage;
  fixture: string;
  scene: Scene;
}

export interface SceneBundle {
  scenes: SceneFixture[];
}

export interface FrameSummary {
  nominalFrameMs: number;
  frameCount: number;
  medianFrameMs: number;
  p95FrameMs: number;
  droppedFrames: number;
  droppedFrameThresholdMs: number;
  maxFrameMs: number;
  totalDurationMs: number;
}

export interface BenchmarkResult extends FrameSummary {
  frameIntervalsMs: number[];
  scenesVisited: Array<{ scene: SceneKey; steps: number }>;
  completedAt: string;
}

export interface FirstRenderMetrics {
  firstRenderMs: number | null;
  launchToFirstRenderMs: number | null;
  isTauri: boolean;
  userAgent: string;
  viewport: { width: number; height: number };
  devicePixelRatio: number;
  reducedMotion: boolean;
}

export interface SpikeApi {
  getState: () => {
    ready: boolean;
    sceneKey: SceneKey;
    sceneIndex: number;
    stepIndex: number;
    stepCount: number;
  } & FirstRenderMetrics;
  setView: (sceneIndex: number, stepIndex: number) => {
    sceneKey: SceneKey;
    sceneIndex: number;
    stepIndex: number;
  };
  startBenchmark: () => boolean;
  getBenchmark: () => BenchmarkResult | { error: string } | null;
  getFirstRender: () => FirstRenderMetrics;
}

declare global {
  interface Window {
    __spikeReady?: boolean;
    __spike?: SpikeApi;
  }
}
