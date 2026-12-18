"""to_match: any query becomes a safe MATCH expression, or none (search-plan.md, step 3)."""

import sqlite3
import unicodedata
from pathlib import Path

import pytest
from canvas_mcp.index.store.connect import load_vec, open_db
from canvas_mcp.index.store.fts import MAX_WORDS, to_match
from canvas_mcp.index.store.schema import create_schema

HOSTILE = [
    "",
    "   ",
    "?!.,;:-",
    '"',
    '"""',
    "col:x",
    "text:secret",
    "NEAR(a b)",
    "NEAR(",
    "*",
    "a*",
    "^start",
    "AND OR NOT",
    "(((",
    "a\x00b",
    "\x00",
    "lone \ud800 surrogate",
    "\udfff",
    " ".join(["word"] * 5000),
    "x" * 100_000,
]


@pytest.fixture
def fts(tmp_path: Path) -> sqlite3.Connection:
    conn = open_db(tmp_path / "search.db", read_only=False)
    load_vec(conn)
    create_schema(conn, 4)
    texts = [
        "Vi får inte far",
        "far och mor",
        "NEAR operator text",
        unicodedata.normalize("NFC", "får"),
    ]
    conn.executemany("INSERT INTO chunks_fts (text) VALUES (?)", [(text,) for text in texts])
    return conn


def _search(conn: sqlite3.Connection, query: str) -> list[str]:
    match = to_match(query)
    if match is None:
        return []

    rows = conn.execute(
        "SELECT text FROM chunks_fts WHERE chunks_fts MATCH ? ORDER BY bm25(chunks_fts)", (match,)
    ).fetchall()
    return [text for (text,) in rows]


def test_words_are_quoted_and_joined_with_or() -> None:
    assert to_match('gradient "descent') == '"gradient" OR """descent"'


def test_words_without_a_letter_or_digit_are_dropped() -> None:
    assert to_match("- lecture 4 ?") == '"lecture" OR "4"'


@pytest.mark.parametrize("query", ["", "  ", "?!", "\x00\x01", "\ud800"])
def test_nothing_searchable_gives_none(query: str) -> None:
    assert to_match(query) is None


def test_word_count_is_capped() -> None:
    match = to_match(" ".join(f"w{number}" for number in range(100)))

    assert match is not None
    assert match.count(" OR ") == MAX_WORDS - 1


@pytest.mark.parametrize("query", HOSTILE)
def test_hostile_queries_raise_nothing(fts: sqlite3.Connection, query: str) -> None:
    _search(fts, query)


def test_operators_are_only_text(fts: sqlite3.Connection) -> None:
    assert _search(fts, "NEAR(") == ["NEAR operator text"]


def test_swedish_letters_stay_distinct(fts: sqlite3.Connection) -> None:
    assert "far och mor" not in _search(fts, "får")
    assert "far och mor" in _search(fts, "far")


def test_nfd_query_finds_nfc_text(fts: sqlite3.Connection) -> None:
    nfd = unicodedata.normalize("NFD", "får")

    assert unicodedata.normalize("NFC", "får") in _search(fts, nfd)
