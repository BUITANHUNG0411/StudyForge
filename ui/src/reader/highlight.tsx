import type { ReactNode } from "react";

export type TokenType =
  | "plain"
  | "comment"
  | "string"
  | "number"
  | "keyword"
  | "function"
  | "operator";

export interface CodeToken {
  type: TokenType;
  value: string;
}

const KEYWORDS: Record<string, Set<string>> = {
  python: new Set([
    "and", "as", "assert", "async", "await", "break", "class", "continue",
    "def", "del", "elif", "else", "except", "finally", "for", "from", "global",
    "if", "import", "in", "is", "lambda", "nonlocal", "not", "or", "pass",
    "raise", "return", "try", "while", "with", "yield", "True", "False", "None",
  ]),
  bash: new Set([
    "if", "then", "else", "elif", "fi", "for", "while", "do", "done", "case",
    "esac", "function", "in", "export", "local", "return", "exit", "source",
  ]),
  c: new Set([
    "auto", "break", "case", "char", "const", "continue", "default", "do",
    "double", "else", "enum", "extern", "float", "for", "goto", "if", "inline",
    "int", "long", "register", "return", "short", "signed", "sizeof", "static",
    "struct", "switch", "typedef", "union", "unsigned", "void", "volatile",
    "while", "uint8_t", "uint16_t", "uint32_t", "size_t",
  ]),
  javascript: new Set([
    "async", "await", "break", "case", "catch", "class", "const", "continue",
    "default", "delete", "do", "else", "export", "extends", "false", "finally",
    "for", "from", "function", "if", "import", "in", "instanceof", "let", "new",
    "null", "of", "return", "static", "switch", "this", "throw", "true", "try",
    "typeof", "undefined", "var", "void", "while", "yield",
  ]),
  html: new Set(["DOCTYPE", "html"]),
  css: new Set(["important", "inherit", "initial", "unset", "none", "auto"]),
  json: new Set(["true", "false", "null"]),
};

const ALIASES: Record<string, string> = {
  py: "python",
  python3: "python",
  sh: "bash",
  shell: "bash",
  zsh: "bash",
  console: "bash",
  shellscript: "bash",
  cpp: "c",
  "c++": "c",
  h: "c",
  js: "javascript",
  jsx: "javascript",
  ts: "javascript",
  tsx: "javascript",
  typescript: "javascript",
  htm: "html",
  xml: "html",
  svg: "html",
  scss: "css",
  jsonc: "json",
};

function languageKey(lang: string): string {
  const key = String(lang ?? "").trim().toLowerCase();
  return ALIASES[key] ?? key;
}

function isCommentStart(lang: string, text: string, index: number): string | null {
  if (lang === "python" || lang === "bash") {
    if (text[index] === "#") return "\n";
  }
  if (lang === "c" || lang === "javascript" || lang === "css" || lang === "json") {
    if (text.startsWith("//", index)) return "\n";
    if (text.startsWith("/*", index)) return "*/";
  }
  if (lang === "html" && text.startsWith("<!--", index)) return "-->";
  return null;
}

export function tokenizeCode(text: string, lang: string): CodeToken[] {
  const key = languageKey(lang);
  const keywords = KEYWORDS[key] ?? new Set<string>();
  const tokens: CodeToken[] = [];
  let plain = "";
  let index = 0;
  const push = (type: TokenType, value: string) => {
    if (type === "plain") {
      plain += value;
      return;
    }
    if (plain) {
      tokens.push({ type: "plain", value: plain });
      plain = "";
    }
    tokens.push({ type, value });
  };

  while (index < text.length) {
    const commentEnd = isCommentStart(key, text, index);
    if (commentEnd) {
      const start = commentEnd === "\n" ? index : index + (text.startsWith("/*", index) ? 2 : 4);
      let end = text.indexOf(commentEnd, start);
      if (end === -1) end = text.length;
      else if (commentEnd !== "\n") end += commentEnd.length;
      push("comment", text.slice(index, end));
      index = end;
      continue;
    }
    const char = text[index];
    if (char === '"' || char === "'" || char === "`") {
      let end = index + 1;
      while (end < text.length) {
        if (text[end] === "\\") {
          end += 2;
          continue;
        }
        if (text[end] === char) {
          end += 1;
          break;
        }
        end += 1;
      }
      push("string", text.slice(index, end));
      index = end;
      continue;
    }
    const number = text.slice(index).match(/^(?:0[xX][0-9A-Fa-f]+|0[bB][01]+|\d+(?:\.\d+)?)/);
    if (number) {
      push("number", number[0]);
      index += number[0].length;
      continue;
    }
    if (/[A-Za-z_$@]/.test(char)) {
      const word = text.slice(index).match(/^[A-Za-z_$@][A-Za-z0-9_$-]*/)?.[0] ?? char;
      const nextNonSpace = text.slice(index + word.length).match(/^\s*\(/);
      if (keywords.has(word)) push("keyword", word);
      else if (nextNonSpace) push("function", word);
      else if (key === "html" && char === "<") push("plain", word);
      else push("plain", word);
      index += word.length;
      continue;
    }
    if (/[{}()[\];,.=+\-*/<>!&|:]/.test(char)) {
      if (key === "html" && (char === "<" || char === ">")) push("operator", char);
      else if ("{}()[]".includes(char)) push("plain", char);
      else push("operator", char);
      index += 1;
      continue;
    }
    plain += char;
    index += 1;
  }
  if (plain) tokens.push({ type: "plain", value: plain });
  if (tokens.length === 0) return [{ type: "plain", value: "" }];
  return tokens;
}

const TOKEN_CLASS: Record<TokenType, string> = {
  plain: "",
  comment: "text-muted-foreground italic",
  string: "text-success",
  number: "text-warning",
  keyword: "font-semibold text-primary",
  function: "text-danger",
  operator: "text-muted-foreground",
};

export function renderHighlightedCode(text: string, lang: string): ReactNode[] {
  return tokenizeCode(text, lang).map((token, index) =>
    token.type === "plain" ? (
      <span key={index}>{token.value}</span>
    ) : (
      <span key={index} className={TOKEN_CLASS[token.type]} data-token={token.type}>
        {token.value}
      </span>
    ),
  );
}
