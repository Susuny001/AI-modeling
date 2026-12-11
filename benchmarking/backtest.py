"""Evaluate daily sales forecasts using rolling cutoffs."""

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import date
from itertools import chain
from math import fsum, isfinite
from operator import sub
from pathlib import Path
from statistics import fmean, median


COMPARE_METHODS = ("last", "weekday", "mean7")
LOOKBACK = {"last": 1, "weekday": 7, "mean7": 7, "weekday-median3": 21}


@dataclass(frozen=True)
class Observation:
    day: date
    value: float


def parse_day(value: str) -> date:
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError(f"expected a date in YYYY-MM-DD format: {value!r}")
    return day


def read_daily(path: Path) -> list[Observation]:
    observations = []
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        if next(reader, None) != ["date", "value"]:
            raise ValueError("CSV header must be date,value")
        for line, row in enumerate(reader, start=2):
            if len(row) != 2:
                raise ValueError(f"row {line}: expected a date and a value")
            try:
                day = parse_day(row[0])
                value = float(row[1])
            except ValueError as error:
                raise ValueError(f"row {line}: {error}") from error
            if not isfinite(value) or value < 0:
                raise ValueError(f"row {line}: expected a finite, nonnegative value")
            if observations and (day - observations[-1].day).days != 1:
                raise ValueError(f"row {line}: dates must be consecutive and ascending")
            observations.append(Observation(day, value))
    if not observations:
        raise ValueError("CSV has no observations")
    return observations


def forecast(history: list[float], horizon: int, method: str) -> list[float]:
    """Predict using only the observations supplied up to the cutoff."""
    if horizon < 1:
        raise ValueError("horizon must be at least one day")
    if method not in LOOKBACK:
        raise ValueError(f"unknown forecasting method: {method}")
    if len(history) < LOOKBACK[method]:
        raise ValueError(f"{method} requires at least {LOOKBACK[method]} daily sales values")
    return _forecast(history, horizon, method)


def _forecast(history: list[float], horizon: int, method: str) -> list[float]:
    """Forecast with validated method, horizon and history length."""
    if len(history) > 7 and method in ("weekday", "mean7"):
        history = history[-7:]
    if method == "weekday-median3":
        recent = history[-21:]
        week = [median(recent[i::7]) for i in range(7)]
        return [week[lead % 7] for lead in range(horizon)]
    if method == "weekday":
        return [history[lead % 7] for lead in range(horizon)]
    prediction = fmean(history) if method == "mean7" else history[-1]
    return [prediction] * horizon


def evaluate(
    observations: list[Observation],
    first_cutoff: date,
    last_cutoff: date,
    horizon: int,
    method: str = "last",
) -> dict[str, int | float | None]:
    """Evaluate a forecast method on consecutive daily observations."""
    if horizon < 1:
        raise ValueError("horizon must be at least one day")
    if not observations:
        raise ValueError("at least one observation is required")
    if method not in LOOKBACK:
        raise ValueError(f"unknown forecasting method: {method}")
    start = (first_cutoff - observations[0].day).days
    end = (last_cutoff - observations[0].day).days
    if not 0 <= start <= end < len(observations) - horizon:
        raise ValueError("cutoffs must be ordered and leave a full horizon in the data")
    lookback = LOOKBACK[method]
    if start < lookback - 1:
        raise ValueError(f"{method} requires {lookback} observations by the first cutoff")

    first_ordinal = observations[0].day.toordinal()
    values = []
    for offset, row in enumerate(observations):
        if row.day.toordinal() != first_ordinal + offset:
            raise ValueError("observation dates must be consecutive and ascending")
        if not isfinite(row.value) or row.value < 0:
            raise ValueError(f"observation for {row.day}: expected a finite, nonnegative value")
        values.append(row.value)
    cutoffs = range(start, end + 1)
    count = len(cutoffs) * horizon

    def absolute_errors():
        for cutoff in cutoffs:
            past = values[cutoff + 1 - lookback:cutoff + 1]
            predictions = _forecast(past, horizon, method)
            future = values[cutoff + 1:cutoff + 1 + horizon]
            for actual, prediction in zip(future, predictions, strict=True):
                yield abs(actual - prediction)

    # Keep fsum's original summation order without retaining every prediction.
    total_error = fsum(absolute_errors())
    total_actual = fsum(chain.from_iterable(
        values[c + 1:c + 1 + horizon] for c in cutoffs
    ))
    wape = total_error / total_actual if total_actual else None
    if wape is not None and not isfinite(wape):
        raise OverflowError("Overall WAPE exceeds the supported numeric range")
    return {
        "windows": len(cutoffs),
        "predictions": count,
        "mae": total_error / count,
        "wape": wape,
    }


def evaluate_by_horizon(
    observations: list[Observation], first_cutoff: date, last_cutoff: date,
    horizon: int, method: str = "last",
) -> dict:
    """Add one diagnostic row per forecast lead without storing the forecast matrix."""
    summary = evaluate(observations, first_cutoff, last_cutoff, horizon, method)
    # These are forecast periods, not history lengths: mean7 uses seven days
    # of history but issues one constant forecast for all leads at a cutoff.
    periods = {"last": 1, "weekday": 7, "mean7": 1, "weekday-median3": 7}
    if method not in periods:
        raise ValueError(f"per-horizon diagnostics unavailable for {method}")
    period = periods[method]
    values = [row.value for row in observations]
    start = (first_cutoff - observations[0].day).days
    cutoffs = range(start, start + (last_cutoff - first_cutoff).days + 1)
    lookback = LOOKBACK[method]
    # Group each cutoff's forecast by repeating slot, keeping cutoff order.
    columns = [[] for _ in range(period)]
    for cutoff in cutoffs:
        pattern = _forecast(values[cutoff + 1 - lookback:cutoff + 1], period, method)
        for column, prediction in zip(columns, pattern, strict=True):
            column.append(prediction)
    rows = []
    for lead in range(1, horizon + 1):
        slot = (lead - 1) % period
        actuals = values[cutoffs.start + lead:cutoffs.stop + lead]
        loss = fsum(map(abs, map(sub, actuals, columns[slot])))
        actual = fsum(actuals)
        wape = loss / actual if actual else None
        if wape is not None and not isfinite(wape):
            raise OverflowError(f"WAPE for lead {lead} exceeds the supported numeric range")
        rows.append({"lead_days": lead, "predictions": len(cutoffs),
                     "mae": loss / len(cutoffs), "wape": wape})
    return {**summary, "by_horizon": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="input CSV with date,value columns")
    parser.add_argument("--first-cutoff", required=True, type=parse_day)
    parser.add_argument("--last-cutoff", required=True, type=parse_day)
    parser.add_argument("--horizon", type=int, default=7)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--method", choices=LOOKBACK, default="last")
    selection.add_argument("--compare", action="store_true", help="compare the three standard baselines on the same dates")
    selection.add_argument("--all-methods", action="store_true", help="compare all registered methods on the same dates")
    parser.add_argument("--by-horizon", action="store_true", help="include MAE and WAPE for each forecast lead")
    args = parser.parse_args()
    try:
        observations = read_daily(args.csv)
        window = (observations, args.first_cutoff, args.last_cutoff, args.horizon)
        evaluator = evaluate_by_horizon if args.by_horizon else evaluate
        if args.compare or args.all_methods:
            methods = LOOKBACK if args.all_methods else COMPARE_METHODS
            results = {method: evaluator(*window, method=method) for method in methods}
        else:
            results = evaluator(*window, method=args.method)
    except (OSError, ValueError, OverflowError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
