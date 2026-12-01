import numpy as np
import pytest
from sklearn.linear_model import LinearRegression
from modeling_lab.validation import regression_metrics, cross_validate_regressor, one_at_a_time_sensitivity, monte_carlo_robustness


def test_regression_metrics_perfect():
    result = regression_metrics([1, 2, 3], [1, 2, 3])
    assert result["RMSE"] == pytest.approx(0)
    assert result["R2"] == pytest.approx(1)


def test_cross_validation_shapes():
    X = np.arange(20).reshape(-1, 1)
    y = 2 * X[:, 0] + 1
    frame = cross_validate_regressor(LinearRegression, X, y, folds=4)
    assert len(frame) == 4
    assert frame["RMSE"].max() < 1e-10


def test_sensitivity_and_robustness_reproducible():
    f = lambda p: p["a"] * p["b"]
    table = one_at_a_time_sensitivity({"a": 2.0, "b": 3.0}, f)
    assert len(table) == 4
    a = monte_carlo_robustness({"a": 2.0}, lambda p: p["a"], n=20, seed=7)
    b = monte_carlo_robustness({"a": 2.0}, lambda p: p["a"], n=20, seed=7)
    assert a == b
