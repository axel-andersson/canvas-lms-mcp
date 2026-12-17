from pathlib import Path

import pytest
from canvas_mcp.config import Settings
from pydantic import ValidationError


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


@pytest.mark.parametrize(
    "setting", [{"search_k": 0}, {"search_k": 51}, {"search_n": 0}, {"search_n": 201}]
)
def test_search_sizes_out_of_range_are_refused(setting: dict[str, int]) -> None:
    with pytest.raises(ValidationError):
        _settings(**setting)
