"""The manifest in search.db's meta table (search-plan.md, step 3)."""

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from canvas_mcp.config import Settings
from canvas_mcp.index.manifest import (
    IndexMismatchError,
    Manifest,
    check_manifest,
    indexed_at,
    indexed_at_meta,
)
from canvas_mcp.index.store.store import ChunkStore
from index_fakes import FakeEmbedder


@pytest.fixture
def manifest() -> Manifest:
    settings = Settings(_env_file=None, base_url="https://canvas.test", course_id="7")
    return Manifest.for_settings(settings, "fake:words", 16)


@pytest.fixture
def store(tmp_path: Path) -> ChunkStore:
    return ChunkStore.writer(tmp_path / "search.db", FakeEmbedder.dim)


def test_an_empty_index_is_refused(store: ChunkStore, manifest: Manifest) -> None:
    with pytest.raises(IndexMismatchError, match="empty"):
        check_manifest(store.read_meta(), manifest)


def test_the_same_settings_pass(store: ChunkStore, manifest: Manifest) -> None:
    store.write_meta(manifest.as_meta())

    check_manifest(store.read_meta(), manifest)


@pytest.mark.parametrize(
    "change",
    [
        {"schema_version": 0},
        {"chunker": "fixed"},
        {"chunk_tokens": 300},
        {"browse_max_chars": 5000},
        {"base_url": "https://other.canvas"},
        {"embedder": "local:other-model"},
        {"dim": 8},
    ],
)
def test_other_settings_are_refused_with_the_rebuild_hint(
    store: ChunkStore, manifest: Manifest, change: dict[str, object]
) -> None:
    store.write_meta(replace(manifest, **change).as_meta())

    with pytest.raises(IndexMismatchError, match="--rebuild") as error:
        check_manifest(store.read_meta(), manifest)

    assert next(iter(change)) in str(error.value)
    assert "/" not in str(error.value).replace("https://", "")  # no paths


def test_an_unknown_dimension_is_not_checked(store: ChunkStore, manifest: Manifest) -> None:
    store.write_meta(manifest.as_meta())

    check_manifest(store.read_meta(), replace(manifest, dim=None))


def test_an_unknown_dimension_is_not_written(manifest: Manifest) -> None:
    assert "dim" not in replace(manifest, dim=None).as_meta()


def test_indexed_at_is_kept_per_course(store: ChunkStore) -> None:
    when = datetime(2026, 12, 17, 9, 30, tzinfo=UTC)
    store.write_meta(indexed_at_meta("7", when))
    store.write_meta(indexed_at_meta("8"))

    meta = store.read_meta()
    assert indexed_at(meta, "7") == when
    assert indexed_at(meta, "8") is not None
    assert indexed_at(meta, "9") is None


def test_writing_meta_keeps_other_keys(store: ChunkStore, manifest: Manifest) -> None:
    store.write_meta(manifest.as_meta())
    store.write_meta(indexed_at_meta("7"))

    check_manifest(store.read_meta(), manifest)


def test_recreate_clears_the_manifest(store: ChunkStore, manifest: Manifest) -> None:
    store.write_meta(manifest.as_meta())
    store.recreate()

    assert store.read_meta() == {}
