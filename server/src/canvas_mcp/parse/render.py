"""Two views of a Parsed item: for an agent to read, and for embedding."""

import re

from canvas_mcp.parse.models import Link, Parsed

_INLINE_LINK = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]*)\)")

LinkPositions = tuple[tuple[int, str], ...]


def _unique(links: list[Link]) -> list[Link]:
    seen: set[str] = set()
    out = []
    for link in links:
        if link.target and link.target not in seen:
            seen.add(link.target)
            out.append(link)
    return out


def links_section(links: list[Link]) -> str:
    lines = []
    for link in _unique(links):
        label = f' · "{link.text}"' if link.text and link.text != link.target else ""
        label += f" · {link.title}" if link.title else ""
        note = f" ({link.note})" if link.note else " (external)" if link.url else ""
        lines.append(f"- {link.target}{label}{note}")
    return "## Links\n\n" + "\n".join(lines) if lines else ""


def for_agent(p: Parsed) -> str:
    """Text with inline refs, plus a Links section the agent can open from."""
    section = links_section(p.links)
    return f"{p.text}\n\n{section}" if section else p.text


def for_embedding(p: Parsed) -> str:
    """Text with links reduced to their anchor text: ids and URLs are noise in vectors."""
    return _INLINE_LINK.sub(r"\1", p.text)


def for_embedding_with_links(text: str) -> tuple[str, LinkPositions]:
    """Reduce links to anchor text and record their positions in the reduced text."""
    links: list[tuple[int, str]] = []
    removed = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal removed
        label, target = match.groups()
        if target and label.strip():
            start = match.start() - removed + len(label) - len(label.lstrip())
            links.append((start, target))
        removed += len(match.group(0)) - len(label)
        return label

    reduced = _INLINE_LINK.sub(replace, text)
    return reduced, tuple(links)
