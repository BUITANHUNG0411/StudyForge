// Generate TypeScript contract types from contracts/*.schema.json. Do not hand-write contract types.
import { compile } from "json-schema-to-typescript";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "..", "..");
const contractsDir = path.join(repoRoot, "contracts");
const outFile = path.join(here, "..", "src", "generated", "contracts.ts");

const load = async (name) =>
  JSON.parse(await readFile(path.join(contractsDir, name), "utf8"));

const api = await load("api.v1.schema.json");
const blocks = await load("blocks.v2.schema.json");
const scene = await load("scene.v2.schema.json");

const defs = {};

function prefixName(prefix, key) {
  return prefix + key[0].toUpperCase() + key.slice(1);
}

function rewrite(node, prefix) {
  if (Array.isArray(node)) {
    node.forEach((item) => rewrite(item, prefix));
    return;
  }
  if (!node || typeof node !== "object") return;
  if (typeof node.$ref === "string") {
    if (node.$ref.startsWith("#/$defs/")) {
      const key = node.$ref.slice("#/$defs/".length);
      node.$ref = "#/$defs/" + prefixName(prefix, key);
    } else if (node.$ref.endsWith("blocks.v2.schema.json")) {
      node.$ref = "#/$defs/BlocksDocument";
    } else if (node.$ref === "scene.v2.schema.json") {
      node.$ref = "#/$defs/SceneDocument";
    }
  }
  for (const value of Object.values(node)) rewrite(value, prefix);
}

function addDefs(schema, prefix) {
  for (const [key, value] of Object.entries(schema.$defs ?? {})) {
    const clone = structuredClone(value);
    rewrite(clone, prefix);
    defs[prefixName(prefix, key)] = clone;
  }
}

function stripRoot(schema, prefix) {
  const clone = structuredClone(schema);
  delete clone.$id;
  delete clone.$schema;
  delete clone.$defs;
  rewrite(clone, prefix);
  return clone;
}

addDefs(api, "Api");
addDefs(blocks, "Blocks");
addDefs(scene, "Scene");
defs.ApiRoot = stripRoot(api, "Api");
defs.BlocksDocument = stripRoot(blocks, "Blocks");
defs.SceneDocument = stripRoot(scene, "Scene");

const root = {
  title: "StudyForgeContracts",
  type: "object",
  properties: {
    api: { $ref: "#/$defs/ApiRoot" },
    blocks: { $ref: "#/$defs/BlocksDocument" },
    scenes: { $ref: "#/$defs/SceneDocument" },
  },
  $defs: defs,
};

const output = await compile(root, "StudyForgeContracts", {
  bannerComment:
    "/* Generated from contracts/api.v1.schema.json, contracts/blocks.v2.schema.json and contracts/scene.v2.schema.json by scripts/generate-types.mjs. Do not edit by hand. */",
  additionalProperties: false,
  unreachableDefinitions: true,
  style: { printWidth: 100 },
});

await mkdir(path.dirname(outFile), { recursive: true });
await writeFile(outFile, output, "utf8");
console.log(`Wrote ${path.relative(repoRoot, outFile)} (${output.length} bytes)`);
