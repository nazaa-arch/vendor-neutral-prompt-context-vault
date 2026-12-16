export type EntryKind = "prompt" | "style-guide" | "memory";

export type ExportTargetId =
  | "agents-md"
  | "claude-md"
  | "cursor-rules"
  | "copilot-instructions"
  | "windsurf-rules"
  | "json-bundle";

export interface VaultManifest {
  schema_version: string;
  name: string;
  description: string;
  created_at: string;
}

export interface VaultEntry {
  id: string;
  kind: EntryKind;
  uri: string;
  title: string;
  content: string;
  tags: string[];
  scope: string[];
  agents: string[];
  priority: number;
  version: string;
  updated_at: string;
  path: string;
}

export interface SearchHit {
  entry: VaultEntry;
  score: number;
  snippet: string;
}

export interface ExportTargetSpec {
  id: ExportTargetId;
  filename: string;
  agentFamily: string;
  description: string;
}

export const ENTRY_KIND_FOLDERS: Record<EntryKind, string> = {
  prompt: "prompts",
  "style-guide": "style-guides",
  memory: "memory",
};
