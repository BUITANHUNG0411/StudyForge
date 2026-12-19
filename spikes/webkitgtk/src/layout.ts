import { tokens } from "./tokens";
import type {
  Entity,
  EntityCoreKind,
  Relation,
  RelationCoreKind,
  Scene,
  Step,
} from "./types";
import { coreEntityKind, coreRelationKind } from "./vocabulary";

export interface PlacedNode {
  entity: Entity;
  index: number;
  coreKind: EntityCoreKind;
  col: number;
  row: number;
  x: number;
  y: number;
  depth: number;
  lines: string[];
}

export interface PlacedEdge {
  relation: Relation;
  index: number;
  coreKind: RelationCoreKind;
  fromId: string;
  toId: string;
  path: string;
  arrowPoints: string;
  labelX: number;
  labelY: number;
}

export interface SceneLayout {
  width: number;
  height: number;
  nodes: PlacedNode[];
  edges: PlacedEdge[];
  byId: Record<string, PlacedNode>;
}

export function wrapLabel(text: string, maxChars = tokens.layout.labelChars): string[] {
  const words = text.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return [""];
  const lines: string[] = [];
  let current = "";
  for (const word of words) {
    if (!current) {
      current = word;
    } else if (`${current} ${word}`.length <= maxChars) {
      current = `${current} ${word}`;
    } else {
      lines.push(current);
      current = word;
    }
  }
  if (current) lines.push(current);
  return lines;
}

function formatPoint(x: number, y: number): string {
  return `${Math.round(x * 10) / 10} ${Math.round(y * 10) / 10}`;
}

function arrowPoints(
  tipX: number,
  tipY: number,
  dirX: number,
  dirY: number,
): string {
  const length = tokens.layout.arrowLength;
  const halfWidth = tokens.layout.arrowHalfWidth;
  const baseX = tipX - dirX * length;
  const baseY = tipY - dirY * length;
  const leftX = baseX - dirY * halfWidth;
  const leftY = baseY + dirX * halfWidth;
  const rightX = baseX + dirY * halfWidth;
  const rightY = baseY - dirX * halfWidth;
  return `${formatPoint(tipX, tipY)} ${formatPoint(leftX, leftY)} ${formatPoint(rightX, rightY)}`;
}

export function layoutScene(scene: Scene): SceneLayout {
  const { width, height, gridColumns, gridDx, gridDy, relationBend } = tokens.layout;
  const count = scene.entities.length;
  const cols = Math.min(gridColumns, Math.max(1, count));
  const raw = scene.entities.map((entity, index) => {
    const col = index % cols;
    const row = Math.floor(index / cols);
    return {
      entity,
      index,
      coreKind: coreEntityKind(entity.kind),
      col,
      row,
      rx: (col - row) * gridDx,
      ry: (col + row) * gridDy,
      depth: row * cols + col,
      lines: wrapLabel(entity.label),
    };
  });
  const minRx = raw.length > 0 ? Math.min(...raw.map((item) => item.rx)) : 0;
  const maxRx = raw.length > 0 ? Math.max(...raw.map((item) => item.rx)) : 0;
  const minRy = raw.length > 0 ? Math.min(...raw.map((item) => item.ry)) : 0;
  const maxRy = raw.length > 0 ? Math.max(...raw.map((item) => item.ry)) : 0;
  const offsetX = width / 2 - (minRx + maxRx) / 2;
  const offsetY = height / 2 - (minRy + maxRy) / 2 - 12;

  const nodes: PlacedNode[] = raw.map((item) => ({
    entity: item.entity,
    index: item.index,
    coreKind: item.coreKind,
    col: item.col,
    row: item.row,
    x: item.rx + offsetX,
    y: item.ry + offsetY,
    depth: item.depth,
    lines: item.lines,
  }));
  const byId: Record<string, PlacedNode> = Object.fromEntries(
    nodes.map((node) => [node.entity.id, node]),
  );

  const edges: PlacedEdge[] = [];
  scene.relations.forEach((relation, index) => {
    const from = byId[relation.from];
    const to = byId[relation.to];
    if (!from || !to) return;
    const dx = to.x - from.x;
    const dy = to.y - from.y;
    const distance = Math.hypot(dx, dy) || 1;
    const ux = dx / distance;
    const uy = dy / distance;
    const shorten = Math.min(58, distance * 0.34);
    const startX = from.x + ux * shorten;
    const startY = from.y + uy * shorten;
    const endX = to.x - ux * shorten;
    const endY = to.y - uy * shorten;
    const bend = (index % 2 === 0 ? 1 : -1) * relationBend;
    const controlX = (startX + endX) / 2 - uy * bend;
    const controlY = (startY + endY) / 2 + ux * bend;
    const tangentX = endX - controlX;
    const tangentY = endY - controlY;
    const tangentLength = Math.hypot(tangentX, tangentY) || 1;
    const dirX = tangentX / tangentLength;
    const dirY = tangentY / tangentLength;
    edges.push({
      relation,
      index,
      coreKind: coreRelationKind(relation.kind),
      fromId: relation.from,
      toId: relation.to,
      path: `M ${formatPoint(startX, startY)} Q ${formatPoint(controlX, controlY)} ${formatPoint(endX, endY)}`,
      arrowPoints: arrowPoints(endX, endY, dirX, dirY),
      labelX: (startX + 2 * controlX + endX) / 4,
      labelY: (startY + 2 * controlY + endY) / 4 - 4,
    });
  });

  return { width, height, nodes, edges, byId };
}

export interface StepState {
  active: Set<string>;
  labels: Map<string, string>;
  values: Map<string, string | undefined>;
  relationLabels: Map<string, string>;
  highlights: Set<string>;
}

export function stateAtStep(scene: Scene, stepIndex: number): StepState {
  const active = new Set<string>();
  const labels = new Map<string, string>();
  const values = new Map<string, string | undefined>();
  const relationLabels = new Map<string, string>();
  for (const entity of scene.entities) {
    labels.set(entity.id, entity.label);
    values.set(entity.id, entity.value);
  }
  for (const relation of scene.relations) {
    if (relation.label !== undefined) relationLabels.set(relation.id, relation.label);
  }
  const highlights = new Set<string>();
  const bounded = Math.max(0, Math.min(scene.steps.length - 1, stepIndex));
  const byId = new Map<string, Entity>();
  for (const entity of scene.entities) byId.set(entity.id, entity);
  const relationIds = new Set(scene.relations.map((relation) => relation.id));
  for (let index = 0; index <= bounded; index += 1) {
    const step: Step | undefined = scene.steps[index];
    if (!step) continue;
    for (const action of step.actions) {
      if (action.action === "introduce") {
        active.add(action.target);
      } else if (action.action === "remove") {
        active.delete(action.target);
      } else if (action.action === "highlight") {
        if (index === bounded) highlights.add(action.target);
      } else if (action.action === "change") {
        if (relationIds.has(action.target)) {
          if (action.label !== undefined) relationLabels.set(action.target, action.label);
        } else if (byId.has(action.target)) {
          if (action.label !== undefined) labels.set(action.target, action.label);
          if (action.value !== undefined) values.set(action.target, action.value);
        }
      }
    }
  }
  return { active, labels, values, relationLabels, highlights };
}
