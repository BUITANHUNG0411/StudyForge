/* Generated from contracts/scene-vocabulary.v1.schema.json and profiles/*.scenes.v1.json by scripts/generate-types.mjs. Do not edit by hand. */

export const CORE_ENTITY_KINDS = ["item","container","actor","data","location","event"] as const;
export type CoreEntityKind = (typeof CORE_ENTITY_KINDS)[number];

export const CORE_RELATION_KINDS = ["produces","transforms","contains","flows_to","uses","depends_on","configures"] as const;
export type CoreRelationKind = (typeof CORE_RELATION_KINDS)[number];

export const PROFILE_ENTITY_PARENTS: Record<string, CoreEntityKind> = {
  "device": "item",
  "file": "item",
  "memory_region": "location",
  "process": "event",
  "register": "data",
  "section": "container",
  "signal": "data",
  "symbol": "data",
  "tool": "actor",
};

export const PROFILE_RELATION_PARENTS: Record<string, CoreRelationKind> = {
  "copies_to": "transforms",
  "invokes": "uses",
  "maps_to": "flows_to",
  "reads": "uses",
  "writes": "flows_to",
};
