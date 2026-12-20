import {
  CORE_ENTITY_KINDS,
  CORE_RELATION_KINDS,
  PROFILE_ENTITY_PARENTS,
  PROFILE_RELATION_PARENTS,
  type CoreEntityKind,
  type CoreRelationKind,
} from "../generated/vocabulary";

export { CORE_ENTITY_KINDS, CORE_RELATION_KINDS };
export type EntityCoreKind = CoreEntityKind;
export type RelationCoreKind = CoreRelationKind;

// Profile kinds inherit their declared core parent; the fallback only covers a
// known profile kind without a dedicated drawing component.
export function coreEntityKind(kind: string): EntityCoreKind {
  if ((CORE_ENTITY_KINDS as readonly string[]).includes(kind)) return kind as EntityCoreKind;
  return PROFILE_ENTITY_PARENTS[kind] ?? "item";
}

export function coreRelationKind(kind: string): RelationCoreKind {
  if ((CORE_RELATION_KINDS as readonly string[]).includes(kind)) return kind as RelationCoreKind;
  return PROFILE_RELATION_PARENTS[kind] ?? "uses";
}
