import fs from "node:fs/promises";
import path from "node:path";

import { parseFrontmatter } from "./frontmatter";
export { searchEntries } from "./search";
import {
  ENTRY_KIND_FOLDERS,
  type EntryKind,
  type VaultEntry,
  type VaultManifest,
} from "./types";

const KINDS: EntryKind[] = ["prompt", "style-guide", "memory"];

function coerceList(value: unknown, fallback: string[]): string[] {
  if (Array.isArray(value)) {
    const cleaned = value.map((v) => String(v).trim()).filter(Boolean);
    return cleaned.length > 0 ? cleaned : [...fallback];
  }
  if (typeof value === "string" && value.trim()) {
    return [value.trim()];
  }
  return [...fallback];
}

export async function resolveDefaultVaultPath(): Promise<string> {
  if (process.env.CONTEXT_VAULT_PATH) {
    return path.resolve(process.env.CONTEXT_VAULT_PATH);
  }
  const cwd = process.cwd();
  try {
    await fs.access(path.join(cwd, "vault.json"));
    return cwd;
  } catch {
    return path.join(cwd, "vault-example");
  }
}

export async function readManifest(vaultRoot: string): Promise<VaultManifest> {
  const manifestPath = path.join(vaultRoot, "vault.json");
  try {
    const raw = await fs.readFile(manifestPath, "utf-8");
    const parsed = JSON.parse(raw) as Partial<VaultManifest>;
    return {
      schema_version: parsed.schema_version ?? "1.0",
      name: parsed.name ?? path.basename(vaultRoot),
      description:
        parsed.description ??
        "Vendor-neutral Git + MCP prompt, style-guide, and project memory vault.",
      created_at: parsed.created_at ?? "",
    };
  } catch {
    return {
      schema_version: "1.0",
      name: path.basename(vaultRoot),
      description: "Vendor-neutral Git + MCP prompt, style-guide, and project memory vault.",
      created_at: "",
    };
  }
}

export async function listVaultEntries(
  vaultRoot: string,
  options?: { kind?: EntryKind; tag?: string; agent?: string },
): Promise<VaultEntry[]> {
  const selectedKinds = options?.kind ? [options.kind] : KINDS;
  const tagFilter = options?.tag?.trim().toLowerCase();
  const agentFilter = options?.agent?.trim().toLowerCase();

  const entries: VaultEntry[] = [];

  for (const kind of selectedKinds) {
    const folder = ENTRY_KIND_FOLDERS[kind];
    const dirPath = path.join(vaultRoot, folder);
    let files: string[];
    try {
      files = await fs.readdir(dirPath);
    } catch {
      continue;
    }

    for (const file of files.sort()) {
      if (!file.endsWith(".md")) continue;
      const fullPath = path.join(dirPath, file);
      const raw = await fs.readFile(fullPath, "utf-8");
      const { metadata, body } = parseFrontmatter(raw);
      const id = String(metadata.id ?? file.replace(/\.md$/, ""));
      const tags = coerceList(metadata.tags, []);
      const scope = coerceList(metadata.scope, ["*"]);
      const agents = coerceList(metadata.agents, ["*"]);
      const priority =
        typeof metadata.priority === "number" ? metadata.priority : 50;

      if (tagFilter && !tags.some((t) => t.toLowerCase() === tagFilter)) {
        continue;
      }
      if (
        agentFilter &&
        agentFilter !== "*" &&
        !agents.some((a) => ["*", "all", agentFilter].includes(a.toLowerCase()))
      ) {
        continue;
      }

      entries.push({
        id,
        kind,
        uri: `vault://${kind}/${id}`,
        title: String(metadata.title ?? id),
        content: body.trim(),
        tags,
        scope,
        agents,
        priority,
        version: String(metadata.version ?? "1.0.0"),
        updated_at: String(metadata.updated_at ?? ""),
        path: `${folder}/${file}`,
      });
    }
  }

  return entries.sort(
    (a, b) =>
      b.priority - a.priority ||
      a.kind.localeCompare(b.kind) ||
      a.id.localeCompare(b.id),
  );
}
