import { tokens } from "../../tokens";

export function visibleModelOptions(
  models: string[],
  query: string,
  selected: string,
  limit: number = tokens.ui.modelOptionLimit,
): string[] {
  if (models.length <= limit) return models;
  const needle = query.trim().toLowerCase();
  const matching = needle ? models.filter((model) => model.toLowerCase().includes(needle)) : models;
  const visible = matching.slice(0, limit);
  if (selected && !visible.includes(selected)) visible.unshift(selected);
  return visible;
}
