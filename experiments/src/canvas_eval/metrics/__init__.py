from canvas_eval.metrics.base import Metric
from canvas_eval.metrics.basic import Accuracy, MeanTokens, MeanTurns

__all__ = ["DEFAULT_METRICS", "Metric"]

DEFAULT_METRICS: list[Metric] = [Accuracy(), MeanTokens(), MeanTurns()]
