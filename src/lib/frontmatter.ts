export type FrontmatterValue = string | number | boolean | string[] | null;

export interface ParsedMarkdown {
  metadata: Record<string, FrontmatterValue>;
  body: string;
}

function stripQuotes(value: string): string {
  const trimmed = value.trim();
  if (
    trimmed.length >= 2 &&
    ((trimmed.startsWith('"') && trimmed.endsWith('"')) ||
      (trimmed.startsWith("'") && trimmed.endsWith("'")))
  ) {
    const inner = trimmed.slice(1, -1);
    return trimmed[0] === '"'
      ? inner.replace(/\\"/g, '"').replace(/\\\\/g, "\\")
      : inner.replace(/''/g, "'");
  }
  return trimmed;
}

function splitCsvRespectingQuotes(input: string): string[] {
  const items: string[] = [];
  let current = "";
  let quoteChar: string | null = null;
  let escaped = false;

  for (const ch of input) {
    if (escaped) {
      current += ch;
      escaped = false;
      continue;
    }
    if (ch === "\\" && quoteChar === '"') {
      current += ch;
      escaped = true;
      continue;
    }
    if (ch === '"' || ch === "'") {
      if (quoteChar === null) {
        quoteChar = ch;
      } else if (quoteChar === ch) {
        quoteChar = null;
      }
      current += ch;
      continue;
    }
    if (ch === "," && quoteChar === null) {
      if (current.trim()) items.push(current.trim());
      current = "";
      continue;
    }
    current += ch;
  }

  if (current.trim()) {
    items.push(current.trim());
  }
  return items;
}

function parseScalar(raw: string): FrontmatterValue {
  const stripped = raw.trim();
  if (!stripped) return "";
  if (stripped.startsWith("[") && stripped.endsWith("]")) {
    const inner = stripped.slice(1, -1).trim();
    if (!inner) return [];
    return splitCsvRespectingQuotes(inner).map(stripQuotes);
  }
  if (
    (stripped.startsWith('"') && stripped.endsWith('"')) ||
    (stripped.startsWith("'") && stripped.endsWith("'"))
  ) {
    return stripQuotes(stripped);
  }
  const lowered = stripped.toLowerCase();
  if (lowered === "true") return true;
  if (lowered === "false") return false;
  if (lowered === "null" || lowered === "~") return null;
  if (/^-?\d+$/.test(stripped)) {
    return Number.parseInt(stripped, 10);
  }
  return stripped;
}

export function parseFrontmatter(rawText: string): ParsedMarkdown {
  const normalized = rawText.replace(/\r\n/g, "\n");
  if (!normalized.startsWith("---\n")) {
    return { metadata: {}, body: normalized };
  }

  const lines = normalized.split("\n");
  let endIndex = -1;
  for (let i = 1; i < lines.length; i += 1) {
    if (lines[i].trim() === "---") {
      endIndex = i;
      break;
    }
  }

  if (endIndex === -1) {
    return { metadata: {}, body: normalized };
  }

  const metaLines = lines.slice(1, endIndex);
  const body = lines.slice(endIndex + 1).join("\n").replace(/^\n+/, "");
  const metadata: Record<string, FrontmatterValue> = {};
  let currentListKey: string | null = null;

  for (const line of metaLines) {
    if (!line.trim() || line.trimStart().startsWith("#")) continue;

    if (line.trimStart().startsWith("- ") && currentListKey) {
      const item = stripQuotes(line.trimStart().slice(2));
      const existing = metadata[currentListKey];
      if (Array.isArray(existing)) {
        existing.push(item);
      } else {
        metadata[currentListKey] = [item];
      }
      continue;
    }

    currentListKey = null;
    const colonIdx = line.indexOf(":");
    if (colonIdx === -1) continue;

    const key = line.slice(0, colonIdx).trim();
    if (!key) continue;
    const valRaw = line.slice(colonIdx + 1).trim();

    if (!valRaw) {
      metadata[key] = [];
      currentListKey = key;
    } else {
      metadata[key] = parseScalar(valRaw);
    }
  }

  return { metadata, body };
}

function formatScalar(value: Exclude<FrontmatterValue, string[] | null>): string {
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "number") return String(value);
  const text = String(value);
  const needsQuotes =
    !text ||
    ["true", "false", "null", "~"].includes(text.toLowerCase()) ||
    "*&!#[]{}'\"-".includes(text[0]) ||
    text.includes(": ") ||
    text.endsWith(":") ||
    text.includes("\n");
  if (needsQuotes) {
    return `"${text.replace(/\\/g, "\\\\").replace(/"/g, '\\"')}"`;
  }
  return text;
}

export function serializeFrontmatter(
  metadata: Record<string, FrontmatterValue>,
  body: string,
): string {
  const lines: string[] = ["---"];
  for (const [key, value] of Object.entries(metadata)) {
    if (value === null || value === undefined) continue;
    if (Array.isArray(value)) {
      lines.push(`${key}: [${value.map((item) => formatScalar(item)).join(", ")}]`);
    } else {
      lines.push(`${key}: ${formatScalar(value)}`);
    }
  }
  lines.push("---");

  const cleanedBody = body.replace(/\r\n/g, "\n").replace(/^\n+|\n+$/g, "");
  return cleanedBody ? `${lines.join("\n")}\n\n${cleanedBody}\n` : `${lines.join("\n")}\n`;
}
