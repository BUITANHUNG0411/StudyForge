import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { BlocksBlock } from "../generated/contracts";
import { blockAnchorId, type ScenePlacements } from "./model";

const OVERSCAN_PX = 800;
const INITIAL_VIEW_PX = 1400;
const MAX_INITIAL_MOUNTED = 24;

export function estimateBlockHeight(block: BlocksBlock): number {
  const textLength = (value: string | undefined) => (value ?? "").length;
  const lines = (value: string | undefined) => Math.max(1, Math.ceil(textLength(value) / 90));
  const preLines = (value: string | undefined) => Math.max(1, (value ?? "").split("\n").length);
  // Estimates are deliberately slightly loose; measured heights replace them on scroll.
  const scale = (value: number) => Math.max(24, Math.round(value * 0.8));
  switch (block.type) {
    case "heading":
      return scale(block.level === 1 ? 52 : block.level === 2 ? 44 : 36);
    case "theory":
    case "note":
      return scale(34 + lines(block.text) * 25 + (block.role === "summary" ? 44 : 0));
    case "code":
      return scale(92 + preLines(block.text) * 21);
    case "terminal":
      return scale(130 + (preLines(block.input) + preLines(block.output)) * 21);
    case "table":
      return scale(56 + (block.rows.length + 1) * 37);
    case "diagram":
      return scale(block.kind === "embedded" ? 340 : 130);
    default:
      return 80;
  }
}

export function estimateSceneHeight(kind: string): number {
  return kind === "scene" ? 610 : 170;
}

export function initialMountedIndices(estimates: number[], virtualize: boolean): Set<number> {
  const all = new Set<number>(estimates.map((_, index) => index));
  if (!virtualize) return all;
  const mounted = new Set<number>();
  let total = 0;
  for (let index = 0; index < estimates.length; index += 1) {
    mounted.add(index);
    total += Math.max(24, estimates[index]);
    if (total >= INITIAL_VIEW_PX && mounted.size >= 3) break;
    if (mounted.size >= MAX_INITIAL_MOUNTED) break;
  }
  return mounted;
}

interface LessonBlocksProps {
  blocks: BlocksBlock[];
  placements: ScenePlacements;
  virtualize: boolean;
  renderBlock: (block: BlocksBlock) => ReactNode;
  renderScenes: (block: BlocksBlock) => ReactNode;
}

export function LessonBlocks({
  blocks,
  placements,
  virtualize,
  renderBlock,
  renderScenes,
}: LessonBlocksProps) {
  const estimates = useMemo(
    () =>
      blocks.map(
        (block) =>
          estimateBlockHeight(block) +
          (placements.after[block.id] ?? []).reduce((sum, scene) => sum + estimateSceneHeight(scene.kind), 0),
      ),
    [blocks, placements],
  );
  const [mounted, setMounted] = useState<Set<number>>(() => initialMountedIndices(estimates, virtualize));
  const heights = useRef(new Map<number, number>());
  const refs = useRef(new Map<number, HTMLDivElement>());

  useEffect(() => {
    heights.current.clear();
    setMounted(initialMountedIndices(estimates, virtualize));
  }, [estimates, virtualize]);

  useEffect(() => {
    if (!virtualize) return;
    if (typeof IntersectionObserver === "undefined") {
      setMounted(new Set(blocks.map((_, index) => index)));
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        setMounted((previous) => {
          let next: Set<number> | null = null;
          for (const entry of entries) {
            const index = Number((entry.target as HTMLElement).dataset.blockIndex);
            if (!Number.isInteger(index)) continue;
            if (entry.isIntersecting) {
              if (!previous.has(index) && !(next && next.has(index))) {
                next = next ?? new Set(previous);
                next.add(index);
              }
            } else if (previous.has(index) || (next && next.has(index))) {
              if (entry.boundingClientRect.height > 0) {
                heights.current.set(index, entry.boundingClientRect.height);
              }
              next = next ?? new Set(previous);
              next.delete(index);
            }
          }
          return next ?? previous;
        });
      },
      { rootMargin: `${OVERSCAN_PX}px 0px` },
    );
    for (const element of refs.current.values()) observer.observe(element);
    return () => observer.disconnect();
  }, [virtualize, blocks]);

  return (
    <>
      {blocks.map((block, index) => {
        const isMounted = mounted.has(index);
        const estimated = Math.max(24, heights.current.get(index) ?? estimates[index] ?? 100);
        return (
          <div
            key={block.id}
            ref={(element) => {
              if (element) refs.current.set(index, element);
              else refs.current.delete(index);
            }}
            data-block-index={index}
            style={isMounted ? undefined : { height: `${Math.round(estimated)}px` }}
          >
            {isMounted ? (
              <>
                {renderBlock(block)}
                {renderScenes(block)}
              </>
            ) : (
              <div
                id={blockAnchorId(block.id)}
                data-block-id={block.id}
                data-block-placeholder="true"
                aria-hidden="true"
                className="reader-block reader-block-placeholder"
              />
            )}
          </div>
        );
      })}
    </>
  );
}
