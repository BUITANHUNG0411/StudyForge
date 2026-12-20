import type {
  ApiRunResult,
  BlocksBlock,
  BlocksDiagram,
  BlocksDocument,
  BlocksHeading,
  BlocksTerminal,
  SceneDocument,
} from "../generated/contracts";

export type LessonLanguage = "vi" | "en";

export interface ReaderData {
  runId: string;
  lesson: string;
  result: ApiRunResult;
}

const VIETNAMESE =
  /[ăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]/gi;

export function detectLessonLanguage(document: BlocksDocument): LessonLanguage {
  const text = JSON.stringify({ blocks: document.blocks, scenes: document.scenes ?? [] });
  const matches = text.match(VIETNAMESE);
  return (matches?.length ?? 0) >= 5 ? "vi" : "en";
}

export interface HeadingItem {
  block: BlocksHeading;
  level: number;
  anchorId: string;
  slug: string;
}

export function blockAnchorId(id: string): string {
  return `reader-${id}`;
}

export function slugifyHeading(title: string): string {
  return String(title)
    .normalize("NFC")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s-]/gu, "")
    .trim()
    .replace(/\s+/g, "-")
    .replace(/-+/g, "-");
}

export function buildToc(blocks: BlocksBlock[]): HeadingItem[] {
  return blocks
    .filter((block): block is BlocksHeading => block.type === "heading")
    .map((block) => {
      const level = Math.min(6, Math.max(1, Number(block.level ?? 2)));
      return {
        block,
        level,
        anchorId: blockAnchorId(block.id),
        slug: slugifyHeading(block.title),
      };
    });
}

export type LinkTarget =
  | { kind: "external"; url: string }
  | { kind: "anchor"; headingId: string }
  | { kind: "plain" };

export function resolveLink(target: string, headings: HeadingItem[]): LinkTarget {
  const raw = String(target ?? "").trim();
  if (!raw || /[\u0000-\u001f\u007f]/.test(raw)) return { kind: "plain" };
  if (/^https?:\/\//i.test(raw)) {
    if (/\s/.test(raw)) return { kind: "plain" };
    try {
      const parsed = new URL(raw);
      if (parsed.protocol === "http:" || parsed.protocol === "https:") {
        return { kind: "external", url: parsed.href };
      }
    } catch {
      return { kind: "plain" };
    }
    return { kind: "plain" };
  }
  if (raw.startsWith("#")) {
    let fragment = raw.slice(1);
    try {
      fragment = decodeURIComponent(fragment);
    } catch {
      return { kind: "plain" };
    }
    const slug = fragment.toLowerCase();
    const match = headings.find((heading) => heading.slug === slug);
    if (match) return { kind: "anchor", headingId: match.block.id };
  }
  return { kind: "plain" };
}

export function isNonLinuxTerminal(block: BlocksTerminal): boolean {
  const shell = String(block.shell ?? "").toLowerCase();
  if (["powershell", "pwsh", "cmd", "bat", "batch"].includes(shell)) return true;
  return /(?:^|[\s"'])(?:[A-Za-z]:[\\/]|\/c\/)|%[A-Za-z_][A-Za-z0-9_]*%|\bMSYS2?\b|\b(?:powershell|pwsh|cmd(?:\.exe)?)\b/i
    .test(String(block.input ?? ""));
}

export type TerminalOutputKind = "output" | "known_empty" | "unknown";

export function terminalOutputKind(block: BlocksTerminal): TerminalOutputKind {
  if (typeof block.output === "string" && block.output.trim().length > 0) return "output";
  if (block.output_state === "known_empty") return "known_empty";
  return "unknown";
}

export function blockNeedsAiMarker(block: BlocksBlock): boolean {
  return block.provenance !== "source";
}

export const LONG_LESSON_BLOCKS = 60;

export function isLongLesson(blocks: BlocksBlock[]): boolean {
  return blocks.length >= LONG_LESSON_BLOCKS;
}

export function collectAssetPaths(blocks: BlocksBlock[]): string[] {
  const paths: string[] = [];
  for (const block of blocks) {
    if (block.type === "diagram" && block.kind === "embedded" && typeof block.asset_path === "string") {
      if (!paths.includes(block.asset_path)) paths.push(block.asset_path);
    }
  }
  return paths;
}

export interface ScenePlacements {
  after: Record<string, SceneDocument[]>;
  end: SceneDocument[];
}

export function placeScenes(blocks: BlocksBlock[], scenes: SceneDocument[]): ScenePlacements {
  const positions = new Map(blocks.map((block, index) => [block.id, index]));
  const after: Record<string, SceneDocument[]> = {};
  const end: SceneDocument[] = [];
  for (const scene of scenes) {
    const referenced = (scene.block_ids ?? []).filter((id) => positions.has(id));
    if (referenced.length === 0) {
      end.push(scene);
      continue;
    }
    const last = referenced.reduce((best, id) =>
      (positions.get(id) ?? -1) > (positions.get(best) ?? -1) ? id : best,
    );
    (after[last] ??= []).push(scene);
  }
  return { after, end };
}

export function diagramBlockAsEmbedded(block: BlocksDiagram): block is BlocksDiagram & { asset_path: string } {
  return block.kind === "embedded" && typeof block.asset_path === "string" && block.asset_path.length > 0;
}
