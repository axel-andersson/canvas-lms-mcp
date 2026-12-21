"""The search tool's output: hits as XML-tagged text. Format: OUTPUT_FORMAT.md."""

import re

from canvas_mcp.index.models import Hit

# Tags a passage could forge: they would end it early or start a fake hit for scripts.
_TAGS_A_PASSAGE_COULD_FORGE = re.compile(r"<(/?)(results|hit|passage|context)\b", re.IGNORECASE)


def render_hits(query: str, hits: list[Hit]) -> str:
    opening = _opening_tag("results", {"query": query, "count": str(len(hits))})
    if not hits:
        return f"{opening}\nNo passages matched. Try other words.\n</results>"
    rendered = "\n".join(_render_hit(rank, hit) for rank, hit in enumerate(hits, start=1))
    return f"{opening}\n{rendered}\n</results>"


def _render_hit(rank: int, hit: Hit) -> str:
    chunk = hit.chunk
    url_line = [f"<url>{_escape_element_text(chunk.url)}</url>"] if chunk.url else []
    lines = [
        _opening_tag("hit", _hit_attributes(rank, hit)),
        f"<title>{_escape_element_text(chunk.title)}</title>",
        *url_line,
        "<passage>",
        _escape_passage(chunk.text),
        "</passage>",
        "</hit>",
    ]
    return "\n".join(lines)


def _hit_attributes(rank: int, hit: Hit) -> dict[str, str]:
    """The `<hit>` attributes in output order; optional ones only when the chunk has them."""
    chunk = hit.chunk
    attributes = {
        "rank": str(rank),
        "ref": str(chunk.ref) if chunk.ref else "course",  # the course item is opened as "course"
        "course": chunk.course_id,
        "chunk_id": chunk.chunk_id,
    }
    if chunk.parts:
        attributes["pages"] = chunk.parts
    if chunk.label:
        attributes["label"] = chunk.label
    return attributes


def _opening_tag(name: str, attributes: dict[str, str]) -> str:
    pairs = "".join(f' {key}="{_escape_attribute(value)}"' for key, value in attributes.items())
    return f"<{name}{pairs}>"


def _escape_attribute(value: str) -> str:
    return value.replace('"', "&quot;").replace("<", "&lt;")


def _escape_element_text(text: str) -> str:
    return text.replace("<", "&lt;")


def _escape_passage(text: str) -> str:
    """Keeps the Markdown verbatim, except tags that would break the hit structure."""
    return _TAGS_A_PASSAGE_COULD_FORGE.sub(r"&lt;\1\2", text.strip())
