"use client";

import { useMemo, useState } from "react";

import { EXPORT_TARGETS, renderExportBundle } from "@/lib/exporters";
import type {
  EntryKind,
  ExportTargetId,
  VaultEntry,
  VaultManifest,
} from "@/lib/types";
import { searchEntries } from "@/lib/search";

interface VaultExplorerProps {
  manifest: VaultManifest;
  initialEntries: VaultEntry[];
}

export function VaultExplorer({ manifest, initialEntries }: VaultExplorerProps) {
  const [query, setQuery] = useState("");
  const [kindFilter, setKindFilter] = useState<"all" | EntryKind>("all");
  const [exportTarget, setExportTarget] = useState<ExportTargetId>("agents-md");
  const [copied, setCopied] = useState(false);

  const filteredEntries = useMemo(() => {
    const byKind =
      kindFilter === "all"
        ? initialEntries
        : initialEntries.filter((entry) => entry.kind === kindFilter);
    return searchEntries(byKind, query).map((hit) => hit.entry);
  }, [initialEntries, kindFilter, query]);

  const renderedBundle = useMemo(
    () => renderExportBundle(manifest, filteredEntries, exportTarget),
    [manifest, filteredEntries, exportTarget],
  );

  async function handleCopy() {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      await navigator.clipboard.writeText(renderedBundle);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    }
  }

  return (
    <>
      <section aria-label="Vault filters" className="toolbar">
        <div className="field">
          <label htmlFor="vault-search">Search prompts, style guides, and memory</label>
          <input
            id="vault-search"
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="e.g. review, typescript, adr"
          />
        </div>

        <div className="field">
          <label htmlFor="vault-kind">Entry kind</label>
          <select
            id="vault-kind"
            value={kindFilter}
            onChange={(event) => setKindFilter(event.target.value as "all" | EntryKind)}
          >
            <option value="all">All kinds ({initialEntries.length})</option>
            <option value="style-guide">Style Guides</option>
            <option value="memory">Project Memory</option>
            <option value="prompt">Prompts</option>
          </select>
        </div>

        <div className="field">
          <label htmlFor="vault-export-target">Portable export format</label>
          <select
            id="vault-export-target"
            value={exportTarget}
            onChange={(event) => setExportTarget(event.target.value as ExportTargetId)}
          >
            {Object.values(EXPORT_TARGETS).map((spec) => (
              <option key={spec.id} value={spec.id}>
                {spec.filename} ({spec.id})
              </option>
            ))}
          </select>
        </div>
      </section>

      <div className="workspace-grid">
        <section aria-labelledby="entries-heading">
          <div className="panel-header">
            <h2 id="entries-heading">Vault Entries ({filteredEntries.length})</h2>
          </div>

          {filteredEntries.length === 0 ? (
            <div className="card">
              <p className="subtitle">No entries matched your filter.</p>
            </div>
          ) : (
            <ul className="entry-list">
              {filteredEntries.map((entry) => (
                <li key={entry.uri} className="card">
                  <div className="card-header">
                    <h3 className="card-title">{entry.title}</h3>
                    <span className="kind-pill">{entry.kind}</span>
                  </div>
                  <p className="meta-line">
                    <code>{entry.uri}</code> · priority {entry.priority} · tags:{" "}
                    {entry.tags.length > 0 ? entry.tags.join(", ") : "none"}
                  </p>
                  <pre className="code-block">{entry.content}</pre>
                </li>
              ))}
            </ul>
          )}
        </section>

        <aside aria-labelledby="export-heading" className="card">
          <div className="panel-header">
            <h2 id="export-heading">
              Export Preview: {EXPORT_TARGETS[exportTarget].filename}
            </h2>
            <button type="button" className="btn" onClick={handleCopy}>
              {copied ? "Copied" : "Copy bundle"}
            </button>
          </div>
          <p className="meta-line">{EXPORT_TARGETS[exportTarget].description}</p>
          <pre className="code-block">{renderedBundle}</pre>
        </aside>
      </div>
    </>
  );
}
