import { invoke } from "@tauri-apps/api/core";
import { motion, useReducedMotion } from "motion/react";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import rawBundle from "./data/scenes.json";
import { median, summarizeFrames } from "./metrics";
import { SceneView } from "./SceneView";
import { strings } from "./strings";
import { tokens } from "./tokens";
import type {
  BenchmarkResult,
  FirstRenderMetrics,
  FrameSummary,
  SceneBundle,
  SceneKey,
  SpikeApi,
} from "./types";

const bundle = rawBundle as SceneBundle;

function isTauriRuntime(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

function nextFrame(): Promise<number> {
  return new Promise((resolve) => {
    requestAnimationFrame(resolve);
  });
}

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

async function measureNominalFrameMs(samples = 30): Promise<number> {
  let previous = await nextFrame();
  const intervals: number[] = [];
  for (let index = 0; index < samples; index += 1) {
    const current = await nextFrame();
    intervals.push(current - previous);
    previous = current;
  }
  return median(intervals) || 1000 / 60;
}

interface UiStateRef {
  sceneIndex: number;
  stepIndex: number;
}

export default function App() {
  const [sceneIndex, setSceneIndex] = useState(0);
  const [stepIndex, setStepIndex] = useState(0);
  const reducedMotion = Boolean(useReducedMotion());
  const stateRef = useRef<UiStateRef>({ sceneIndex: 0, stepIndex: 0 });
  const firstRenderRef = useRef<FirstRenderMetrics>({
    firstRenderMs: null,
    launchToFirstRenderMs: null,
    isTauri: false,
    userAgent: "",
    viewport: { width: 0, height: 0 },
    devicePixelRatio: 1,
    reducedMotion: false,
  });
  const benchmarkResultRef = useRef<BenchmarkResult | { error: string } | null>(null);
  const benchmarkRunningRef = useRef(false);
  const runBenchmarkRef = useRef<() => Promise<BenchmarkResult>>(async () => {
    throw new Error("benchmark is not ready");
  });

  const fixture = bundle.scenes[sceneIndex];
  const t = strings[fixture.language];
  const totalSteps = fixture.scene.steps.length;
  const step = fixture.scene.steps[stepIndex];

  stateRef.current = { sceneIndex, stepIndex };

  const selectScene = useCallback(
    (nextSceneIndex: number) => {
      setSceneIndex(nextSceneIndex);
      setStepIndex(0);
    },
    [],
  );

  const goPrevious = useCallback(() => {
    setStepIndex((current) => Math.max(0, current - 1));
  }, []);

  const goNext = useCallback(() => {
    setStepIndex((current) => Math.min(totalSteps - 1, current + 1));
  }, [totalSteps]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target;
      if (
        target instanceof HTMLElement &&
        (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable)
      ) {
        return;
      }
      const current = stateRef.current;
      const total = bundle.scenes[current.sceneIndex].scene.steps.length;
      if (event.key === "ArrowRight") {
        event.preventDefault();
        if (current.stepIndex + 1 < total) setStepIndex(current.stepIndex + 1);
      } else if (event.key === "ArrowLeft") {
        event.preventDefault();
        if (current.stepIndex > 0) setStepIndex(current.stepIndex - 1);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  runBenchmarkRef.current = async () => {
    const nominalFrameMs = await measureNominalFrameMs();
    const frameIntervalsMs: number[] = [];
    let recording = true;
    let previousFrame: number | null = null;
    const loop = (timestamp: number) => {
      if (!recording) return;
      if (previousFrame !== null) frameIntervalsMs.push(timestamp - previousFrame);
      previousFrame = timestamp;
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);

    const startedAt = performance.now();
    const scenesVisited: Array<{ scene: SceneKey; steps: number }> = [];
    for (let sceneCursor = 0; sceneCursor < bundle.scenes.length; sceneCursor += 1) {
      const currentFixture = bundle.scenes[sceneCursor];
      flushSync(() => {
        setSceneIndex(sceneCursor);
        setStepIndex(0);
      });
      await wait(360);
      for (let stepCursor = 1; stepCursor < currentFixture.scene.steps.length; stepCursor += 1) {
        flushSync(() => {
          setStepIndex(stepCursor);
        });
        await wait(420);
      }
      scenesVisited.push({ scene: currentFixture.key, steps: currentFixture.scene.steps.length });
    }
    recording = false;
    await nextFrame();
    const totalDurationMs = performance.now() - startedAt;
    const base: FrameSummary = summarizeFrames(frameIntervalsMs, nominalFrameMs);
    const result: BenchmarkResult = {
      ...base,
      totalDurationMs,
      frameIntervalsMs: frameIntervalsMs.map((value) => Math.round(value * 1000) / 1000),
      scenesVisited,
      completedAt: new Date().toISOString(),
    };
    return result;
  };

  useLayoutEffect(() => {
    let rafId = 0;
    const capture = () => {
      rafId = requestAnimationFrame(() => {
        const firstRenderMs = performance.now();
        const finish = (launchToFirstRenderMs: number | null) => {
          firstRenderRef.current = {
            firstRenderMs,
            launchToFirstRenderMs,
            isTauri: isTauriRuntime(),
            userAgent: navigator.userAgent,
            viewport: { width: window.innerWidth, height: window.innerHeight },
            devicePixelRatio: window.devicePixelRatio,
            reducedMotion: window.matchMedia("(prefers-reduced-motion: reduce)").matches,
          };
          window.__spikeReady = true;
        };
        if (isTauriRuntime()) {
          invoke<number>("startup_elapsed_ms")
            .then((value) => finish(value))
            .catch(() => finish(null));
        } else {
          finish(null);
        }
      });
    };
    capture();
    return () => cancelAnimationFrame(rafId);
  }, []);

  useLayoutEffect(() => {
    const api: SpikeApi = {
      getState: () => {
        const current = stateRef.current;
        const currentFixture = bundle.scenes[current.sceneIndex];
        return {
          ready: Boolean(window.__spikeReady),
          sceneKey: currentFixture.key,
          sceneIndex: current.sceneIndex,
          stepIndex: current.stepIndex,
          stepCount: currentFixture.scene.steps.length,
          ...firstRenderRef.current,
        };
      },
      setView: (nextSceneIndex: number, nextStepIndex: number) => {
        const boundedScene = Math.max(
          0,
          Math.min(bundle.scenes.length - 1, Math.trunc(nextSceneIndex)),
        );
        const boundedStep = Math.max(
          0,
          Math.min(
            bundle.scenes[boundedScene].scene.steps.length - 1,
            Math.trunc(nextStepIndex),
          ),
        );
        flushSync(() => {
          setSceneIndex(boundedScene);
          setStepIndex(boundedStep);
        });
        stateRef.current = { sceneIndex: boundedScene, stepIndex: boundedStep };
        return {
          sceneKey: bundle.scenes[boundedScene].key,
          sceneIndex: boundedScene,
          stepIndex: boundedStep,
        };
      },
      startBenchmark: () => {
        if (benchmarkRunningRef.current) return false;
        benchmarkRunningRef.current = true;
        benchmarkResultRef.current = null;
        const runner = runBenchmarkRef.current;
        runner()
          .then((result) => {
            benchmarkResultRef.current = result;
          })
          .catch((error: unknown) => {
            benchmarkResultRef.current = { error: String(error) };
          })
          .finally(() => {
            benchmarkRunningRef.current = false;
          });
        return true;
      },
      getBenchmark: () => benchmarkResultRef.current,
      getFirstRender: () => firstRenderRef.current,
    };
    window.__spike = api;
  }, []);

  return (
    <div className="app" data-language={fixture.language}>
      <header className="app-header">
        <div className="app-heading">
          <h1>{t.appTitle}</h1>
          <p>{t.appSubtitle}</p>
        </div>
        <div className="scene-tabs" role="tablist" aria-label={t.scenesLabel}>
          {bundle.scenes.map((item, index) => {
            const itemStrings = strings[item.language];
            const selected = index === sceneIndex;
            return (
              <button
                key={item.key}
                type="button"
                role="tab"
                aria-selected={selected}
                className={`scene-tab${selected ? " is-selected" : ""}`}
                onClick={() => selectScene(index)}
              >
                {itemStrings.sceneTitles[item.key]}
              </button>
            );
          })}
        </div>
      </header>
      <main className="workspace">
        <section className="stage-panel" aria-label={t.sceneAriaLabel(t.sceneTitles[fixture.key], totalSteps)}>
          <SceneView
            fixture={fixture}
            stepIndex={stepIndex}
            language={fixture.language}
            reducedMotion={reducedMotion}
          />
        </section>
        <aside className="sidebar">
          <section className="scene-meta">
            <p className="eyebrow">{t.sceneCaptionLabel}</p>
            <h2>{t.sceneTitles[fixture.key]}</h2>
            <p className="scene-caption">{fixture.scene.caption}</p>
            <div className="marker-row">
              <span className="ai-marker">{t.aiMarker}</span>
            </div>
            <p className="relations-note">{t.relationsNote}</p>
          </section>
          <section className="step-card" aria-live="polite" aria-atomic="true">
            <div className="step-card-head">
              <span className="step-counter">{t.stepLabel(stepIndex + 1, totalSteps)}</span>
            </div>
            <motion.div
              key={`${fixture.key}-${stepIndex}`}
              initial={{ opacity: 0, y: reducedMotion ? 0 : 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{
                duration: reducedMotion ? 0 : tokens.motion.captionMs / 1000,
                ease: tokens.motion.easeBezier,
              }}
            >
              <p className="step-caption">{step.caption}</p>
              <div className="marker-row">
                <span className="ai-marker">{t.aiMarker}</span>
              </div>
            </motion.div>
            <div className="controls">
              <button
                type="button"
                className="control-button"
                onClick={goPrevious}
                disabled={stepIndex === 0}
                aria-label={t.previous}
              >
                {t.previous}
              </button>
              <button
                type="button"
                className="control-button is-primary"
                onClick={goNext}
                disabled={stepIndex === totalSteps - 1}
                aria-label={t.next}
              >
                {t.next}
              </button>
            </div>
            <p className="keyboard-hint">{t.keyboardHint}</p>
          </section>
          <section className="steps-block" aria-label={t.stepsLabel}>
            <p className="eyebrow">{t.stepsLabel}</p>
            <ol className="step-list">
              {fixture.scene.steps.map((item, index) => (
                <li key={`${fixture.key}-step-${index}`}>
                  <button
                    type="button"
                    className={`step-link${index === stepIndex ? " is-current" : ""}`}
                    aria-current={index === stepIndex ? "step" : undefined}
                    onClick={() => setStepIndex(index)}
                  >
                    <span className="step-number">{index + 1}</span>
                    <span className="step-list-caption">{item.caption}</span>
                    <span className="marker-inline">{t.aiMarker}</span>
                  </button>
                </li>
              ))}
            </ol>
          </section>
        </aside>
      </main>
    </div>
  );
}
