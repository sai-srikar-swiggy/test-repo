"""
Lightweight experiment tracker backed by MLflow (optional) or plain DB.
Tracks strategy experiments, parameter sets, and result comparisons.
"""

from datetime import datetime, timezone
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)

_MLFLOW_AVAILABLE = False
try:
    import mlflow
    _MLFLOW_AVAILABLE = True
except ImportError:
    pass


class ExperimentTracker:
    """
    Thin wrapper that logs to MLflow if available, otherwise to structured logs.
    """

    def __init__(self, experiment_name: str, use_mlflow: bool = True) -> None:
        self.experiment_name = experiment_name
        self.use_mlflow = use_mlflow and _MLFLOW_AVAILABLE
        self._active_run = None

        if self.use_mlflow:
            try:
                mlflow.set_experiment(experiment_name)
                logger.info("MLflow experiment set", name=experiment_name)
            except Exception as e:
                logger.warning("MLflow unavailable, falling back to logging", error=str(e))
                self.use_mlflow = False

    def start_run(self, run_name: str | None = None, tags: dict | None = None) -> "ExperimentTracker":
        if self.use_mlflow:
            self._active_run = mlflow.start_run(run_name=run_name, tags=tags)
        logger.info("Experiment run started", run=run_name, experiment=self.experiment_name)
        return self

    def log_params(self, params: dict[str, Any]) -> None:
        if self.use_mlflow and self._active_run:
            mlflow.log_params(params)
        logger.info("Experiment params", **params)

    def log_metrics(self, metrics: dict[str, float], step: int | None = None) -> None:
        if self.use_mlflow and self._active_run:
            mlflow.log_metrics(metrics, step=step)
        logger.info("Experiment metrics", **{k: round(v, 4) for k, v in metrics.items()})

    def log_artifact(self, local_path: str) -> None:
        if self.use_mlflow and self._active_run:
            mlflow.log_artifact(local_path)

    def end_run(self) -> None:
        if self.use_mlflow and self._active_run:
            mlflow.end_run()
            self._active_run = None
        logger.info("Experiment run ended")

    def __enter__(self) -> "ExperimentTracker":
        return self

    def __exit__(self, *args) -> None:
        self.end_run()

    @staticmethod
    def log_backtest_result(
        tracker: "ExperimentTracker",
        params: dict,
        metrics: dict,
    ) -> None:
        """Convenience method to log a complete backtest result."""
        tracker.log_params(params)
        tracker.log_metrics({
            k: v for k, v in metrics.items()
            if isinstance(v, (int, float)) and not isinstance(v, bool)
        })
