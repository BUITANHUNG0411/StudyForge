import { Fragment, type ReactNode } from "react";
import type { HeadingItem } from "./model";
import { blockAnchorId, resolveLink } from "./model";

export const INLINE_CODE_ATOMIC_LIMIT = 28;
const SOFT_BREAK_AFTER = new Set([",", ";", "=", "+", "-", "×", "÷", "/", "·"]);
const MAX_CODE_SEGMENT = 24;

export interface InlineCodeChunk {
  text: string;
  breakBefore: { kind: "space"; text: string } | { kind: "soft" } | null;
}

export interface InlineCodeLayout {
  atomic: boolean;
  chunks: InlineCodeChunk[];
}

function splitLongCodeWord(word: string): string[] {
  const pieces: string[] = [];
  let current = "";
  for (const char of word) {
    current += char;
    if (SOFT_BREAK_AFTER.has(char) && current.length >= 4) {
      pieces.push(current);
      current = "";
    }
  }
  if (current) pieces.push(current);
  const bounded: string[] = [];
  for (const piece of pieces) {
    let remaining = piece;
    while (remaining.length > MAX_CODE_SEGMENT) {
      bounded.push(remaining.slice(0, MAX_CODE_SEGMENT));
      remaining = remaining.slice(MAX_CODE_SEGMENT);
    }
    if (remaining) bounded.push(remaining);
  }
  return bounded;
}

// Short spans stay atomic; longer ones may wrap only at spaces or safe code
// punctuation, never in the middle of a token.
export function layoutInlineCode(text: string): InlineCodeLayout {
  if (text.length <= INLINE_CODE_ATOMIC_LIMIT && !/[\r\n\t]/.test(text)) {
    return { atomic: true, chunks: [{ text, breakBefore: null }] };
  }
  const chunks: InlineCodeChunk[] = [];
  const tokens = text.match(/\s+|\S+/g) ?? [text];
  let pendingSpace: string | null = null;
  for (const token of tokens) {
    if (/^\s+$/.test(token)) {
      pendingSpace = token;
      continue;
    }
    const pieces = splitLongCodeWord(token);
    pieces.forEach((piece, index) => {
      const breakBefore: InlineCodeChunk["breakBefore"] =
        chunks.length === 0
          ? null
          : index === 0
            ? pendingSpace !== null
              ? { kind: "space", text: pendingSpace }
              : { kind: "soft" }
            : { kind: "soft" };
      chunks.push({ text: piece, breakBefore });
    });
    pendingSpace = null;
  }
  return { atomic: false, chunks: chunks.length > 0 ? chunks : [{ text: "", breakBefore: null }] };
}

function renderInlineCode(text: string, key: string): ReactNode {
  const layout = layoutInlineCode(text);
  if (layout.atomic) {
    return (
      <code key={key} className="reader-inline-code reader-inline-code-nowrap" data-inline-code="atomic">
        {text}
      </code>
    );
  }
  return (
    <code key={key} className="reader-inline-code reader-inline-code-wrap" data-inline-code="wrap">
      {layout.chunks.map((chunk, index) => (
        <Fragment key={index}>
          {chunk.breakBefore?.kind === "space" ? (
            chunk.breakBefore.text
          ) : chunk.breakBefore?.kind === "soft" ? (
            <wbr />
          ) : null}
          <span className="reader-inline-code-seg">{chunk.text}</span>
        </Fragment>
      ))}
    </code>
  );
}

export interface LinkActions {
  headings: HeadingItem[];
  onExternal: (url: string) => void;
  onAnchor: (headingId: string) => void;
}

function plainLink(label: ReactNode, target: string): ReactNode {
  return (
    <span className="reader-plain-link" data-plain-link="true">
      {label}
      {target ? <span className="text-muted-foreground"> ({target})</span> : null}
    </span>
  );
}

function renderLink(label: string, target: string, actions: LinkActions, key: string): ReactNode {
  const resolved = resolveLink(target, actions.headings);
  if (resolved.kind === "external") {
    return (
      <a
        key={key}
        href={resolved.url}
        className="font-medium text-primary underline underline-offset-2 hover:text-primary-hover"
        data-link-kind="external"
        rel="noopener noreferrer"
        onClick={(event) => {
          event.preventDefault();
          actions.onExternal(resolved.url);
        }}
      >
        {renderInline(label, actions, `${key}-label`)}
      </a>
    );
  }
  if (resolved.kind === "anchor") {
    return (
      <a
        key={key}
        href={`#${blockAnchorId(resolved.headingId)}`}
        className="font-medium text-primary underline underline-offset-2 hover:text-primary-hover"
        data-link-kind="anchor"
        data-target-heading={resolved.headingId}
        onClick={(event) => {
          event.preventDefault();
          actions.onAnchor(resolved.headingId);
        }}
      >
        {renderInline(label, actions, `${key}-label`)}
      </a>
    );
  }
  return (
    <span key={key} data-link-kind="plain">
      {plainLink(renderInline(label, actions, `${key}-label`), target)}
    </span>
  );
}

function findClosing(text: string, marker: string, from: number): number {
  return text.indexOf(marker, from);
}

export function renderInline(text: string, actions: LinkActions, keyPrefix = "md"): ReactNode[] {
  const nodes: ReactNode[] = [];
  let buffer = "";
  let index = 0;
  let counter = 0;
  const flush = () => {
    if (buffer) {
      nodes.push(buffer);
      buffer = "";
    }
  };
  const nextKey = () => `${keyPrefix}-${counter++}`;

  while (index < text.length) {
    const char = text[index];

    if (char === "`") {
      const end = findClosing(text, "`", index + 1);
      if (end > index + 1) {
        flush();
        nodes.push(renderInlineCode(text.slice(index + 1, end), nextKey()));
        index = end + 1;
        continue;
      }
    }

    if (text.startsWith("**", index) || text.startsWith("__", index)) {
      const marker = text.slice(index, index + 2);
      const end = findClosing(text, marker, index + 2);
      if (end > index + 2) {
        flush();
        nodes.push(
          <strong key={nextKey()}>
            {renderInline(text.slice(index + 2, end), actions, `${keyPrefix}-b${counter}`)}
          </strong>,
        );
        index = end + 2;
        continue;
      }
    }

    if (char === "*" || char === "_") {
      const end = findClosing(text, char, index + 1);
      if (end > index + 1) {
        flush();
        nodes.push(
          <em key={nextKey()}>
            {renderInline(text.slice(index + 1, end), actions, `${keyPrefix}-i${counter}`)}
          </em>,
        );
        index = end + 1;
        continue;
      }
    }

    if (char === "[") {
      const closeLabel = text.indexOf("](", index + 1);
      if (closeLabel > index + 1) {
        const closeTarget = text.indexOf(")", closeLabel + 2);
        if (closeTarget > closeLabel + 2) {
          flush();
          const label = text.slice(index + 1, closeLabel);
          const target = text.slice(closeLabel + 2, closeTarget);
          nodes.push(renderLink(label, target, actions, nextKey()));
          index = closeTarget + 1;
          continue;
        }
      }
    }

    buffer += char;
    index += 1;
  }
  flush();
  return nodes.length > 0 ? nodes : [text];
}

type ParsedLine =
  | { kind: "blank" }
  | { kind: "bullet"; text: string }
  | { kind: "number"; text: string }
  | { kind: "paragraph"; text: string };

function parseLine(line: string): ParsedLine {
  if (!line.trim()) return { kind: "blank" };
  const bullet = line.match(/^\s*[-*•]\s+(.*)$/);
  if (bullet) return { kind: "bullet", text: bullet[1] };
  const number = line.match(/^\s*\d+[.)]\s+(.*)$/);
  if (number) return { kind: "number", text: number[1] };
  return { kind: "paragraph", text: line.trim() };
}

export function SafeMarkdown({ text, actions }: { text: string; actions: LinkActions }) {
  const lines = String(text).replace(/\r\n?/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let paragraph: string[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;
  let key = 0;

  const flushParagraph = () => {
    if (paragraph.length === 0) return;
    const linesInParagraph = paragraph;
    blocks.push(
      <p key={`p-${key++}`} className="reader-paragraph">
        {linesInParagraph.map((line, index) => (
          <span key={index}>
            {index > 0 ? <br /> : null}
            {renderInline(line, actions, `p${key}-${index}`)}
          </span>
        ))}
      </p>,
    );
    paragraph = [];
  };
  const flushList = () => {
    if (!list) return;
    const current = list;
    list = null;
    const ListTag = current.ordered ? "ol" : "ul";
    blocks.push(
      <ListTag
        key={`list-${key++}`}
        className={current.ordered ? "reader-list list-decimal" : "reader-list list-disc"}
      >
        {current.items.map((item, index) => (
          <li key={index}>{renderInline(item, actions, `li${key}-${index}`)}</li>
        ))}
      </ListTag>,
    );
  };

  for (const line of lines) {
    const parsed = parseLine(line);
    if (parsed.kind === "blank") {
      flushParagraph();
      flushList();
      continue;
    }
    if (parsed.kind === "bullet" || parsed.kind === "number") {
      flushParagraph();
      const ordered = parsed.kind === "number";
      if (!list || list.ordered !== ordered) {
        flushList();
        list = { ordered, items: [] };
      }
      list.items.push(parsed.text);
      continue;
    }
    flushList();
    paragraph.push(parsed.text);
  }
  flushParagraph();
  flushList();

  return <div className="reader-markdown">{blocks}</div>;
}
