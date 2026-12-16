import { NextResponse } from "next/server";

import { EXPORT_TARGETS, renderExportBundle } from "@/lib/exporters";
import type { EntryKind, ExportTargetId } from "@/lib/types";
import {
  listVaultEntries,
  readManifest,
  resolveDefaultVaultPath,
  searchEntries,
} from "@/lib/vault";

const VALID_KINDS = new Set<EntryKind>(["prompt", "style-guide", "memory"]);

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const query = searchParams.get("q") ?? "";
  const rawKind = searchParams.get("kind");
  const tag = searchParams.get("tag") ?? undefined;
  const targetParam = (searchParams.get("target") ?? "agents-md") as ExportTargetId;

  const kind =
    rawKind && VALID_KINDS.has(rawKind as EntryKind)
      ? (rawKind as EntryKind)
      : undefined;

  const target: ExportTargetId =
    targetParam in EXPORT_TARGETS ? targetParam : "agents-md";

  const vaultRoot = await resolveDefaultVaultPath();
  const manifest = await readManifest(vaultRoot);
  const entries = await listVaultEntries(vaultRoot, { kind, tag });
  const hits = query ? searchEntries(entries, query) : entries.map((entry) => ({ entry, score: entry.priority, snippet: "" }));
  const exported = renderExportBundle(manifest, entries, target);

  return NextResponse.json({
    vaultRoot,
    manifest,
    entries: hits.map((hit) => hit.entry),
    target,
    exported,
  });
}
