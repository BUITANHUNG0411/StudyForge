import { describe, expect, it } from "vitest";
import type { BlocksBlock } from "../../src/generated/contracts";
import { estimateBlockHeight, initialMountedIndices } from "../../src/reader/VirtualizedBlocks";

const blocks: BlocksBlock[] = Array.from({ length: 80 }, (_, index) => ({
  id: `h${index}`,
  type: index % 10 === 0 ? "heading" : "theory",
  provenance: "source",
  title: `Section ${index}`,
  level: 2,
  text: "Paragraph text ".repeat(20),
}) as BlocksBlock);

describe("reader virtualization", () => {
  it("keeps only a bounded initial window mounted for long lessons", () => {
    const estimates = blocks.map(estimateBlockHeight);
    const mounted = initialMountedIndices(estimates, true);
    expect(mounted.has(0)).toBe(true);
    expect(mounted.size).toBeGreaterThanOrEqual(3);
    expect(mounted.size).toBeLessThan(blocks.length);
    expect(initialMountedIndices(estimates, false).size).toBe(blocks.length);
  });

  it("estimates taller heights for code and tables than headings", () => {
    const heading = estimateBlockHeight(blocks[0]);
    const code = estimateBlockHeight({
      id: "c", type: "code", provenance: "source", lang: "c", source_file: "main.c",
      text: Array.from({ length: 20 }, () => "int x;").join("\n"),
    });
    const table = estimateBlockHeight({
      id: "t", type: "table", provenance: "source", header: ["a"],
      rows: Array.from({ length: 6 }, () => ["b"]) as [string[], ...string[][]],
    } as BlocksBlock);
    expect(code).toBeGreaterThan(heading);
    expect(table).toBeGreaterThan(heading);
  });
});
