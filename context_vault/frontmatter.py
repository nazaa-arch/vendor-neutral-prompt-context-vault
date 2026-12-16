"""Zero-dependency YAML-subset frontmatter parser and serializer for Markdown."""

from __future__ import annotations

from typing import Any


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and (
        (value[0] == '"' and value[-1] == '"') or (value[0] == "'" and value[-1] == "'")
    ):
        inner = value[1:-1]
        if value[0] == '"':
            return inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner.replace("''", "'")
    return value


def _parse_scalar(raw: str) -> Any:
    stripped = raw.strip()
    if not stripped:
        return ""
    if stripped.startswith("[") and stripped.endswith("]"):
        inner = stripped[1:-1].strip()
        if not inner:
            return []
        return [_strip_quotes(item) for item in _split_csv_respecting_quotes(inner) if item.strip()]
    if (stripped.startswith('"') and stripped.endswith('"')) or (
        stripped.startswith("'") and stripped.endswith("'")
    ):
        return _strip_quotes(stripped)
    lowered = stripped.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if lowered in {"null", "~"}:
        return None
    if stripped.lstrip("-").isdigit():
        try:
            return int(stripped)
        except ValueError:
            pass
    return stripped


def _split_csv_respecting_quotes(text: str) -> list[str]:
    items: list[str] = []
    current: list[str] = []
    quote_char: str | None = None
    escaped = False

    for ch in text:
        if escaped:
            current.append(ch)
            escaped = False
            continue
        if ch == "\\" and quote_char == '"':
            current.append(ch)
            escaped = True
            continue
        if ch in ('"', "'"):
            if quote_char is None:
                quote_char = ch
            elif quote_char == ch:
                quote_char = None
            current.append(ch)
            continue
        if ch == "," and quote_char is None:
            items.append("".join(current).strip())
            current = []
            continue
        current.append(ch)

    if current:
        items.append("".join(current).strip())
    return items


def parse_frontmatter(raw_text: str) -> tuple[dict[str, Any], str]:
    """Parse ``---`` delimited frontmatter and return ``(metadata, body)``."""
    normalized = raw_text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        if normalized == "---":
            return {}, ""
        return {}, normalized

    lines = normalized.split("\n")
    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break

    if end_idx is None:
        return {}, normalized

    meta_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :]).lstrip("\n")

    metadata: dict[str, Any] = {}
    current_list_key: str | None = None

    for line in meta_lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.lstrip().startswith("- ") and current_list_key is not None:
            item_val = line.lstrip()[2:].strip()
            existing = metadata.get(current_list_key)
            if not isinstance(existing, list):
                existing = []
                metadata[current_list_key] = existing
            existing.append(_strip_quotes(item_val))
            continue

        current_list_key = None
        if ":" not in line:
            continue
        key, raw_val = line.split(":", 1)
        key = key.strip()
        if not key:
            continue
        val_stripped = raw_val.strip()
        if val_stripped == "":
            metadata[key] = []
            current_list_key = key
        else:
            metadata[key] = _parse_scalar(val_stripped)

    return metadata, body


def _format_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    text = str(value)
    needs_quotes = (
        not text
        or text.lower() in {"true", "false", "null", "~"}
        or text[0] in {"*", "&", "!", "#", "[", "]", "{", "}", "'", '"', "-"}
        or ": " in text
        or text.endswith(":")
        or "\n" in text
    )
    if needs_quotes:
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return text


def serialize_frontmatter(metadata: dict[str, Any], body: str) -> str:
    """Serialize metadata and markdown body into canonical frontmatter Markdown."""
    lines = ["---"]
    for key, value in metadata.items():
        if value is None:
            continue
        if isinstance(value, list):
            formatted_items = ", ".join(_format_scalar(item) for item in value)
            lines.append(f"{key}: [{formatted_items}]")
        else:
            lines.append(f"{key}: {_format_scalar(value)}")
    lines.append("---")

    cleaned_body = body.replace("\r\n", "\n").strip("\n")
    if cleaned_body:
        return "\n".join(lines) + "\n\n" + cleaned_body + "\n"
    return "\n".join(lines) + "\n"
