from pathlib import Path

from canvas_eval.dataset import load_questions

DATASETS = Path(__file__).parents[1] / "datasets"


def test_example_dataset_loads():
    assert load_questions(DATASETS / "example.jsonl")
