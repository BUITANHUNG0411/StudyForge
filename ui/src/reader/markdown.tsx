import type { ReactNode } from "react";
import type { HeadingItem } from "./model";
import { blockAnchorId, resolveLink } from "./model";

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
        nodes.push(<code key={nextKey()} className="reader-inline-code">{text.slice(index + 1, end)}</code>);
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
