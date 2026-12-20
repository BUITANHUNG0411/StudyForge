import { tokens } from "../../tokens";

export function modelProvider(model: string): string {
  return model.split("/", 1)[0] ?? "";
}

export function providerSignedIn(
  provider: string,
  signedInProviders: readonly string[] | null | undefined,
): boolean {
  if (!signedInProviders) return true;
  return signedInProviders.includes(provider);
}

export function modelSignedIn(
  model: string,
  signedInProviders: readonly string[] | null | undefined,
): boolean {
  return providerSignedIn(modelProvider(model), signedInProviders);
}

export function signedInModels(
  models: string[],
  signedInProviders: readonly string[] | null | undefined,
): string[] {
  if (!signedInProviders) return models;
  return models.filter((model) => modelSignedIn(model, signedInProviders));
}

export function pickerModelOptions(
  models: string[],
  signedInProviders: readonly string[] | null | undefined,
  showAll: boolean,
  selected: string,
): string[] {
  const base = showAll ? models : signedInModels(models, signedInProviders);
  if (selected && !base.includes(selected)) return [selected, ...base];
  return base;
}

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
