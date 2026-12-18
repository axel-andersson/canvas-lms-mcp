"""What built the index, kept in search.db's meta table, so a config change can't silently
mix chunks built different ways. Written by `canvas-mcp index`, checked before indexing and
before searching. The fix for a mismatch is always `canvas-mcp index --rebuild`.

base_url is recorded because course ids are unique only within one Canvas instance. The
embedder is recorded for every setup, literal included, because the chunker counts tokens with
its tokenizer. Its dimension is known only once the model is loaded: an expected manifest
without one doesn't check it, so a literal search never loads the model.
Messages name settings, never paths: the searcher passes them on to the agent.
"""

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from canvas_mcp.config import Settings
from canvas_mcp.index.store.schema import SCHEMA_VERSION

REBUILD_HINT = "Run `canvas-mcp index --rebuild`."


class IndexMismatchError(RuntimeError):
    pass


@dataclass(frozen=True)
class Manifest:
    schema_version: int
    chunker: str
    chunk_tokens: int
    browse_max_chars: int  # parts are numbered with browse's budget
    base_url: str
    embedder: str  # the embedder's id, e.g. "local:intfloat/multilingual-e5-small"
    dim: int | None  # vector dimension; None: not checked

    @classmethod
    def for_settings(cls, settings: Settings, embedder: str, dim: int | None = None) -> "Manifest":
        return cls(
            schema_version=SCHEMA_VERSION,
            chunker=settings.chunker,
            chunk_tokens=settings.chunk_tokens,
            browse_max_chars=settings.browse_max_chars,
            base_url=settings.base_url,
            embedder=embedder,
            dim=dim,
        )

    def as_meta(self) -> dict[str, str]:
        """The fields as meta entries. A field that is None is left out, so it is neither
        written nor checked."""
        return {key: str(value) for key, value in asdict(self).items() if value is not None}


def check_manifest(meta: Mapping[str, str], expected: Manifest) -> None:
    """Raise IndexMismatchError if nothing has been indexed yet, or the index was built with
    other settings than `expected`."""
    if "schema_version" not in meta:
        raise IndexMismatchError("The search index is empty. Run `canvas-mcp index`.")

    differences = [
        f"{key} {meta.get(key)!r} (config: {value!r})"
        for key, value in expected.as_meta().items()
        if meta.get(key) != value
    ]

    if differences:
        raise IndexMismatchError(
            f"The search index was built with other settings: {'; '.join(differences)}. "
            f"{REBUILD_HINT}"
        )


def indexed_at_meta(course_id: str, when: datetime | None = None) -> dict[str, str]:
    """The meta entry recording that `course_id` was indexed at `when` (default: now)."""
    moment = when or datetime.now(UTC)
    return {_indexed_at_key(course_id): moment.isoformat()}


def indexed_at(meta: Mapping[str, str], course_id: str) -> datetime | None:
    value = meta.get(_indexed_at_key(course_id))
    return datetime.fromisoformat(value) if value else None


def _indexed_at_key(course_id: str) -> str:
    return f"indexed_at:{course_id}"
