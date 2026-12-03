"""`canvas-mcp dump`: write every reachable item as formatted Markdown, to inspect parsing.

One file per item, as the agent would read it (for_agent), with the item's metadata as
front matter. index.md lists entry points and every item with how it was found. A local
inspection aid: nothing reads these files.
"""

import hashlib
import re
from collections.abc import Iterable
from pathlib import Path

from canvas_mcp.parse import Parsed, for_agent
from canvas_mcp.walk import EntryPoint, Visit

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def _front_matter(p: Parsed) -> str:
    lines = [f"{k}: {v}" for k, v in p.metadata.items() if v not in (None, "")]
    return "---\n" + "\n".join(lines) + "\n---\n\n"


def _path(visit: Visit) -> Path:
    if visit.ref is None:
        return Path("course.md")
    if visit.ref.kind == "web":  # id is a URL: readable prefix + hash, unique and short
        digest = hashlib.sha1(visit.ref.id.encode()).hexdigest()[:8]
        name = _UNSAFE.sub("_", visit.ref.id.split("://", 1)[-1])[:80].strip("_")
        return Path("web") / f"{name}_{digest}.md"
    return Path(str(visit.ref.kind)) / f"{_UNSAFE.sub('_', visit.ref.id)}.md"


def write_formatted(entries: list[EntryPoint], visits: Iterable[Visit], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows, errors = [], []
    for v in visits:
        if v.parsed is None:
            cells = [str(v.ref), v.found_via, v.error or ""]
            errors.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
            continue
        rel = _path(v)
        (out_dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (out_dir / rel).write_text(_front_matter(v.parsed) + for_agent(v.parsed) + "\n")
        cells = [str(v.ref or "course"), f"[{v.parsed.title}]({rel})", v.found_via]
        rows.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")

    lines = ["# Formatted course dump", "", "## Entry points", ""]
    lines += [f"- {e.name}: {e.status}" + (f" ({e.count})" if e.count else "") for e in entries]
    lines += ["", f"## Items ({len(rows)})", "", "| Ref | Title | Found via |", "|---|---|---|"]
    lines += rows
    if errors:
        lines += ["", f"## Could not open ({len(errors)})", "", "| Ref | Found via | Error |"]
        lines += ["|---|---|---|", *errors]
    index = out_dir / "index.md"
    index.write_text("\n".join(lines) + "\n")
    return index
