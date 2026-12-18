"""Parsed items for index tests, built with the real parsers: a page, an assignment, a PDF,
a web page and the course item. Also a fake embedder."""

import math
import re
import zlib
from collections.abc import Sequence
from datetime import UTC, datetime

import pymupdf
from canvas_mcp.canvas.models import Assignment, Course, File, Kind, Page, Ref, RubricCriterion
from canvas_mcp.index.models import Chunk
from canvas_mcp.parse import ParseContext, Parsed, parse
from canvas_mcp.parse.files import parse_file
from canvas_mcp.parse.web import parse_web
from canvas_mcp.web.fetch import WebResource

CTX = ParseContext(base_url="https://canvas.test", course_id="7", time_zone="Europe/Stockholm")

FILE_LINK = (
    '<a class="instructure_file_link" title="lab1.pdf" '
    'href="https://canvas.test/courses/7/files/55?verifier=SECRET&amp;wrap=1" '
    'data-api-endpoint="https://canvas.test/api/v1/courses/7/files/55" '
    'data-api-returntype="File">the lab instructions</a>'
)


def paragraphs(topic: str, count: int, words: int = 30) -> str:
    """`count` numbered paragraphs of about `words` words each, as HTML."""
    sentence = f"This sentence is about {topic} and it says something useful."
    per = max(1, words // len(sentence.split()))
    return "".join(f"<p>{topic} {i}. {' '.join([sentence] * per)}</p>" for i in range(count))


def page() -> Parsed:
    body = (
        f"<p>Welcome to week 2. Read {FILE_LINK} before the lab.</p>"
        f"<h2>Lectures</h2>{paragraphs('Lectures', 3)}"
        f"<h2>Labs</h2>{paragraphs('Labs', 12)}"
        "<h2>Contact</h2><p>Ask questions in the forum.</p>"
    )
    item = Page(
        ref=Ref(kind=Kind.PAGE, id="week-2"),
        title="Week 2",
        body_html=body,
        url="https://canvas.test/courses/7/pages/week-2",
        updated_at=datetime(2026, 11, 2, 9, 0, tzinfo=UTC),
    )
    return parse(item, CTX)


def assignment() -> Parsed:
    item = Assignment(
        ref=Ref(kind=Kind.ASSIGNMENT, id="9"),
        title="Lab 1: Tokenisation",
        description_html=f"<p>Write a tokeniser for Swedish text, så att å, ä och ö fungerar.</p>"
        f"{paragraphs('Requirements', 4)}",
        due_at=datetime(2026, 11, 20, 22, 59, tzinfo=UTC),
        points=10,
        submission_types=["online_upload"],
        url="https://canvas.test/courses/7/assignments/9",
        rubric=[RubricCriterion(description="Correctness", points=6)],
    )
    return parse(item, CTX)


def pdf(pages: int = 6) -> Parsed:
    doc = pymupdf.open()
    for number in range(1, pages + 1):
        doc.new_page().insert_text((72, 72), f"Slide text {number}: attention and transformers.")
    file = File(
        ref=Ref(kind=Kind.FILE, id="12"),
        name="lecture4.pdf",
        content_type="application/pdf",
        size=1000,
        url="https://canvas.test/courses/7/files/12",
    )
    return parse_file(file, doc.tobytes(), CTX)


WEB_HTML = b"""<html><head><title>The Book</title></head><body>
<h1>The Book</h1>
<p>This is the online draft of a textbook about language processing. Chapters are free to
read, and the slides may be used in classes. Comments are welcome, and the authors are
grateful for every report of a typo or bug that readers send in.</p>
<p>Hand in exercises <a href="https://canvas.test/courses/7/assignments/9">in Canvas</a>.</p>
<footer><a href="2.pdf">Chapter two</a> [<a href="slides/two.pdf">pdf</a>]</footer>
</body></html>"""


def web_page() -> Parsed:
    url = "https://book.test/slp/"
    resource = WebResource(url=url, final_url=url, content_type="text/html", data=WEB_HTML)
    return parse_web(resource, CTX)


def course() -> Parsed:
    item = Course(id="7", name="NLP", code="DAT450", syllabus_html=paragraphs("Syllabus", 3))
    return parse(item, CTX)


def samples() -> dict[str, Parsed]:
    return {
        "page": page(),
        "assignment": assignment(),
        "pdf": pdf(),
        "web": web_page(),
        "course": course(),
    }


class FakeEmbedder:
    """Bag of words hashed into `dim` buckets and normalised, so texts sharing words are
    close. Deterministic, and needs no model."""

    id = "fake:words"
    dim = 16

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def count_tokens(self, text: str) -> int:
        """1.5 tokens per word: subword tokenizers give more tokens than words."""
        return math.ceil(len(text.split()) * 1.5)

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for word in re.findall(r"\w+", text.lower()):
            vector[zlib.crc32(word.encode()) % self.dim] += 1.0

        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return [1.0] + [0.0] * (self.dim - 1)  # no words: any unit vector
        return [value / norm for value in vector]


def vectors(chunks: Sequence[Chunk]) -> list[list[float]]:
    """FakeEmbedder vectors for chunks, in order."""
    return FakeEmbedder().embed_documents([chunk.text for chunk in chunks])
