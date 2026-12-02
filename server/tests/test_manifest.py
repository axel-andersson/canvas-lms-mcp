import pytest
from canvas_mcp.index.manifest import (
    IndexManifest,
    IndexMismatchError,
    check_manifest,
    write_manifest,
)


def test_missing_index_raises(tmp_path):
    with pytest.raises(IndexMismatchError, match="No index"):
        check_manifest(tmp_path, IndexManifest(embedder_id="a", dim=3, chunker="fixed"))


def test_matching_index_passes(tmp_path):
    write_manifest(tmp_path, IndexManifest(embedder_id="a", dim=3, chunker="fixed"))
    check_manifest(tmp_path, IndexManifest(embedder_id="a", dim=3, chunker="fixed"))


def test_other_embedder_raises(tmp_path):
    write_manifest(tmp_path, IndexManifest(embedder_id="a", dim=3, chunker="fixed"))
    with pytest.raises(IndexMismatchError, match="--rebuild"):
        check_manifest(tmp_path, IndexManifest(embedder_id="b", dim=3, chunker="fixed"))
