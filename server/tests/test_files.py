"""File contents: per-type extraction, what is downloaded, and how it reads."""

from io import BytesIO

import pymupdf
from canvas_mcp.canvas.models import File, Kind, Ref
from canvas_mcp.content import MB, open_item
from canvas_mcp.parse import ParseContext, for_agent
from canvas_mcp.parse.files import parse_file, pdf, skip_reason
from fakes import FakeCourse
from pptx import Presentation
from pptx.util import Inches

CTX = ParseContext(base_url="https://canvas.test", course_id="7")


def _file(id_: str, name: str, content_type: str | None, size: int | None = 100, **kw) -> File:
    return File(
        ref=Ref(kind=Kind.FILE, id=id_), name=name, content_type=content_type, size=size, **kw
    )


def make_pdf() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Naive Bayes")
    page.insert_link(
        {
            "kind": pymupdf.LINK_URI,
            "from": pymupdf.Rect(70, 60, 200, 80),
            "uri": "https://canvas.test/courses/7/files/55?verifier=SECRET",
        }
    )
    doc.new_page()  # image-only slide: no text
    doc.new_page().insert_text((72, 72), "Laplace smoothing")
    return doc.tobytes()


def make_pptx() -> bytes:
    pres = Presentation()
    slide = pres.slides.add_slide(pres.slide_layouts[1])  # title and content
    slide.shapes.title.text = "Perceptron"
    body = slide.placeholders[1].text_frame
    body.text = "Linear classifier"
    sub = body.add_paragraph()
    sub.text = "updates on mistakes"
    sub.level = 1
    table = slide.shapes.add_table(2, 2, Inches(1), Inches(4), Inches(4), Inches(1)).table
    for (r, c), value in {(0, 0): "x", (0, 1): "y", (1, 0): "1", (1, 1): "0"}.items():
        table.cell(r, c).text = value
    slide.notes_slide.notes_text_frame.text = "Mention the margin."
    pres.slides.add_slide(pres.slide_layouts[6])  # blank: no text
    out = BytesIO()
    pres.save(out)
    return out.getvalue()


def test_pdf_has_one_section_per_page_with_text():
    f = _file("1", "lecture.pdf", "application/pdf")
    parsed = parse_file(f, make_pdf(), CTX)
    assert "## Page 1\n\nNaive Bayes" in parsed.text
    assert "## Page 2" not in parsed.text  # no text on that page
    assert "## Page 3\n\nLaplace smoothing" in parsed.text
    assert parsed.metadata["pages"] == 3
    assert parsed.links[0].ref == Ref(kind=Kind.FILE, id="55")
    assert "SECRET" not in for_agent(parsed)


def test_pptx_has_titles_bullets_tables_and_notes():
    f = _file(
        "2",
        "deck.pptx",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    )
    parsed = parse_file(f, make_pptx(), CTX)
    assert "## Slide 1: Perceptron" in parsed.text
    assert "- Linear classifier\n  - updates on mistakes" in parsed.text
    assert "| x | y |\n|---|---|\n| 1 | 0 |" in parsed.text
    assert "**Notes:** Mention the margin." in parsed.text
    assert "Slide 2" not in parsed.text
    assert parsed.metadata["slides"] == 2


def test_code_is_fenced_by_extension_even_as_octet_stream():
    f = _file("3", "train.py", "application/octet-stream")
    parsed = parse_file(f, b"print('```')\n", CTX)
    assert "````python\nprint('```')\n````" in parsed.text


def test_broken_file_gets_a_note_not_an_error():
    parsed = parse_file(_file("4", "x.pdf", "application/pdf"), b"not a pdf", CTX)
    assert "Contents could not be read" in parsed.text


def test_skip_reasons():
    limit = 20 * MB
    assert skip_reason(_file("5", "a.pdf", "application/pdf"), limit) is None
    assert skip_reason(_file("6", "v.mp4", "video/mp4", media=True), limit) == "audio/video"
    assert skip_reason(_file("7", "i.png", "image/png"), limit).startswith("unsupported")
    big = _file("8", "b.pdf", "application/pdf", size=31 * MB)
    assert skip_reason(big, limit) == "too large (31.0 MB, limit 20.0 MB)"


class CountingCourse(FakeCourse):
    def __init__(self, **kw) -> None:
        super().__init__(**kw)
        self.downloads: list[str] = []

    def read_file(self, file_id: str) -> bytes:
        self.downloads.append(file_id)
        return super().read_file(file_id)


def test_open_item_downloads_only_what_it_can_use():
    small = _file("1", "lecture.pdf", "application/pdf")
    big = _file("2", "big.pdf", "application/pdf", size=31 * MB)
    video = _file("3", "intro.mp4", "video/mp4", size=MB, media=True)
    course = CountingCourse(files={"1": (small, make_pdf()), "2": (big, b""), "3": (video, b"")})
    texts = {
        f.ref.id: open_item(course, f.ref, CTX, max_file_bytes=20 * MB).text
        for f in (small, big, video)
    }
    assert course.downloads == ["1"]
    assert "## Page 1" in texts["1"]
    assert "_Contents not read: too large" in texts["2"]
    assert "_Contents not read: audio/video._" in texts["3"]


def test_pdf_slides_join_bullets_and_drop_running_footer():
    doc = pymupdf.open()
    for n in range(1, 5):
        page = doc.new_page()
        page.insert_text((72, 72), f"Topic {n}\n•\nout-of-\ndomain data {n}")
        page.insert_text((72, 800), f"2026-11-06\n{n}")
    content = pdf.extract(doc.tobytes())
    assert content.sections[2].text == "Topic 3\n- out-of-\ndomain data 3"
