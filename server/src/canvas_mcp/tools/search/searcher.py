"""Answers a search query from the index. Rankings arrive in later steps of
docs/design/search-plan.md: literal (3), semantic (5), both fused (6)."""

from canvas_mcp.config import Settings
from canvas_mcp.index.store import db_path
from canvas_mcp.tools.session import Session

NO_INDEX = (
    "Search is not available: the search index has not been built. The user can build it "
    "with `canvas-mcp index`."
)


class Searcher:
    def __init__(self, settings: Settings, session: Session) -> None:
        self.settings = settings
        self.session = session

    @property
    def has_index(self) -> bool:
        return db_path(self.settings.data_dir).exists()

    def search(self, query: str, course: str | None = None) -> str:
        if not self.has_index:
            return NO_INDEX
        raise NotImplementedError("literal ranking: search-plan.md, step 3")
