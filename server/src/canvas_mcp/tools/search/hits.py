"""The search tool's output: hits as XML-tagged text (docs/design/search.md#tool-output).

    <results query="..." count="2">
    <hit rank="1" ref="file:12" course="41332" pages="3-5" label="Slides 3–5">
    <title>Lecture 4</title>
    <url>https://...</url>
    <passage>
    ...chunk text, verbatim Markdown...
    </passage>
    </hit>
    ...
    </results>

Scripts read hits with a regex over lines starting with `<hit `; attribute values escape only
`"` (as `&quot;`) and `<` (as `&lt;`). An XML parser would fail on the raw Markdown inside
passages. `pages`, `label` and `<url>` are left out when a hit has none.
"""

import re

from canvas_mcp.index.models import Hit

# Tags a passage could forge: they would end it early or start a fake hit for scripts.
_FORGED_TAG = re.compile(r"<(/?)(results|hit|passage|context)\b", re.IGNORECASE)


def _attr(value: str) -> str:
    return value.replace('"', "&quot;").replace("<", "&lt;")


def _passage(text: str) -> str:
    return _FORGED_TAG.sub(r"&lt;\1\2", text.strip())


def _hit(rank: int, hit: Hit) -> str:
    c = hit.chunk
    attrs = {
        "rank": str(rank),
        "ref": str(c.ref) if c.ref else "course",
        "course": c.course_id,
        "pages": c.parts,
        "label": c.label,
    }
    head = " ".join(f'{k}="{_attr(v)}"' for k, v in attrs.items() if v)
    lines = [f"<hit {head}>", f"<title>{c.title.replace('<', '&lt;')}</title>"]
    if c.url:
        lines.append(f"<url>{c.url}</url>")
    lines += ["<passage>", _passage(c.text), "</passage>", "</hit>"]
    return "\n".join(lines)


def render_hits(query: str, hits: list[Hit]) -> str:
    head = f'<results query="{_attr(query)}" count="{len(hits)}">'
    if not hits:
        return f"{head}\nNo passages matched. Try other words.\n</results>"
    body = "\n".join(_hit(i, h) for i, h in enumerate(hits, start=1))
    return f"{head}\n{body}\n</results>"
