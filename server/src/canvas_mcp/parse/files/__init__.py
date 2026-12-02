"""File contents: pick an extractor by type, decide what to download, format the result.

    reason = skip_reason(file, max_bytes)      # None: worth downloading
    parsed = parse_file(file, data, ctx)        # header + metadata from parse(File), plus text

Extractors (pdf, pptx, text) are pure: bytes in, sections out. No network here.
"""

import zipfile
from collections.abc import Callable
from functools import partial
from pathlib import PurePosixPath

from canvas_mcp.canvas.models import File
from canvas_mcp.parse.documents import human_size, parse
from canvas_mcp.parse.files import pdf, pptx, text
from canvas_mcp.parse.files.models import FileContent, Section
from canvas_mcp.parse.links import resolve
from canvas_mcp.parse.models import ParseContext, Parsed

__all__ = ["FileContent", "Section", "extractor_for", "parse_file", "skip_reason"]

Extractor = Callable[[bytes], FileContent]

# What corrupt or mislabelled files raise: pymupdf (RuntimeError), python-pptx (zip, KeyError)
_BROKEN = (ValueError, RuntimeError, KeyError, OSError, zipfile.BadZipFile)

_BY_TYPE: dict[str, Extractor] = {
    "application/pdf": pdf.extract,
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": pptx.extract,
}
_TEXT_TYPES = {"application/x-sh", "application/x-python", "application/json", "application/x-tex"}


def extractor_for(file: File) -> Extractor | None:
    """By content type, falling back to the extension (Canvas sends octet-stream at times)."""
    mime = (file.content_type or "").split(";")[0].strip().lower()
    suffix = PurePosixPath(file.name).suffix.lower()
    if mime in _BY_TYPE:
        return _BY_TYPE[mime]
    if suffix == ".pdf":
        return pdf.extract
    if suffix == ".pptx":
        return pptx.extract
    if suffix in text.LANGUAGES:
        return partial(text.extract, language=text.LANGUAGES[suffix])
    if mime.startswith("text/") or mime in _TEXT_TYPES:
        return partial(text.extract, language=None if mime == "text/plain" else "")
    return None


def skip_reason(file: File, max_bytes: int) -> str | None:
    """Why the file's contents won't be read, or None if they should be downloaded."""
    if file.locked:
        return "locked"
    if file.media:
        return "audio/video"
    if extractor_for(file) is None:
        return f"unsupported type ({file.content_type or 'unknown'})"
    if file.size is None:
        return "unknown size"
    if file.size > max_bytes:
        return f"too large ({human_size(file.size)}, limit {human_size(max_bytes)})"
    return None


def _body(content: FileContent) -> str:
    blocks = [f"## {s.label}\n\n{s.text}" if s.label else s.text for s in content.sections]
    return "\n\n".join(b.strip() for b in blocks if b.strip())


def parse_file(
    file: File, data: bytes | None, ctx: ParseContext, skipped: str | None = None
) -> Parsed:
    """parse(File) plus the file's text. Without data, a note says why it is missing."""
    base = parse(file, ctx)
    extract = extractor_for(file)
    if data is None or extract is None:
        note = f"_Contents not read: {skipped or 'not downloaded'}._"
        return base.model_copy(update={"text": f"{base.text}\n\n{note}"})
    try:
        content = extract(data)
    except _BROKEN as e:  # a broken file must not stop a walk
        note = f"_Contents could not be read: {type(e).__name__}._"
        return base.model_copy(update={"text": f"{base.text}\n\n{note}"})
    body = _body(content) or "_No extractable text (scanned or image-only?)._"
    links = [resolve(href, anchor, ctx) for anchor, href in content.hrefs]
    meta = dict(base.metadata)
    if content.unit:
        meta[content.unit] = content.count
    return base.model_copy(
        update={"text": f"{base.text}\n\n{body}", "metadata": meta, "links": base.links + links}
    )
