"""The search index: one SQLite file per data directory (search-plan.md, step 3)."""

from pathlib import Path

FILENAME = "search.db"


def db_path(data_dir: Path) -> Path:
    return data_dir / FILENAME
