"""Indexed text and chunking: what is indexed, and chunks whose `parts` open accepts."""

import re

import pytest
from canvas_mcp.canvas.models import Kind, Module, Ref
from canvas_mcp.config import Settings
from canvas_mcp.index.chunk import PartChunker, make_chunker
from canvas_mcp.index.chunk.split import split_text
from canvas_mcp.index.text import index_item, indexable
from canvas_mcp.parse import Parsed, for_embedding, parse
from canvas_mcp.tools.browse.paging import parse_spec, render
from index_fakes import CTX, FakeEmbedder, assignment, course, page, pdf, samples, web_page

BUDGET = 1500  # browse's budget, small so the samples have several parts
SIZES = (40, 80, 400)  # chunk_tokens
count_tokens = FakeEmbedder().count_tokens


def _chunks(parsed: Parsed, max_tokens: int = 80):
    return PartChunker(BUDGET, max_tokens, count_tokens).chunk(parsed, "7")


@pytest.mark.parametrize("name", ["page", "assignment", "pdf", "web", "course"])
@pytest.mark.parametrize("max_tokens", SIZES)
def test_open_with_a_chunks_parts_shows_its_text(name, max_tokens):
    parsed = samples()[name]
    ref = str(parsed.ref) if parsed.ref else "course"
    header = index_item(parsed, BUDGET).header
    for chunk in _chunks(parsed, max_tokens):
        shown = render(parsed, ref, chunk.parts, BUDGET)
        if chunk.parts:
            parse_spec(chunk.parts)
            assert not shown.startswith(("Invalid pages", "No "))
        reduced = for_embedding(parsed.model_copy(update={"text": shown}))
        body = chunk.text.removeprefix(header).strip()
        for line in filter(None, (line.strip() for line in body.splitlines())):
            assert line in reduced, (chunk.chunk_id, line)


@pytest.mark.parametrize("max_tokens", SIZES)
def test_chunks_fit_the_token_limit(max_tokens):
    for parsed in samples().values():
        for chunk in _chunks(parsed, max_tokens):
            assert count_tokens(chunk.text) <= max_tokens, chunk.chunk_id


def test_chunks_cover_every_indexed_word():
    for parsed in samples().values():
        item = index_item(parsed, BUDGET)
        chunked = " ".join(c.text.removeprefix(item.header) for c in _chunks(parsed, 40))
        assert chunked.split() == " ".join(p.text for p in item.parts).split()


def test_chunk_ids_fields_and_course_ref():
    chunks = _chunks(page())
    assert [c.chunk_id for c in chunks] == [f"7:page:week-2:{n}" for n in range(len(chunks))]
    assert {c.title for c in chunks} == {"Week 2"}
    assert {c.url for c in chunks} == {"https://canvas.test/courses/7/pages/week-2"}
    syllabus = _chunks(course())
    assert syllabus[0].chunk_id == "7:course:0"
    assert syllabus[0].ref is None and syllabus[0].url is None


def test_header_keeps_kind_and_dates_but_not_ref_or_url():
    assert index_item(page(), BUDGET).header == "# Week 2\n\n_Page · updated 2026-11-02 10:00_"
    assert index_item(web_page(), BUDGET).header == "# The Book\n\n_Web page_"
    due = index_item(assignment(), BUDGET).header
    assert "due 2026-11-20 23:59" in due and "assignment:9" not in due


def test_links_become_anchor_text():
    text = index_item(page(), BUDGET).text
    assert "Read the lab instructions before the lab." in text
    assert "file:55" not in text and "](" not in text


def test_split_links_follow_each_occurrence_of_identical_text():
    parsed = Parsed(
        ref=Ref.parse("page:lab"),
        title="Lab",
        text="# Lab\n\n  Las [guiden](file:678).\n\nLas [guiden](file:789).",
        metadata={},
    )

    chunks = _chunks(parsed, 6)

    assert [chunk.text for chunk in chunks] == ["# Lab\n\nLas guiden."] * 2
    assert [chunk.link_targets for chunk in chunks] == [("file:678",), ("file:789",)]


def test_a_chunk_keeps_links_from_the_lead_and_other_parts():
    parsed = Parsed(
        ref=Ref.parse("page:lab"),
        title="Lab",
        text=(
            "# Lab\n\n_Page_\n\nLas [guiden](file:678)."
            "\n\n## Inlamning\n\nLas [instruktionen](page:instructions)."
        ),
        metadata={},
    )

    (chunk,) = _chunks(parsed)

    assert chunk.link_targets == ("file:678", "page:instructions")


def test_web_file_listing_is_not_indexed():
    parsed = web_page()
    assert "## Files on this page" in parsed.text
    text = index_item(parsed, BUDGET).text
    assert "Files on this page" not in text and "two.pdf" not in text
    assert "Hand in exercises in Canvas." in text


def test_modules_are_not_indexed_and_everything_else_is():
    module = parse(Module(ref=Ref(kind=Kind.MODULE, id="3"), name="Week 1"), CTX)
    assert not indexable(module)
    assert all(indexable(parsed) for parsed in samples().values())


def test_pdf_pages_merge_and_are_labelled():
    chunks = _chunks(pdf(6), 400)
    assert [(c.parts, c.label) for c in chunks] == [("1-6", "Pages 1-6")]
    one = _chunks(pdf(6), 30)
    assert [(c.parts, c.label) for c in one][:2] == [("1", "Page 1"), ("2", "Page 2")]


def test_section_labels_and_text_before_the_first_heading():
    chunks = _chunks(page(), 400)
    assert chunks[0].label == "Lectures"  # the text above the first heading has no label
    assert chunks[0].parts == "1"
    assert "Welcome to week 2." in chunks[0].text
    labs = [c for c in _chunks(page()) if c.label == "Labs"]
    assert {c.parts for c in labs} == {"2", "3"}  # Labs and "Labs (cont.)"
    assert _chunks(page())[-1].label == "Contact"


def test_an_item_with_one_part_has_no_parts_spec():
    assert {c.parts for c in _chunks(assignment())} == {None}


def test_swedish_letters_are_kept():
    assert "så att å, ä och ö fungerar" in _chunks(assignment())[0].text


def test_make_chunker_reads_settings():
    settings = Settings(_env_file=None, base_url="https://canvas.test", course_id="7")
    assert isinstance(make_chunker(settings, count_tokens), PartChunker)
    with pytest.raises(ValueError):
        make_chunker(settings.model_copy(update={"chunker": "fixed"}), count_tokens)


WORDS = len  # count_tokens for split tests: one token per character


def _words(text: str) -> list[str]:
    return re.findall(r"\S+", text)


def test_split_prefers_paragraphs_then_lines_then_sentences_then_words():
    assert split_text("aaaa\n\nbbbb\ncccc", 9, WORDS) == ["aaaa", "bbbb\ncccc"]
    assert split_text("aaaa\nbbbb\ncccc", 9, WORDS) == ["aaaa\nbbbb", "cccc"]
    assert split_text("Aa. Bb. Cc.", 7, WORDS) == ["Aa. Bb.", "Cc."]
    assert split_text("aa bb cc dd", 5, WORDS) == ["aa bb", "cc dd"]


def test_split_cuts_a_word_longer_than_the_limit():
    pieces = split_text("x" * 10, 4, WORDS)
    assert "".join(pieces) == "x" * 10 and all(len(p) <= 4 for p in pieces)


def test_split_keeps_every_word_in_order():
    text = for_embedding(page())
    pieces = split_text(text, 50, count_tokens)
    assert all(count_tokens(p) <= 50 for p in pieces)
    assert _words(" ".join(pieces)) == _words(text)
