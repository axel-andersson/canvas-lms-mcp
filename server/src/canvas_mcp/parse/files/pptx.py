"""PPTX via python-pptx: one section per slide with title, body text, tables and notes."""

from collections.abc import Iterable, Iterator
from io import BytesIO

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.shapes.base import BaseShape

from canvas_mcp.parse.files.models import FileContent, Section


def _shapes(shapes: Iterable[BaseShape]) -> Iterator[BaseShape]:
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _shapes(shape.shapes)
        else:
            yield shape


def _text_frame(shape: BaseShape, hrefs: list[tuple[str, str]]) -> list[str]:
    lines = []
    for para in shape.text_frame.paragraphs:
        for run in para.runs:
            if run.hyperlink.address:
                hrefs.append((run.text.strip() or run.hyperlink.address, run.hyperlink.address))
        text = "".join(r.text for r in para.runs).strip()
        if text:
            lines.append("  " * para.level + f"- {text}")
    return lines


def _table(shape: BaseShape) -> list[str]:
    rows = [
        "| "
        + " | ".join(c.text.strip().replace("|", "/").replace("\n", " ") for c in r.cells)
        + " |"
        for r in shape.table.rows
    ]
    if rows:
        rows.insert(1, "|" + "---|" * len(shape.table.columns))
    return rows


def extract(data: bytes) -> FileContent:
    pres = Presentation(BytesIO(data))
    sections, hrefs = [], []
    for number, slide in enumerate(pres.slides, start=1):
        title_shape = slide.shapes.title
        title = title_shape.text_frame.text.strip() if title_shape is not None else ""
        body: list[str] = []
        for shape in _shapes(slide.shapes):
            if title_shape is not None and shape.shape_id == title_shape.shape_id:
                continue
            if shape.has_text_frame:
                body += _text_frame(shape, hrefs)
            elif getattr(shape, "has_table", False) and shape.has_table:
                body += ["", *_table(shape), ""]
        notes = ""
        frame = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
        if frame is not None:  # a notes slide may have no notes placeholder
            notes = frame.text.strip()
        text = "\n".join(body).strip()
        if notes:
            text = f"{text}\n\n**Notes:** {notes}".strip()
        if text or title:
            label = f"Slide {number}: {title}" if title else f"Slide {number}"
            sections.append(Section(label=" ".join(label.split()), text=text))
    return FileContent(sections=sections, unit="slides", count=len(pres.slides), hrefs=hrefs)
