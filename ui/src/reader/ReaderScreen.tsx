import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, ListTree } from "lucide-react";
import type { ApiRun, SceneDocument } from "../generated/contracts";
import { fetchAsset, generateOtherMode, retryFailedParts } from "../api/client";
import { currentLocale, openExternalUrl } from "../platform";
import { strings, type UiLocale } from "../strings";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { cn } from "../lib/utils";
import { SceneViewer } from "../scene/SceneViewer";
import { LessonBlocks } from "./VirtualizedBlocks";
import { AiMarker, BlockView, type ReaderBlockContext } from "./BlockView";
import {
  blockAnchorId,
  buildToc,
  detectLessonLanguage,
  isLongLesson,
  placeScenes,
  type ReaderData,
} from "./model";

function SceneBlock({
  scene,
  lessonMarker,
  text,
}: {
  scene: SceneDocument;
  lessonMarker: string;
  text: (typeof strings)[keyof typeof strings];
}) {
  const [visible, setVisible] = useState(scene.kind !== "scene");
  const holderRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    if (scene.kind !== "scene") return;
    const node = holderRef.current;
    if (!node) return;
    if (typeof IntersectionObserver === "undefined") {
      setVisible(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        setVisible(entries.some((entry) => entry.isIntersecting));
      },
      { rootMargin: "1200px 0px" },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [scene]);
  if (scene.kind === "scene" && visible) {
    return (
      <div ref={holderRef} data-scene-holder="true">
        <SceneViewer scene={scene} lessonMarker={lessonMarker} text={text} />
      </div>
    );
  }
  const lazy = scene.kind === "scene";
  return (
    <div ref={holderRef} data-scene-holder="true">
      <aside
        className={`reader-scene my-4 rounded-lg border border-dashed border-primary p-4 ${
          lazy ? "min-h-[22rem] bg-primary-soft/10" : "bg-primary-soft/30"
        }`}
        data-testid={lazy ? "scene-lazy" : "scene-placeholder"}
        data-scene-kind={scene.kind}
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {text.sceneLabel}
            </p>
            <h3 className="mt-0.5 text-base font-bold">{scene.caption}</h3>
          </div>
          <AiMarker text={lessonMarker} />
        </div>
        <p className="mt-3 text-sm text-muted-foreground">
          {lazy ? text.sceneLoading : text.sceneUnavailable}
        </p>
        {lazy && (
          <ol className="sr-only" data-testid="scene-lazy-text-alternative">
            {scene.steps.map((step, index) => (
              <li key={index}>{step.caption}</li>
            ))}
          </ol>
        )}
      </aside>
    </div>
  );
}

export function ReaderScreen({
  data,
  locale: localeProp,
  onBack,
  onRetryRun,
}: {
  data: ReaderData;
  locale?: UiLocale;
  onBack: () => void;
  onRetryRun?: (run: ApiRun) => void;
}) {
  const uiLocale = localeProp ?? currentLocale();
  const text = strings[uiLocale];
  const blocks = data.result.blocks.blocks;
  const scenes = data.result.blocks.scenes ?? [];
  const toc = useMemo(() => buildToc(blocks), [blocks]);
  const placements = useMemo(() => placeScenes(blocks, scenes), [blocks, scenes]);
  const lessonLanguage = useMemo(() => detectLessonLanguage(data.result.blocks), [data.result.blocks]);
  const lessonText = strings[lessonLanguage];
  const failedParts = data.result.failed_parts ?? [];
  const failedByBlock = useMemo(() => {
    const map: Record<string, NonNullable<typeof failedParts[number]>> = {};
    for (const part of failedParts) {
      if (part && typeof part.block_id === "string") map[part.block_id] = part;
    }
    return map;
  }, [failedParts]);
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState<string | null>(null);
  const [generatingOther, setGeneratingOther] = useState(false);
  const [otherModeError, setOtherModeError] = useState<string | null>(null);
  const [activeHeading, setActiveHeading] = useState<string | null>(toc[0]?.block.id ?? null);
  const [assetUrls, setAssetUrls] = useState<Record<string, string>>({});
  const [assetErrors, setAssetErrors] = useState<Record<string, boolean>>({});
  const [linkError, setLinkError] = useState<string | null>(null);
  const assetControllers = useRef<Map<string, AbortController>>(new Map());
  const assetObjectUrls = useRef<string[]>([]);
  const assetUrlsRef = useRef<Record<string, string>>({});
  const requestedAssets = useRef<Set<string>>(new Set());
  const assetsActive = useRef(true);

  useEffect(() => {
    assetsActive.current = true;
    assetUrlsRef.current = {};
    setAssetUrls({});
    setAssetErrors({});
    return () => {
      assetsActive.current = false;
      requestedAssets.current.clear();
      for (const controller of assetControllers.current.values()) controller.abort();
      assetControllers.current.clear();
      for (const url of assetObjectUrls.current) URL.revokeObjectURL(url);
      assetObjectUrls.current = [];
      assetUrlsRef.current = {};
      setAssetUrls({});
      setAssetErrors({});
    };
  }, [data.runId, blocks]);

  const requestAsset = useCallback(
    (assetPath: string) => {
      if (!assetsActive.current || requestedAssets.current.has(assetPath)) return;
      requestedAssets.current.add(assetPath);
      const controller = new AbortController();
      assetControllers.current.set(assetPath, controller);
      fetchAsset(data.runId, assetPath, controller.signal)
        .then((blob) => {
          if (assetControllers.current.get(assetPath) !== controller) return;
          assetControllers.current.delete(assetPath);
          if (!assetsActive.current || !requestedAssets.current.has(assetPath)) return;
          const url = URL.createObjectURL(blob);
          assetObjectUrls.current.push(url);
          assetUrlsRef.current = { ...assetUrlsRef.current, [assetPath]: url };
          setAssetUrls(assetUrlsRef.current);
        })
        .catch(() => {
          if (assetControllers.current.get(assetPath) !== controller) return;
          assetControllers.current.delete(assetPath);
          if (!assetsActive.current || controller.signal.aborted
              || !requestedAssets.current.has(assetPath)) return;
          setAssetErrors((previous) => ({ ...previous, [assetPath]: true }));
        });
    },
    [data.runId],
  );

  const releaseAsset = useCallback((assetPath: string) => {
    requestedAssets.current.delete(assetPath);
    const controller = assetControllers.current.get(assetPath);
    if (controller) {
      assetControllers.current.delete(assetPath);
      controller.abort();
    }
    const url = assetUrlsRef.current[assetPath];
    if (!url) return;
    URL.revokeObjectURL(url);
    assetObjectUrls.current = assetObjectUrls.current.filter((item) => item !== url);
    const next = { ...assetUrlsRef.current };
    delete next[assetPath];
    assetUrlsRef.current = next;
    setAssetUrls(next);
  }, []);

  const scrollToHeading = useCallback((headingId: string) => {
    setActiveHeading(headingId);
    const element = document.getElementById(blockAnchorId(headingId));
    if (!element) return;
    const reduce = typeof window.matchMedia === "function"
      && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    element.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  }, []);

  useEffect(() => {
    if (toc.length === 0) {
      setActiveHeading(null);
      return;
    }
    setActiveHeading(toc[0].block.id);
    let frame = 0;
    const update = () => {
      frame = 0;
      let active = toc[0].block.id;
      const atBottom =
        window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2;
      if (atBottom) {
        active = toc[toc.length - 1].block.id;
      } else {
        for (const item of toc) {
          const element = document.getElementById(blockAnchorId(item.block.id));
          if (!element) continue;
          if (element.getBoundingClientRect().top <= 140) active = item.block.id;
          else break;
        }
      }
      setActiveHeading((previous) => (previous === active ? previous : active));
    };
    const schedule = () => {
      if (!frame) frame = window.requestAnimationFrame(update);
    };
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    update();
    return () => {
      if (frame) window.cancelAnimationFrame(frame);
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
    };
  }, [toc]);

  const openExternal = useCallback((url: string) => {
    setLinkError(null);
    void openExternalUrl(url).catch((error) => {
      setLinkError(error instanceof Error ? error.message : String(error));
    });
  }, []);

  const markAssetError = useCallback((assetPath: string) => {
    setAssetErrors((previous) => (previous[assetPath] ? previous : { ...previous, [assetPath]: true }));
  }, []);

  const context: ReaderBlockContext = {
    text,
    lessonText,
    headings: toc,
    assetUrls,
    assetErrors,
    onAssetRequest: requestAsset,
    onAssetRelease: releaseAsset,
    onAssetError: markAssetError,
    onExternal: openExternal,
    onAnchor: scrollToHeading,
    failedParts: failedByBlock,
  };

  const retryFailed = async () => {
    if (!onRetryRun || retrying) return;
    setRetrying(true);
    setRetryError(null);
    try {
      const run = await retryFailedParts(data.runId);
      onRetryRun(run);
    } catch (error) {
      setRetryError(error instanceof Error && error.message ? error.message.split(/\r?\n/)[0] : String(error));
      setRetrying(false);
    }
  };

  const generateOther = async () => {
    if (!onRetryRun || generatingOther) return;
    setGeneratingOther(true);
    setOtherModeError(null);
    try {
      const run = await generateOtherMode(data.runId, data.mode === "summary" ? "full" : "summary");
      onRetryRun(run);
    } catch (error) {
      setOtherModeError(error instanceof Error && error.message ? error.message.split(/\r?\n/)[0] : String(error));
      setGeneratingOther(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-[calc(100vh-4.5rem)] w-full max-w-6xl flex-col gap-4 px-4 py-6 sm:px-6">
      <a
        href="#reader-content"
        data-testid="reader-skip-link"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2 focus:text-primary focus:shadow-panel"
      >
        {text.readerSkipToContent}
      </a>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
        <div className="flex items-center gap-3">
          <Button type="button" variant="outline" onClick={onBack} data-testid="reader-back">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            {text.readerBack}
          </Button>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {text.readerLessonLabel}
            </p>
            <p className="font-mono text-sm font-semibold" data-testid="reader-lesson">
              {data.lesson}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="primary" data-testid="reader-mode">
            {text.readerModeLabel}: {data.mode === "summary" ? text.modeSummary : text.modeFull}
          </Badge>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void generateOther()}
            disabled={!onRetryRun || generatingOther}
            data-testid="generate-other-mode"
          >
            {generatingOther
              ? text.generatingOther
              : data.mode === "summary" ? text.generateFullVersion : text.generateSummary}
          </Button>
        </div>
        {linkError ? (
          <p className="text-sm text-danger" role="alert">{linkError}</p>
        ) : null}
        {otherModeError ? (
          <p className="text-sm text-danger" role="alert" data-testid="generate-other-error">
            {otherModeError}
          </p>
        ) : null}
      </div>

      <div className="grid gap-5 lg:grid-cols-[240px_minmax(0,1fr)]">
        <aside className="lg:sticky lg:top-4 lg:max-h-[calc(100vh-2rem)] lg:self-start lg:overflow-y-auto">
          <nav
            aria-label={text.readerTableOfContents}
            className="rounded-lg border border-border bg-surface p-3 shadow-panel"
            data-testid="reader-toc"
          >
            <p className="mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-muted-foreground">
              <ListTree className="h-4 w-4" aria-hidden="true" />
              {text.readerTableOfContents}
            </p>
            {toc.length === 0 ? (
              <p className="text-sm text-muted-foreground">{text.readerNoHeadings}</p>
            ) : (
              <ol className="flex flex-col gap-0.5">
                {toc.map((item) => {
                  const active = activeHeading === item.block.id;
                  return (
                    <li key={item.block.id}>
                      <a
                        href={`#${blockAnchorId(item.block.id)}`}
                        className={cn(
                          "block rounded-sm py-1 pr-2 text-sm leading-snug transition-colors hover:bg-surface-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                          active ? "bg-primary-soft font-semibold text-primary" : "text-muted-foreground",
                        )}
                        style={{ paddingLeft: `${(item.level - 1) * 12 + 8}px` }}
                        aria-current={active ? "location" : undefined}
                        data-testid={`toc-${item.block.id}`}
                        data-active={active ? "true" : "false"}
                        data-level={item.level}
                        onClick={(event) => {
                          event.preventDefault();
                          scrollToHeading(item.block.id);
                        }}
                      >
                        {item.block.title}
                      </a>
                    </li>
                  );
                })}
              </ol>
            )}
          </nav>
        </aside>

        <main
          id="reader-content"
          tabIndex={-1}
          aria-label={text.readerContentAria}
          className={cn(
            "min-w-0 rounded-lg border border-border bg-surface p-5 shadow-panel sm:p-7",
            isLongLesson(blocks) && "reader-long",
          )}
          data-testid="reader-content"
        >
          {failedParts.length > 0 && (
            <div
              className="mb-4 rounded-md border border-warning-border bg-warning-soft px-3 py-3 text-sm text-warning"
              role="alert"
              data-testid="failed-parts-banner"
            >
              <p className="font-semibold">{text.failedPartsTitle}</p>
              <p className="mt-0.5">{text.failedPartsHint}</p>
              <ul className="mt-2 list-disc space-y-1 pl-5">
                {failedParts.map((part) => (
                  <li key={`${part.part}-${part.block_id}`}>
                    <span className="font-semibold">{part.heading}</span>: {part.cause}
                  </li>
                ))}
              </ul>
              {retryError && (
                <p className="mt-2 text-danger" role="alert" data-testid="retry-error">{retryError}</p>
              )}
              <div className="mt-3">
                <Button
                  type="button"
                  onClick={() => void retryFailed()}
                  disabled={!onRetryRun || retrying}
                  data-testid="retry-failed-parts"
                >
                  {retrying ? text.retryStarting : text.retryFailedParts}
                </Button>
              </div>
            </div>
          )}
          <LessonBlocks
            blocks={blocks}
            placements={placements}
            virtualize={isLongLesson(blocks)}
            renderBlock={(block) => <BlockView block={block} ctx={context} />}
            renderScenes={(block) =>
              (placements.after[block.id] ?? []).map((scene) => (
                <SceneBlock
                  key={scene.id}
                  scene={scene}
                  lessonMarker={lessonText.aiMarker}
                  text={text}
                />
              ))
            }
          />
          {placements.end.map((scene) => (
            <SceneBlock
              key={scene.id}
              scene={scene}
              lessonMarker={lessonText.aiMarker}
              text={text}
            />
          ))}
        </main>
      </div>
    </div>
  );
}
