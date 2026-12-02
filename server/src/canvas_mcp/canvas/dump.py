"""`canvas-mcp check --dump`: write what each endpoint returned, to inspect Canvas's real shapes.

One JSON file per endpoint holding the raw response (before schema validation), plus an
index.md with each endpoint's status and the top-level fields Canvas sent that our schema
does not declare. A local inspection aid, not a course snapshot: nothing reads these files.
Download verifiers are redacted; author names and other raw fields are kept as sent.
"""

import json
import re
from pathlib import Path
from typing import Any

from canvas_mcp.canvas.check import Result

_VERIFIER = re.compile(r"(verifier=)[^&\"'\s]+")


def _scrub(value: Any) -> Any:
    """Redact verifiers inside string values (before serializing, so JSON escaping is intact)."""
    if isinstance(value, str):
        return _VERIFIER.sub(r"\1REDACTED", value)
    if isinstance(value, list):
        return [_scrub(v) for v in value]
    if isinstance(value, dict):
        return {k: _scrub(v) for k, v in value.items()}
    return value


def _redact(raw: Any) -> str:
    return json.dumps(_scrub(raw), indent=2, ensure_ascii=False)


def _undeclared(raw: Any, schema: type | None) -> list[str]:
    """Top-level keys Canvas sent that the schema ignores (by field name or alias)."""
    if schema is None or raw is None:
        return []
    objects = raw if isinstance(raw, list) else [raw]
    sent = {key for obj in objects if isinstance(obj, dict) for key in obj}
    fields = schema.model_fields  # type: ignore[attr-defined]
    declared = set(fields) | {f.alias for f in fields.values() if f.alias}
    return sorted(sent - declared)


def write_dump(results: list[Result], out_dir: Path, title: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# {title}",
        "",
        "Raw Canvas responses, one file per endpoint. Verifiers redacted.",
        "",
        "| Endpoint | Status | Detail | File |",
        "|---|---|---|---|",
    ]
    sections = []
    for r in results:
        file = ""
        if r.raw is not None:
            file = f"{r.name}.json"
            (out_dir / file).write_text(_redact(r.raw) + "\n")
            file = f"[{file}]({file})"
        detail = r.detail.splitlines()[0] if r.detail else ""
        lines.append(f"| {r.name} | {r.status} | {detail.replace('|', '/')} | {file} |")
        if extra := _undeclared(r.raw, r.schema):
            sections += [f"### {r.name} ({r.schema.__name__})", "", ", ".join(extra), ""]  # type: ignore[union-attr]
    if sections:
        lines += ["", "## Fields Canvas sent that the schema does not declare", "", *sections]
    index = out_dir / "index.md"
    index.write_text("\n".join(lines) + "\n")
    return index
