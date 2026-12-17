"""Turning the agent's query into an FTS5 MATCH expression that can't be a syntax error.

Every word is quoted, so FTS5 operators (`NEAR(`, `col:`, `*`, `AND`) in the query are only
text. Words are joined with OR and bm25() ranks the chunks that match the most of them.
"""

import unicodedata

MAX_CHARS = 1000
MAX_WORDS = 32  # an OR over 50,000 chunks: 23 ms with 32 words, 1.3 s with 1000

UNSAFE_CATEGORIES = ("Cc", "Cs")  # control characters, lone surrogates


def to_match(query: str) -> str | None:
    """The MATCH expression for `query`, or None when nothing searchable is left: then no
    query runs."""
    text = _clean(query[:MAX_CHARS])
    words = [word for word in text.split() if _is_searchable(word)]

    if not words:
        return None

    quoted = [_quote(word) for word in words[:MAX_WORDS]]
    return " OR ".join(quoted)


def _clean(text: str) -> str:
    """NFC-normalised, so a query typed as "a" + combining ring finds "å" in the index, with
    unsafe characters replaced by spaces."""
    safe = "".join(_safe_char(char) for char in text)
    return unicodedata.normalize("NFC", safe)


def _safe_char(char: str) -> str:
    """A space for a control character or a lone surrogate. A lone surrogate can't be
    encoded as UTF-8, so it would fail before reaching SQLite."""
    if unicodedata.category(char) in UNSAFE_CATEGORIES:
        return " "
    return char


def _is_searchable(word: str) -> bool:
    """True when the word has a letter or a digit. Punctuation alone has no token to match."""
    return any(char.isalnum() for char in word)


def _quote(word: str) -> str:
    """Wrap the word in double quotes, doubling any quote inside it, as FTS5 expects."""
    escaped = word.replace('"', '""')
    return f'"{escaped}"'
