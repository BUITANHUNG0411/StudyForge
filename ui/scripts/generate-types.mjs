// Generate TypeScript contract types from contracts/*.schema.json. Do not hand-write contract types.
import { compile } from "json-schema-to-typescript";
import { mkdir, readdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, "..", "..");
const contractsDir = path.join(repoRoot, "contracts");
const profilesDir = path.join(repoRoot, "profiles");
const generatedDir = path.join(here, "..", "src", "generated");
const outFile = path.join(generatedDir, "contracts.ts");
const vocabularyOutFile = path.join(generatedDir, "vocabulary.ts");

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

await mkdir(generatedDir, { recursive: true });
await writeFile(outFile, output, "utf8");
console.log(`Wrote ${path.relative(repoRoot, outFile)} (${output.length} bytes)`);

const vocabulary = await load("scene-vocabulary.v1.schema.json");
const coreEntityKinds = vocabulary.$defs.core_entity.enum;
const coreRelationKinds = vocabulary.$defs.core_relation.enum;
const profileFiles = (await readdir(profilesDir))
  .filter((name) => /^[a-z][a-z0-9_]*\.scenes\.v1\.json$/.test(name))
  .sort();
const entityParents = new Map();
const relationParents = new Map();
const addMapping = (target, kind, parent, allowedParents, coreKinds, file) => {
  if (coreKinds.includes(kind)) {
    throw new Error(`${file}: profile kind ${kind} must not redefine a core kind`);
  }
  if (!allowedParents.includes(parent)) {
    throw new Error(`${file}: ${kind} maps to invalid core parent ${parent}`);
  }
  const existing = target.get(kind);
  if (existing && existing !== parent) {
    throw new Error(`${file}: conflicting parent mapping for ${kind}: ${existing} vs ${parent}`);
  }
  target.set(kind, parent);
};
for (const file of profileFiles) {
  const profile = JSON.parse(await readFile(path.join(profilesDir, file), "utf8"));
  if (profile.schema_version !== 1) throw new Error(`${file}: unsupported schema_version`);
  for (const [kind, parent] of Object.entries(profile.entity_kinds ?? {})) {
    addMapping(entityParents, kind, parent, coreEntityKinds, coreEntityKinds, file);
  }
  for (const [kind, parent] of Object.entries(profile.relation_kinds ?? {})) {
    addMapping(relationParents, kind, parent, coreRelationKinds, coreRelationKinds, file);
  }
}
const sortedEntries = (map) => [...map.entries()].sort(([a], [b]) => a.localeCompare(b));
const vocabularySource = `/* Generated from contracts/scene-vocabulary.v1.schema.json and profiles/*.scenes.v1.json by scripts/generate-types.mjs. Do not edit by hand. */

export const CORE_ENTITY_KINDS = ${JSON.stringify(coreEntityKinds)} as const;
export type CoreEntityKind = (typeof CORE_ENTITY_KINDS)[number];

export const CORE_RELATION_KINDS = ${JSON.stringify(coreRelationKinds)} as const;
export type CoreRelationKind = (typeof CORE_RELATION_KINDS)[number];

export const PROFILE_ENTITY_PARENTS: Record<string, CoreEntityKind> = {
${sortedEntries(entityParents)
  .map(([kind, parent]) => `  ${JSON.stringify(kind)}: ${JSON.stringify(parent)},`)
  .join("\n")}
};

export const PROFILE_RELATION_PARENTS: Record<string, CoreRelationKind> = {
${sortedEntries(relationParents)
  .map(([kind, parent]) => `  ${JSON.stringify(kind)}: ${JSON.stringify(parent)},`)
  .join("\n")}
};
`;
await writeFile(vocabularyOutFile, vocabularySource, "utf8");
console.log(`Wrote ${path.relative(repoRoot, vocabularyOutFile)} (${vocabularySource.length} bytes)`);
