import pytest
from canvas_eval.components import Components, load_components


def test_launch_flags_mirror_switches():
    c = Components(
        label="browse-hybrid-graph", browse=True, literal=True, semantic=True, graph=True
    )
    launch = c.launch()
    assert launch is not None and launch.command == "canvas-mcp"
    assert launch.args == ["serve", "--browse", "--literal", "--semantic", "--graph"]
    assert c.key == "browse+literal+semantic+graph" and c.name == "browse-hybrid-graph"


def test_all_off_means_no_server():
    c = Components()
    assert c.launch() is None and c.key == "none"


def test_graph_needs_search():
    with pytest.raises(ValueError, match="graph"):
        Components(browse=True, graph=True)


def test_configs_load():
    from pathlib import Path

    configs = Path(__file__).parents[1] / "configs" / "components"
    loaded = {p.stem: load_components(p) for p in configs.glob("*.yaml")}
    assert loaded["browse-hybrid"].launch().args == [
        "serve",
        "--browse",
        "--literal",
        "--semantic",
        "--no-graph",
    ]
    assert loaded["baseline"].launch() is None
