import type { SearchHit, VaultEntry } from "./types";

export function searchEntries(entries: VaultEntry[], query: string): SearchHit[] {
  const terms = query
    .trim()
    .toLowerCase()
    .split(/\s+/)
    .filter(Boolean);

  if (terms.length === 0) {
    return entries.map((entry) => ({
      entry,
      score: entry.priority,
      snippet: entry.content.replace(/\s+/g, " ").slice(0, 140),
    }));
  }

  const hits: SearchHit[] = [];
  for (const entry of entries) {
    let score = 0;
    const idLow = entry.id.toLowerCase();
    const titleLow = entry.title.toLowerCase();
    const tagsLow = entry.tags.join(" ").toLowerCase();
    const bodyLow = entry.content.toLowerCase();

    for (const term of terms) {
      if (idLow.includes(term)) score += 40;
      if (titleLow.includes(term)) score += 30;
      if (tagsLow.includes(term)) score += 25;
      if (bodyLow.includes(term)) score += 10;
    }

    if (score > 0) {
      hits.push({
        entry,
        score,
        snippet: entry.content.replace(/\s+/g, " ").slice(0, 140),
      });
    }
  }

  return hits.sort((a, b) => b.score - a.score || b.entry.priority - a.entry.priority);
}
