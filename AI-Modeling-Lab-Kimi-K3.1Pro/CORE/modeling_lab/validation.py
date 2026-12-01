from __future__ import annotations

from typing import Any, Callable
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, TimeSeriesSplit


def regression_metrics(y_true: Any, y_pred: Any) -> dict[str, float]:
    y, p = np.asarray(y_true, dtype=float), np.asarray(y_pred, dtype=float)
    if y.shape != p.shape or y.size == 0 or not np.isfinite(y).all() or not np.isfinite(p).all():
        raise ValueError("真实值和预测值必须为等长、非空、有限数值")
    return {
        "MAE": float(mean_absolute_error(y, p)),
        "RMSE": float(mean_squared_error(y, p) ** 0.5),
        "R2": float(r2_score(y, p)) if y.size > 1 else float("nan"),
    }


def cross_validate_regressor(model_factory: Callable[[], Any], X: Any, y: Any, folds: int = 5, time_series: bool = False) -> pd.DataFrame:
    X, y = np.asarray(X, dtype=float), np.asarray(y, dtype=float)
    if len(X) != len(y) or len(X) < folds:
        raise ValueError("样本数不足或 X/y 长度不同")
    splitter = TimeSeriesSplit(n_splits=folds) if time_series else KFold(n_splits=folds, shuffle=True, random_state=42)
    rows = []
    for fold, (train, test) in enumerate(splitter.split(X), 1):
        model = model_factory()
        model.fit(X[train], y[train])
        rows.append({"fold": fold, "train_size": len(train), "test_size": len(test), **regression_metrics(y[test], model.predict(X[test]))})
    return pd.DataFrame(rows)


def one_at_a_time_sensitivity(baseline: dict[str, float], evaluate: Callable[[dict[str, float]], float], changes: tuple[float, ...] = (-0.1, 0.1)) -> pd.DataFrame:
    """每次只扰动一个参数；输出相对变化，不假装这是全局敏感度。"""
    base_value = float(evaluate(dict(baseline)))
    if not np.isfinite(base_value):
        raise ValueError("基线输出不是有限数")
    rows = []
    for name, value in baseline.items():
        for change in changes:
            params = dict(baseline)
            params[name] = float(value) * (1 + change)
            output = float(evaluate(params))
            denominator = abs(base_value) if abs(base_value) > 1e-12 else np.nan
            rows.append({
                "parameter": name, "parameter_change": change, "baseline_output": base_value,
                "perturbed_output": output, "relative_output_change": (output - base_value) / denominator,
            })
    return pd.DataFrame(rows)


def monte_carlo_robustness(baseline: dict[str, float], evaluate: Callable[[dict[str, float]], float], relative_std: float = 0.05, n: int = 200, seed: int = 42) -> dict[str, Any]:
    if n < 2 or relative_std < 0:
        raise ValueError("n 至少为 2，relative_std 不能为负")
    rng = np.random.default_rng(seed)
    outputs = []
    for _ in range(n):
        params = {k: float(v) * (1 + rng.normal(0, relative_std)) for k, v in baseline.items()}
        outputs.append(float(evaluate(params)))
    values = np.asarray(outputs)
    return {
        "n": n, "seed": seed, "relative_std": relative_std,
        "mean": float(values.mean()), "std": float(values.std(ddof=1)),
        "p05": float(np.quantile(values, 0.05)), "p50": float(np.quantile(values, 0.5)),
        "p95": float(np.quantile(values, 0.95)), "all_finite": bool(np.isfinite(values).all()),
        "samples": outputs,
    }


def assert_close(actual: float, expected: float, atol: float = 1e-8, rtol: float = 1e-6) -> None:
    if not np.isclose(actual, expected, atol=atol, rtol=rtol):
        raise AssertionError(f"数值不符：actual={actual}, expected={expected}, atol={atol}, rtol={rtol}")
