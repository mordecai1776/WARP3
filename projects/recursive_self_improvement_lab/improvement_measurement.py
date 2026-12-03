# WARP3/projects/recursive_self_improvement_lab/improvement_measurement.py
#
# ============================================================================
#  Pathway   : WARP3/projects/recursive_self_improvement_lab/improvement_measurement.py
#  Used by   : projects/recursive_self_improvement_lab/promotion_protocol.py.
#  Uses      : typing, time, sys, os, numpy, pandas.
#  Description:
#    measure capability, reliability, speed, cost, regression, calibration,
#    and generalization rather than self-reported progress
#  User intention:
#    measure capability, reliability, speed, cost, regression, calibration,
#    and generalization rather than self-reported progress (from stated)
# ============================================================================
from __future__ import annotations

from typing import Any, Protocol, Sequence, runtime_checkable
import time
import sys
import os
import numpy as np
import pandas as pd


@runtime_checkable
class Dataset(Protocol):
    """Protocol for benchmark datasets used in improvement measurement."""
    X: Any
    y: Any

    def load(self) -> None: ...
    def get_test_data(self) -> Any: ...
    def get_true_values(self) -> Any: ...
    def get_input_values(self) -> Any: ...
    def get_test_dataset(self) -> Any: ...
    def set_regression_metric(self, val: float) -> None: ...
    def get_regression_metric(self) -> float: ...


@runtime_checkable
class Model(Protocol):
    """Protocol for models evaluated in improvement measurement."""
    name: str
    classes_: Sequence[Any]

    def predict(self, X: Any) -> Any: ...
    def predict_proba(self, X: Any) -> Any: ...
    def measure_costs(self, dataset: Any) -> tuple[float, float]: ...


class ImprovementMeasurement:
    """
    Intention: Measure various aspects of model improvement across different datasets.
    """

    def __init__(self) -> None:
        self.capabilities: float = 0.0

    def measure_capability(self, model: Model, datasets: list[Dataset]) -> float:
        """
        Intention: Measure the capability of the model across different datasets.
        """
        capabilities = []
        for dataset in datasets:
            predictions = np.asarray(model.predict(dataset.X))
            true_y = np.asarray(dataset.y)
            accuracy = float(np.mean(predictions == true_y)) if len(true_y) > 0 else 0.0
            capabilities.append(accuracy)
        self.capabilities = float(np.mean(capabilities)) if capabilities else 0.0
        return self.capabilities

    def measure_reliability(self, model: Model, datasets: list[Dataset]) -> float:
        """
        Intention: Measure the reliability of the model across different datasets.
        """
        reliabilities = []
        for dataset in datasets:
            predictions = np.asarray(model.predict(dataset.X))
            true_y = np.asarray(dataset.y)
            total = len(true_y)
            if total == 0:
                reliabilities.append(0.0)
                continue
            accuracy = float(np.mean(predictions == true_y))
            # Cohen's kappa / empirical reliability: agreement adjusted for chance
            unique_classes, counts = np.unique(true_y, return_counts=True)
            p_e = float(np.sum((counts / total) ** 2)) if total > 0 else 0.0
            kappa = (accuracy - p_e) / (1.0 - p_e) if (1.0 - p_e) > 1e-9 else accuracy
            reliabilities.append(float(kappa))

        mean_reliability = float(np.mean(reliabilities)) if reliabilities else 0.0
        return mean_reliability

    def measure_speed(self, model: Model, datasets: list[Dataset]) -> pd.DataFrame:
        """
        Intention: Measure the speed of the model across different datasets.
        """
        speeds = []
        for dataset in datasets:
            dataset.load()
            test_data = dataset.get_test_data()
            start_time = time.time()
            predictions = model.predict(test_data)
            end_time = time.time()
            count = len(predictions) if hasattr(predictions, "__len__") else 1
            speed = (end_time - start_time) / max(count, 1)
            speeds.append(speed)

        speeds_df = pd.DataFrame(speeds, columns=['Speed'], index=[f"Dataset_{i+1}" for i in range(len(datasets))])
        return speeds_df

    def measure_cost(self, model: Model, datasets: list[Dataset]) -> pd.DataFrame:
        """
        Intention: Measure the cost of the model across different datasets.
        """
        costs = []
        for dataset in datasets:
            train_cost, inference_cost = model.measure_costs(dataset)
            costs.append((train_cost, inference_cost))

        costs_df = pd.DataFrame(costs, columns=['train_cost', 'inference_cost'])
        return costs_df

    def measure_regression(self, model: Model, datasets: list[Dataset]) -> list[float]:
        """
        Intention: Measure the regression of the model across different datasets.
        """
        for dataset in datasets:
            true_values = np.asarray(dataset.get_true_values())
            predicted_values = np.asarray(model.predict(dataset.get_input_values()))
            mse = float(np.mean((true_values - predicted_values) ** 2)) if len(true_values) > 0 else 0.0
            dataset.set_regression_metric(mse)

        return [dataset.get_regression_metric() for dataset in datasets]

    def measure_calibration(self, model: Model, datasets: list[Dataset]) -> float:
        """
        Intention: Measure the calibration of the model across different datasets.
        """
        calibration_results = []
        for dataset in datasets:
            test_dataset = dataset.get_test_dataset()
            predicted_probabilities = np.asarray([model.predict_proba(x)[0] for x in test_dataset.X])

            calibration_errors = []
            for i in range(len(model.classes_)):
                class_indices = np.where(test_dataset.y[:, i] == 1)[0]
                if len(class_indices) == 0:
                    continue
                class_probabilities = predicted_probabilities[class_indices, i]
                class_truths = test_dataset.y[class_indices, i]
                calibration_errors.append(float(np.mean(np.abs(class_probabilities - class_truths))))

            calibration_error = float(np.mean(calibration_errors)) if calibration_errors else 0.0
            calibration_results.append(calibration_error)

        overall_calibration_error = float(np.mean(calibration_results)) if calibration_results else 0.0
        return overall_calibration_error

    def measure_generalization(self, model: Model, datasets: list[Dataset]) -> dict[str, float]:
        """
        Intention: Measure the generalization of the model across different datasets.
        """
        performance_scores = []
        for dataset in datasets:
            predictions = np.asarray(model.predict(dataset.X))
            true_labels = np.asarray(dataset.y)
            accuracy = float(np.mean(predictions == true_labels)) if len(true_labels) > 0 else 0.0
            performance_scores.append(accuracy)

        avg_performance = float(np.mean(performance_scores)) if performance_scores else 0.0
        perf_std_dev = float(np.std(performance_scores)) if performance_scores else 0.0

        return {
            "average_performance": avg_performance,
            "performance_std_dev": perf_std_dev,
            "scores": performance_scores,
        }