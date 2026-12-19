import type { EntityCoreKind, RelationCoreKind } from "./types";

export const CORE_ENTITY_KINDS: readonly EntityCoreKind[] = [
  "item",
  "container",
  "actor",
  "data",
  "location",
  "event",
];

export const CORE_RELATION_KINDS: readonly RelationCoreKind[] = [
  "produces",
  "transforms",
  "contains",
  "flows_to",
  "uses",
  "depends_on",
  "configures",
];

// Mirrors profiles/coding.scenes.v1.json; this spike uses only the coding profile's recorded scenes.
export const ENTITY_KIND_PARENTS: Readonly<Record<string, EntityCoreKind>> = {
  file: "item",
  tool: "actor",
  process: "event",
  memory_region: "location",
  register: "data",
  device: "item",
  signal: "data",
  section: "container",
  symbol: "data",
};

export const RELATION_KIND_PARENTS: Readonly<Record<string, RelationCoreKind>> = {
  reads: "uses",
  writes: "flows_to",
  invokes: "uses",
  copies_to: "transforms",
  maps_to: "flows_to",
};

export function coreEntityKind(kind: string): EntityCoreKind {
  if ((CORE_ENTITY_KINDS as readonly string[]).includes(kind)) {
    return kind as EntityCoreKind;
  }
  return ENTITY_KIND_PARENTS[kind] ?? "item";
}

export function coreRelationKind(kind: string): RelationCoreKind {
  if ((CORE_RELATION_KINDS as readonly string[]).includes(kind)) {
    return kind as RelationCoreKind;
  }
  return RELATION_KIND_PARENTS[kind] ?? "uses";
}
