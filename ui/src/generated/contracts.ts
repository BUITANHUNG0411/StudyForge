/* Generated from contracts/api.v1.schema.json, contracts/blocks.v2.schema.json and contracts/scene.v2.schema.json by scripts/generate-types.mjs. Do not edit by hand. */

/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "BlocksBlock".
 */
export type BlocksBlock =
  | BlocksHeading
  | BlocksTheory
  | BlocksNote
  | BlocksCode
  | BlocksTerminal
  | BlocksTable
  | BlocksDiagram;
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "BlocksHeading".
 */
export type BlocksHeading = {
  id: string;
  type: "heading";
  provenance: "source" | "ai-inferred" | "ai-generated";
  title: string;
  level?: number;
  role?: never;
};
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "BlocksTheory".
 */
export type BlocksTheory = {
  id: string;
  type: "theory";
  provenance: "source" | "ai-inferred" | "ai-generated";
  title?: string;
  level?: number;
  text: string;
  role?: never;
};
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "BlocksNote".
 */
export type BlocksNote = {
  id: string;
  type: "note";
  provenance: "source" | "ai-inferred" | "ai-generated";
  title?: string;
  level?: number;
  text: string;
  role?: "summary";
};
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "BlocksCode".
 */
export type BlocksCode = {
  id: string;
  type: "code";
  provenance: "source" | "ai-inferred" | "ai-generated";
  title?: string;
  level?: number;
  lang: string;
  text: string;
  source_file: string;
  role?: never;
};
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "BlocksTerminal".
 */
export type BlocksTerminal = {
  id: string;
  type: "terminal";
  provenance: "source" | "ai-inferred" | "ai-generated";
  title?: string;
  level?: number;
  shell: string;
  input: string;
  output: string;
  output_state?: "known_empty" | "unknown";
  role?: never;
};
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "BlocksTable".
 */
export type BlocksTable = {
  id: string;
  type: "table";
  provenance: "source" | "ai-inferred" | "ai-generated";
  title?: string;
  level?: number;
  /**
   * @minItems 1
   */
  header: [string, ...string[]];
  /**
   * @minItems 1
   */
  rows: [string[], ...string[][]];
  role?: never;
};
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "BlocksDiagram".
 */
export type BlocksDiagram = {
  id: string;
  type: "diagram";
  provenance: "source" | "ai-inferred" | "ai-generated";
  title?: string;
  level?: number;
  kind: "embedded" | "reference";
  caption: string;
  asset_path?: string;
  role?: never;
};
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "SceneDocument".
 */
export type SceneDocument = SceneScene | ScenePlaceholder;
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "SceneAction".
 */
export type SceneAction = {
  action: "introduce" | "highlight" | "change" | "remove";
  target: string;
  label?: string;
  value?: string;
};
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiRun_mode".
 */
export type ApiRunMode = "summary" | "full";
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiTokens".
 */
export type ApiTokens = {
  input?: number | null;
  output?: number | null;
  reasoning?: number | null;
  cache_read?: number | null;
  cache_write?: number | null;
} | null;

export interface StudyForgeContracts {
  api?: ApiRoot;
  blocks?: BlocksDocument;
  scenes?: SceneDocument;
}
/**
 * Version 1 local HTTP API request, response and SSE event contracts.
 *
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiRoot".
 */
export interface ApiRoot {
  [k: string]: unknown;
}
/**
 * Version 2 lesson block document: ordered blocks with provenance and optional declarative scenes. The prompt contract is derived from this schema by pipeline.contracts.block_prompt().
 *
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "BlocksDocument".
 */
export interface BlocksDocument {
  schema_version: 2;
  blocks: BlocksBlock[];
  scenes?: SceneDocument[];
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "SceneScene".
 */
export interface SceneScene {
  schema_version: 2;
  id: string;
  caption: string;
  /**
   * @minItems 1
   */
  block_ids: [string, ...string[]];
  kind: "scene";
  /**
   * @minItems 1
   */
  entities: [SceneEntity, ...SceneEntity[]];
  relations: SceneRelation[];
  /**
   * @minItems 1
   */
  steps: [SceneStep, ...SceneStep[]];
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "SceneEntity".
 */
export interface SceneEntity {
  id: string;
  provenance: "source" | "ai-inferred" | "ai-generated";
  kind: string;
  label: string;
  value?: string;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "SceneRelation".
 */
export interface SceneRelation {
  id: string;
  kind: string;
  from: string;
  to: string;
  label?: string;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "SceneStep".
 */
export interface SceneStep {
  caption: string;
  /**
   * @minItems 1
   */
  actions: [SceneAction, ...SceneAction[]];
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ScenePlaceholder".
 */
export interface ScenePlaceholder {
  schema_version: 2;
  id: string;
  caption: string;
  block_ids: string[];
  provenance: "ai-generated";
  kind: "placeholder";
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiError".
 */
export interface ApiError {
  schema_version: 1;
  error: {
    code: string;
    message: string;
  };
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiHealth".
 */
export interface ApiHealth {
  schema_version: 1;
  status: "ok";
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiAdapter".
 */
export interface ApiAdapter {
  adapter: string;
  installed: boolean;
  version: string | null;
  logged_in: boolean | null;
  models: string[] | null;
  signed_in_providers: string[] | null;
  error: string | null;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiAdapters".
 */
export interface ApiAdapters {
  schema_version: 1;
  adapters: ApiAdapter[];
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiRun_request".
 */
export interface ApiRunRequest {
  schema_version: 1;
  path: string;
  adapter: string;
  model: string;
  mode?: ApiRunMode;
  parallel_parts?: 1 | 2;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiRun_mode_request".
 */
export interface ApiRunModeRequest {
  schema_version: 1;
  mode: ApiRunMode;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiShell_path_request".
 */
export interface ApiShellPathRequest {
  schema_version: 1;
  path: string;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiShell_path_response".
 */
export interface ApiShellPathResponse {
  schema_version: 1;
  path: string;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiPart_state".
 */
export interface ApiPartState {
  part: number;
  heading: string;
  level?: number;
  status: "pending" | "running" | "done" | "failed" | "cancelled";
  started_at?: number | null;
  elapsed_s?: number | null;
  attempt?: number;
  prompt_chars?: number;
  message?: string;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiFailed_part".
 */
export interface ApiFailedPart {
  part: number;
  heading: string;
  cause: string;
  block_id: string;
  attempts?: number;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiRun".
 */
export interface ApiRun {
  run_id: string;
  lesson: string;
  status: "queued" | "running" | "succeeded" | "succeeded_with_errors" | "failed" | "cancelled";
  adapter: string;
  model: string;
  mode: ApiRunMode;
  created_at: number;
  started_at: number | null;
  ended_at: number | null;
  error: string | null;
  warnings: string[];
  warning_entries?: ApiWarningEntry[];
  result_available: boolean;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiWarning_entry".
 */
export interface ApiWarningEntry {
  code: string;
  detail?: string;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiRun_response".
 */
export interface ApiRunResponse {
  schema_version: 1;
  run: ApiRun;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiRuns_response".
 */
export interface ApiRunsResponse {
  schema_version: 1;
  runs: ApiRun[];
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiRun_delete_response".
 */
export interface ApiRunDeleteResponse {
  schema_version: 1;
  run_id: string;
  deleted: true;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiRun_result".
 */
export interface ApiRunResult {
  schema_version: 1;
  run_id: string;
  mode: ApiRunMode;
  blocks: BlocksDocument;
  warnings: string[];
  warning_entries?: ApiWarningEntry[];
  failed_parts?: ApiFailedPart[];
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiOutput_states".
 */
export interface ApiOutputStates {
  known_empty: number;
  unknown: number;
}
/**
 * This interface was referenced by `StudyForgeContracts`'s JSON-Schema
 * via the `definition` "ApiEvent".
 */
export interface ApiEvent {
  schema_version: 1;
  run_id: string;
  seq: number;
  kind:
    | "queued"
    | "started"
    | "stage"
    | "master_prompt"
    | "review_round"
    | "step"
    | "progress"
    | "warning"
    | "done"
    | "error"
    | "cancelled";
  timestamp: number;
  stage?: string;
  text?: string;
  attempt?: number;
  step?: "read" | "prompt" | "generate" | "validate";
  status?: "running" | "done" | "failed" | "cancelled";
  started_at?: number | null;
  ended_at?: number | null;
  duration_s?: number | null;
  title?: string;
  heading_count?: number;
  image_count?: number;
  code_file_count?: number;
  prompt_version?: string;
  chars?: number;
  output_chars?: number;
  layers?: string[];
  profile?: string;
  profile_reason?: string;
  profile_reason_code?: string;
  mode?: ApiRunMode;
  summary_words?: number;
  source_words?: number;
  summary_fraction?: number;
  target_words_min?: number;
  target_words_max?: number;
  images_used?: number;
  images_dropped?: number;
  scenes_kept?: number;
  scenes_dropped?: number;
  phase?: string;
  request_sent?: boolean;
  tokens?: ApiTokens;
  tokens_reported?: boolean;
  block_count?: number;
  warnings?: string[];
  warning_entries?: ApiWarningEntry[];
  summaries_kept?: number;
  summaries_dropped?: number;
  output_states?: ApiOutputStates;
  message?: string;
  validation_errors?: string[];
  parts_total?: number;
  parts_done?: number;
  parts_running?: number;
  parts_failed?: number;
  parts?: ApiPartState[];
  failed_parts?: ApiFailedPart[];
}
