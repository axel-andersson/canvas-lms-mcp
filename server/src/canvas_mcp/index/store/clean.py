"""What the store writes: NFC-normalised text without control characters, so the text and
the queries from fts.to_match use the same form of every letter."""

import unicodedata

KEPT_CONTROLS = ("\n", "\t")


def clean_text(text: str) -> str:
    """NFC, with control characters other than newline and tab removed."""
    kept = "".join(char for char in text if _is_kept(char))
    return unicodedata.normalize("NFC", kept)


def clean_line(text: str | None) -> str | None:
    """`clean_text` with all whitespace collapsed to single spaces: for titles, labels and
    URLs, which are shown on one line."""
    if text is None:
        return None

    return " ".join(clean_text(text).split())


def _is_kept(char: str) -> bool:
    """False for control characters and lone surrogates; newline and tab are kept."""
    if char in KEPT_CONTROLS:
        return True
    return unicodedata.category(char) not in ("Cc", "Cs")
