from pathlib import Path

import pytest
from canvas_mcp.config import Settings


def _settings(**values: object) -> Settings:
    return Settings(_env_file=None, base_url="https://canvas.test", course_id="1", **values)


def test_data_dir_defaults_to_an_absolute_app_data_folder() -> None:
    data_dir = _settings().data_dir

    assert data_dir.is_absolute()
    assert data_dir.name == "canvas-mcp"


def test_relative_data_dir_is_resolved_against_the_start_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CANVAS_DATA_DIR", "data")

    assert _settings().data_dir == tmp_path.resolve() / "data"
