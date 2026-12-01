from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import NonlinearConstraint, differential_evolution, least_squares, minimize

ZONE_LENGTH = 30.5
GAP_LENGTH = 5.0
FRONT_LENGTH = 25.0
ZONE_PITCH = ZONE_LENGTH + GAP_LENGTH
ZONE_STARTS = FRONT_LENGTH + np.arange(11) * ZONE_PITCH
ZONE_ENDS = ZONE_STARTS + ZONE_LENGTH
TOTAL_LENGTH = ZONE_ENDS[-1] + FRONT_LENGTH
BASE_SETTINGS = np.array([175.] * 5 + [195., 235.] + [255.] * 2 + [25.] * 2)
_AMBIENT_POSITIONS = np.r_[0.0, np.column_stack((ZONE_STARTS, ZONE_ENDS)).ravel(), TOTAL_LENGTH]
_RATE_BREAKS = np.r_[FRONT_LENGTH, ZONE_STARTS[[5, 7, 9, 10]]]


def zone_at(x: float) -> int:
    """0=炉前，1~11=小温区，12=间隙，13=炉后；仅用于定位。"""
    if x < FRONT_LENGTH:
        return 0
    if x > ZONE_ENDS[-1]:
        return 13
    for i, (start, end) in enumerate(zip(ZONE_STARTS, ZONE_ENDS), 1):
        if start <= x <= end:
            return i
    return 12


def _ambient_profile(positions: np.ndarray | float, settings: np.ndarray) -> np.ndarray:
    temperatures = np.r_[25.0, np.repeat(settings, 2), 25.0]
    profile = np.interp(positions, _AMBIENT_POSITIONS, temperatures)
    # 热区与第一冷却区的间隙保留热区设定值，到冷却区入口才切换。
    hot_gap = (positions > ZONE_ENDS[8]) & (positions < ZONE_STARTS[9])
    return np.where(hot_gap, settings[8], profile)


def ambient(x: float, settings: np.ndarray) -> float:
    """分段环境温度，保留炉体范围外的线性外推。"""
    settings = np.asarray(settings, dtype=float)
    if x < 0:
        return 25.0 + (settings[0] - 25.0) * x / FRONT_LENGTH
    if x > TOTAL_LENGTH:
        return settings[-1] + (25.0 - settings[-1]) * (x - ZONE_ENDS[-1]) / FRONT_LENGTH
    return float(_ambient_profile(x, settings))


def rate_group(x: float) -> int:
    return int(np.searchsorted(_RATE_BREAKS, x, side="right"))


@dataclass
class FurnaceModel:
    rates: np.ndarray
    dt: float = 0.25

    def simulate(self, speed_cm_min: float, settings: np.ndarray, dt: float | None = None) -> pd.DataFrame:
        step = float(dt or self.dt)
        speed_cm_s = speed_cm_min / 60.0
        end_time = TOTAL_LENGTH / speed_cm_s
        times = np.arange(0.0, end_time + step * 0.5, step)
        temperatures = np.empty(len(times))
        positions = times * speed_cm_s
        temperatures[0] = 25.0
        sample_positions = positions[:-1]
        settings = np.asarray(settings, dtype=float)
        environments = _ambient_profile(sample_positions, settings)
        rate_groups = np.searchsorted(_RATE_BREAKS, sample_positions, side="right")
        decays = np.exp(-np.asarray(self.rates, dtype=float) * step)[rate_groups]
        for i, (environment, decay) in enumerate(zip(environments, decays, strict=True), start=1):
            temperatures[i] = environment + (temperatures[i - 1] - environment) * decay
        return pd.DataFrame({"time_s": times, "position_cm": positions, "temperature_C": temperatures})

    def predict_at(self, times: np.ndarray, speed: float, settings: np.ndarray) -> np.ndarray:
        frame = self.simulate(speed, settings)
        return np.interp(times, frame.time_s, frame.temperature_C)


def read_calibration_data(source: str | Path) -> pd.DataFrame:
    path = Path(source)
    if path.suffix.lower() == ".xlsx":
        data = pd.read_excel(path, engine="openpyxl")
    else:
        data = pd.read_csv(path)
    if data.shape[1] != 2 or len(data) < 2:
        raise ValueError("炉温标定需要时间和温度两列，且至少包含两条观测")
    values = data.to_numpy(dtype=float)
    if not np.isfinite(values).all() or np.any(np.diff(values[:, 0]) <= 0):
        raise ValueError("炉温标定观测必须是有限数值，时间必须严格递增")
    return pd.DataFrame(values, columns=["time_s", "observed_C"])


def fit_furnace(data_csv: str | Path | pd.DataFrame) -> tuple[FurnaceModel, dict]:
    data = data_csv if isinstance(data_csv, pd.DataFrame) else read_calibration_data(data_csv)
    observed_t = data.iloc[:, 0].to_numpy(float)
    observed_temp = data.iloc[:, 1].to_numpy(float)

    def residual(log_rates: np.ndarray) -> np.ndarray:
        model = FurnaceModel(np.exp(log_rates), dt=0.5)
        return model.predict_at(observed_t, 70.0, BASE_SETTINGS) - observed_temp

    fit = least_squares(residual, np.log([0.005, 0.02, 0.02, 0.02, 0.008, 0.01]), bounds=(np.log([1e-4] * 6), np.log([0.5] * 6)), max_nfev=120, ftol=1e-10, xtol=1e-10, gtol=1e-10)
    model = FurnaceModel(np.exp(fit.x), dt=0.25)
    errors = model.predict_at(observed_t, 70.0, BASE_SETTINGS) - observed_temp
    metrics = {"rates_s^-1": model.rates.tolist(), "RMSE_C": float(np.sqrt(np.mean(errors ** 2))), "MAE_C": float(np.mean(np.abs(errors))), "max_abs_error_C": float(np.max(np.abs(errors))), "optimizer_success": bool(fit.success), "optimizer_message": fit.message, "nfev": int(fit.nfev)}
    return model, metrics


def _crossings(times: np.ndarray, values: np.ndarray, level: float) -> list[float]:
    indices = np.where((values[:-1] - level) * (values[1:] - level) <= 0)[0]
    result = []
    for i in indices:
        if values[i] == level and i > 0 and (values[i - 1] - level) * (values[i] - level) <= 0:
            continue
        denominator = values[i + 1] - values[i]
        ratio = 0.0 if denominator == 0 else (level - values[i]) / denominator
        result.append(float(times[i] + ratio * (times[i + 1] - times[i])))
    return result


def _above_threshold(times: np.ndarray, values: np.ndarray, level: float) -> tuple[np.ndarray, np.ndarray]:
    """Duration and excess area per segment of a piecewise-linear curve."""
    offsets = values - level
    left, right = offsets[:-1], offsets[1:]
    above = offsets > 0
    crossing = above[:-1] ^ above[1:]
    durations = np.diff(times)
    durations[~(above[:-1] | above[1:])] = 0.0
    excess = np.maximum(left, 0) + np.maximum(right, 0)
    durations[crossing] *= excess[crossing] / np.abs(right[crossing] - left[crossing])
    return durations, durations * excess / 2


def curve_metrics(curve: pd.DataFrame) -> dict[str, float | bool | list[float]]:
    t = curve.time_s.to_numpy(float)
    temp = curve.temperature_C.to_numpy(float)
    slopes = np.gradient(temp, t)
    peak_index = int(np.argmax(temp))
    peak_time = float(t[peak_index])
    c150 = _crossings(t[:peak_index + 1], temp[:peak_index + 1], 150.0)
    c190 = _crossings(t[:peak_index + 1], temp[:peak_index + 1], 190.0)
    c217 = _crossings(t, temp, 217.0)
    soak = float(c190[0] - c150[0]) if c150 and c190 else 0.0
    durations, areas = _above_threshold(t, temp, 217.0)
    above217 = float(durations.sum())
    area = float(areas[:peak_index].sum())
    left_crossing = max((crossing for crossing in c217 if crossing <= peak_time), default=t[0])
    right_crossing = min((crossing for crossing in c217 if crossing >= peak_time), default=t[-1])
    left_duration = peak_time - left_crossing if temp[peak_index] > 217.0 else 0.0
    right_duration = right_crossing - peak_time if temp[peak_index] > 217.0 else 0.0
    common = min(left_duration, right_duration)
    if common > 0:
        tau = np.linspace(0.0, common, 501)
        left = np.interp(peak_time - tau, t, temp)
        right = np.interp(peak_time + tau, t, temp)
        symmetry_area = float(np.trapezoid(np.abs(left - right), tau))
        symmetry_rmse = float(np.sqrt(np.mean((left - right) ** 2)))
    else:
        symmetry_area = float("inf")
        symmetry_rmse = float("inf")
    metrics = {
        "max_rising_slope_C_s": float(np.max(slopes[:peak_index + 1])),
        "min_falling_slope_C_s": float(np.min(slopes[peak_index:])),
        "rising_150_190_time_s": soak,
        "above_217_time_s": above217,
        "peak_temperature_C": float(temp[peak_index]),
        "peak_time_s": peak_time,
        "area_217_to_peak_C_s": area,
        "symmetry_area_C_s": symmetry_area,
        "symmetry_RMSE_C": symmetry_rmse,
        "crossings_217_s": c217,
    }
    metrics["process_feasible"] = bool(
        0 <= metrics["max_rising_slope_C_s"] <= 3
        and -3 <= metrics["min_falling_slope_C_s"] <= 0
        and 60 - 1e-8 <= soak <= 120 + 1e-8 and 40 - 1e-8 <= above217 <= 90 + 1e-8
        and 240 - 1e-6 <= metrics["peak_temperature_C"] <= 250 + 1e-6
    )
    return metrics


def settings_from_vector(x: np.ndarray) -> np.ndarray:
    return np.array([x[0]] * 5 + [x[1], x[2]] + [x[3]] * 2 + [25.] * 2)


def optimize_curve(model: FurnaceModel, kind: str, seed: int = 20261201, maxiter: int = 45) -> tuple[np.ndarray, pd.DataFrame, dict, object]:
    bounds = [(165., 185.), (185., 205.), (225., 245.), (245., 265.), (65., 100.)]
    cache: dict[tuple[float, ...], tuple[pd.DataFrame, dict]] = {}

    def evaluate(x: np.ndarray) -> tuple[pd.DataFrame, dict]:
        key = tuple(np.round(x, 10))
        if key not in cache:
            curve = model.simulate(float(x[4]), settings_from_vector(x), dt=0.25)
            cache[key] = (curve, curve_metrics(curve))
        return cache[key]

    def constraints(x: np.ndarray) -> np.ndarray:
        m = evaluate(x)[1]
        return np.array([m["max_rising_slope_C_s"], m["min_falling_slope_C_s"], m["rising_150_190_time_s"], m["above_217_time_s"], m["peak_temperature_C"]])

    def objective(x: np.ndarray) -> float:
        m = evaluate(x)[1]
        if kind == "area":
            value = float(m["area_217_to_peak_C_s"])
        elif kind == "symmetry":
            value = float(m["area_217_to_peak_C_s"] + m["symmetry_area_C_s"])
        else:
            raise ValueError(kind)
        return value if np.isfinite(value) else 1e6

    nonlinear = NonlinearConstraint(constraints, [0., -3., 60., 40., 240.], [3., 0., 120., 90., 250.])
    result = differential_evolution(objective, bounds, constraints=(nonlinear,), seed=seed, maxiter=maxiter, popsize=12, tol=0.003, polish=False, updating="immediate", workers=1)
    lower = np.array([0., -3., 60., 40., 240.])
    upper = np.array([3., 0., 120., 90., 250.])
    local = minimize(objective, result.x, method="SLSQP", bounds=bounds,
                     constraints={"type": "ineq", "fun": lambda x: np.r_[constraints(x) - lower, upper - constraints(x)]},
                     options={"maxiter": 120, "ftol": 1e-9})
    best_x = result.x
    if np.all(constraints(local.x) >= lower - 1e-5) and np.all(constraints(local.x) <= upper + 1e-5) and objective(local.x) <= objective(best_x):
        best_x = local.x
    result["local_success"] = bool(local.success)
    result["local_message"] = str(local.message)
    result["local_nfev"] = int(local.nfev)
    result["best_x_after_polish"] = best_x
    curve, metrics = evaluate(best_x)
    result.x = best_x
    result.fun = objective(best_x)
    return best_x, curve, metrics, result
