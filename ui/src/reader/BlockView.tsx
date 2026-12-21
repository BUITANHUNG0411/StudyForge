import { useEffect, useRef, useState, type ReactNode } from "react";
import { ImageOff, Images, Terminal as TerminalIcon } from "lucide-react";
import type {
  ApiFailedPart,
  BlocksBlock,
  BlocksCode,
  BlocksDiagram,
  BlocksHeading,
  BlocksNote,
  BlocksTable,
  BlocksTerminal,
  BlocksTheory,
} from "../generated/contracts";
import type { UiStrings } from "../strings";
import { Badge } from "../components/ui/badge";
import { cn } from "../lib/utils";
import { renderHighlightedCode } from "./highlight";
import { renderInline, SafeMarkdown, type LinkActions } from "./markdown";
import {
  blockAnchorId,
  blockNeedsAiMarker,
  diagramBlockAsEmbedded,
  isNonLinuxTerminal,
  terminalOutputKind,
  type HeadingItem,
} from "./model";

export interface ReaderBlockContext {
  text: UiStrings;
  lessonText: UiStrings;
  headings: HeadingItem[];
  assetUrls: Record<string, string>;
  assetErrors: Record<string, boolean>;
  onAssetRequest: (assetPath: string) => void;
  onAssetRelease: (assetPath: string) => void;
  onAssetError: (assetPath: string) => void;
  onExternal: (url: string) => void;
  onAnchor: (headingId: string) => void;
  failedParts?: Record<string, ApiFailedPart>;
}

export function AiMarker({ text, className }: { text: string; className?: string }) {
  return (
    <span
      data-testid="ai-marker"
      className={cn(
        "ai-marker inline-flex items-center rounded-pill border border-warning-border bg-warning-soft px-2 py-0.5 text-[11px] font-semibold text-warning",
        className,
      )}
    >
      {text}
    </span>
  );
}

function linkActions(ctx: ReaderBlockContext): LinkActions {
  return { headings: ctx.headings, onExternal: ctx.onExternal, onAnchor: ctx.onAnchor };
}

function BlockFrame({
  block,
  ctx,
  className,
  children,
  marker = blockNeedsAiMarker(block) && block.type !== "terminal",
  testId,
}: {
  block: BlocksBlock;
  ctx: ReaderBlockContext;
  className?: string;
  children: ReactNode;
  marker?: boolean;
  testId?: string;
}) {
  const title = typeof block.title === "string" && block.provenance !== "source" ? block.title : null;
  return (
    <article
      id={blockAnchorId(block.id)}
      className={cn("reader-block", className)}
      data-block-id={block.id}
      data-block-type={block.type}
      data-provenance={block.provenance}
      data-role={block.type === "note" && block.role === "summary" ? "summary" : undefined}
      data-testid={testId}
    >
      {(marker || title) && (
        <header className="mb-2 flex flex-wrap items-center justify-between gap-2">
          {title ? <h3 className="text-sm font-bold">{title}</h3> : <span />}
          {marker ? <AiMarker text={ctx.lessonText.aiMarker} /> : null}
        </header>
      )}
      {children}
    </article>
  );
}

function HeadingBlock({ block, lessonMarker }: { block: BlocksHeading; lessonMarker: string }) {
  const level = Math.min(6, Math.max(1, Number(block.level ?? 2)));
  const Tag = `h${level}` as "h1" | "h2" | "h3" | "h4" | "h5" | "h6";
  const classes: Record<number, string> = {
    1: "mt-8 mb-3 text-2xl font-bold tracking-tight first:mt-0",
    2: "mt-7 mb-3 border-b border-border pb-1 text-xl font-bold tracking-tight",
    3: "mt-5 mb-2 text-lg font-bold",
    4: "mt-4 mb-2 text-base font-bold",
    5: "mt-3 mb-1 text-sm font-bold uppercase tracking-wide",
    6: "mt-3 mb-1 text-sm font-semibold text-muted-foreground",
  };
  return (
    <Tag
      id={blockAnchorId(block.id)}
      className={cn("reader-heading scroll-mt-4", classes[level])}
      data-reader-heading="true"
      data-heading-id={block.id}
      data-heading-level={level}
      data-block-id={block.id}
      data-block-type="heading"
      data-provenance={block.provenance}
    >
      {block.title}
      {block.provenance !== "source" ? (
        <AiMarker text={lessonMarker} className="ml-2 align-middle" />
      ) : null}
    </Tag>
  );
}

function TheoryBlock({ block, ctx }: { block: BlocksTheory; ctx: ReaderBlockContext }) {
  return (
    <BlockFrame block={block} ctx={ctx} className="reader-theory">
      <SafeMarkdown text={block.text} actions={linkActions(ctx)} />
    </BlockFrame>
  );
}

function NoteBlock({ block, ctx }: { block: BlocksNote; ctx: ReaderBlockContext }) {
  const failed = ctx.failedParts?.[block.id];
  if (failed) {
    return (
      <BlockFrame
        block={block}
        ctx={ctx}
        className="reader-placeholder border-l-4 border-l-danger-border bg-danger-soft/40 px-4 py-3"
        testId="failed-part-placeholder"
      >
        <div className="mb-2">
          <Badge variant="warning" data-testid="failed-placeholder-label">
            {ctx.text.failedPlaceholderLabel}
          </Badge>
        </div>
        <p className="text-sm" data-testid="failed-placeholder-cause">
          {block.text}
        </p>
      </BlockFrame>
    );
  }
  if (block.role === "summary") {
    return (
      <BlockFrame
        block={block}
        ctx={ctx}
        className="reader-summary border-l-4 border-l-warning-border bg-warning-soft/40 px-4 py-3"
        marker={false}
      >
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <Badge variant="warning" data-testid="summary-label">
            {ctx.text.quickSummary}
          </Badge>
          <AiMarker text={ctx.lessonText.aiMarker} />
        </div>
        <SafeMarkdown text={block.text} actions={linkActions(ctx)} />
      </BlockFrame>
    );
  }
  return (
    <BlockFrame block={block} ctx={ctx} className="reader-note border-l-4 border-l-primary bg-primary-soft/30 px-4 py-3">
      <SafeMarkdown text={block.text} actions={linkActions(ctx)} />
    </BlockFrame>
  );
}

function CodeBlock({ block, ctx }: { block: BlocksCode; ctx: ReaderBlockContext }) {
  return (
    <BlockFrame block={block} ctx={ctx} className="reader-code">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <Badge variant="primary" data-testid="code-language">
          {block.lang}
        </Badge>
        <span className="font-mono text-xs text-muted-foreground">{block.source_file}</span>
      </div>
      <pre className="reader-code-pre overflow-x-auto rounded-md border border-border bg-surface-muted p-3 font-mono text-sm">
        <code>{renderHighlightedCode(block.text, block.lang)}</code>
      </pre>
    </BlockFrame>
  );
}

function TerminalBlock({ block, ctx }: { block: BlocksTerminal; ctx: ReaderBlockContext }) {
  const outputKind = terminalOutputKind(block);
  const nonLinux = isNonLinuxTerminal(block);
  const outputIsAi = block.provenance !== "source";
  return (
    <BlockFrame block={block} ctx={ctx} className="reader-terminal" marker={false}>
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <Badge variant="default">
          <TerminalIcon className="h-3 w-3" aria-hidden="true" />
          {block.shell}
        </Badge>
        {nonLinux ? (
          <Badge variant="warning" data-testid="needs-verification">
            {ctx.text.needsVerification}
          </Badge>
        ) : null}
      </div>
      <div className="reader-terminal-part">
        <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          {ctx.text.terminalInputLabel}
        </p>
        <pre className="reader-terminal-input overflow-x-auto rounded-md border border-border bg-surface-muted p-3 font-mono text-sm">
          <code data-testid="terminal-input">{block.input}</code>
        </pre>
      </div>
      <div className="reader-terminal-part mt-3">
        {outputKind === "output" ? (
          <>
            <p className="mb-1 flex flex-wrap items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              {outputIsAi ? (
                <>
                  <span>{ctx.text.terminalIllustrativePrefix}</span>
                  <AiMarker text={ctx.lessonText.aiMarker} />
                </>
              ) : (
                <span>{ctx.text.terminalOutputLabel}</span>
              )}
            </p>
            <pre className="reader-terminal-output overflow-x-auto rounded-md border border-border bg-surface-muted p-3 font-mono text-sm">
              <code data-testid="terminal-output">{block.output}</code>
            </pre>
          </>
        ) : outputKind === "known_empty" ? (
          <p className="text-sm italic text-muted-foreground" data-testid="terminal-no-output">
            {ctx.text.noOutput}
          </p>
        ) : (
          <p className="text-sm italic text-muted-foreground" data-testid="terminal-unknown-output">
            {ctx.text.runCommandToSeeOutput}
          </p>
        )}
      </div>
    </BlockFrame>
  );
}

function TableBlock({ block, ctx }: { block: BlocksTable; ctx: ReaderBlockContext }) {
  const actions = linkActions(ctx);
  return (
    <BlockFrame block={block} ctx={ctx} className="reader-table">
      <div className="overflow-x-auto rounded-md border border-border">
        <table className="w-full border-collapse text-sm">
          <thead className="bg-surface-muted">
            <tr>
              {block.header.map((cell, index) => (
                <th key={index} scope="col" className="border-b border-border px-3 py-2 text-left font-semibold">
                  {renderInline(cell, actions, `th${index}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {block.rows.map((row, rowIndex) => (
              <tr key={rowIndex} className="border-b border-border last:border-b-0">
                {row.map((cell, cellIndex) => (
                  <td key={cellIndex} className="px-3 py-2 align-top">
                    {renderInline(cell, actions, `td${rowIndex}-${cellIndex}`)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </BlockFrame>
  );
}

function DiagramBlock({ block, ctx }: { block: BlocksDiagram; ctx: ReaderBlockContext }) {
  const embedded = diagramBlockAsEmbedded(block);
  const assetPath = embedded ? block.asset_path : null;
  const assetUrl = assetPath ? ctx.assetUrls[assetPath] : undefined;
  const assetFailed = assetPath ? Boolean(ctx.assetErrors[assetPath]) : false;
  const figureRef = useRef<HTMLElement>(null);
  const [visible, setVisible] = useState(() => typeof IntersectionObserver === "undefined");
  const onAssetRequest = ctx.onAssetRequest;
  const onAssetRelease = ctx.onAssetRelease;

  useEffect(() => {
    const node = figureRef.current;
    if (!node) return;
    if (typeof IntersectionObserver === "undefined") {
      setVisible(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        setVisible(entries.some((entry) => entry.isIntersecting));
      },
      { rootMargin: "600px" },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!visible || !assetPath || assetFailed) return;
    onAssetRequest(assetPath);
    return () => {
      onAssetRelease(assetPath);
    };
  }, [assetPath, assetFailed, onAssetRelease, onAssetRequest, visible]);

  return (
    <BlockFrame block={block} ctx={ctx} className="reader-diagram">
      <figure ref={figureRef} className="m-0">
        {embedded && !assetFailed ? (
          visible && assetUrl ? (
            <img
              src={assetUrl}
              alt={block.caption}
              loading="lazy"
              className="mx-auto max-h-96 max-w-full rounded-md border border-border bg-surface-muted object-contain p-2"
              data-testid="embedded-diagram"
              data-asset-path={block.asset_path}
              onError={() => {
                if (assetPath) ctx.onAssetError(assetPath);
              }}
            />
          ) : (
            <div
              className="flex min-h-24 items-center justify-center rounded-md border border-border bg-surface-muted p-4 text-sm text-muted-foreground"
              data-testid="diagram-loading"
            >
              {block.caption}
            </div>
          )
        ) : (
          <div
            className="flex flex-col items-center justify-center gap-2 rounded-md border border-dashed border-border bg-surface-muted p-6 text-center"
            data-testid="reference-diagram"
          >
            <ImageOff className="h-6 w-6 text-muted-foreground" aria-hidden="true" />
            <p className="text-sm text-muted-foreground">
              {embedded ? ctx.text.imageUnavailable : block.caption}
            </p>
          </div>
        )}
        {embedded ? (
          <figcaption className="mt-2 flex items-center justify-center gap-2 text-center text-sm text-muted-foreground">
            <Images className="h-3.5 w-3.5" aria-hidden="true" />
            {block.caption}
          </figcaption>
        ) : null}
      </figure>
    </BlockFrame>
  );
}

export function BlockView({ block, ctx }: { block: BlocksBlock; ctx: ReaderBlockContext }) {
  switch (block.type) {
    case "heading":
      return <HeadingBlock block={block} lessonMarker={ctx.lessonText.aiMarker} />;
    case "theory":
      return <TheoryBlock block={block} ctx={ctx} />;
    case "note":
      return <NoteBlock block={block} ctx={ctx} />;
    case "code":
      return <CodeBlock block={block} ctx={ctx} />;
    case "terminal":
      return <TerminalBlock block={block} ctx={ctx} />;
    case "table":
      return <TableBlock block={block} ctx={ctx} />;
    case "diagram":
      return <DiagramBlock block={block} ctx={ctx} />;
    default:
      return null;
  }
}
