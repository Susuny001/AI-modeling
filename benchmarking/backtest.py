"""Evaluate daily sales forecasts using rolling cutoffs."""

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import date
from math import fsum, isfinite
from pathlib import Path
from statistics import fmean


LOOKBACK = {"last": 1, "weekday": 7, "mean7": 7}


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
        values.append(row.value)
    errors = []
    actuals = []
    for cutoff in range(start, end + 1):
        history = values[cutoff + 1 - lookback:cutoff + 1]
        predictions = forecast(history, horizon, method)
        future = values[cutoff + 1:cutoff + 1 + horizon]
        for actual, prediction in zip(future, predictions, strict=True):
            actuals.append(actual)
            errors.append(abs(actual - prediction))
    total_error = fsum(errors)
    total_actual = fsum(actuals)
    return {
        "windows": end - start + 1,
        "predictions": len(errors),
        "mae": total_error / len(errors),
        "wape": total_error / total_actual if total_actual else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="input CSV with date,value columns")
    parser.add_argument("--first-cutoff", required=True, type=parse_day)
    parser.add_argument("--last-cutoff", required=True, type=parse_day)
    parser.add_argument("--horizon", type=int, default=7)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--method", choices=LOOKBACK, default="last")
    selection.add_argument("--compare", action="store_true", help="compare all methods on the same dates")
    args = parser.parse_args()
    try:
        observations = read_daily(args.csv)
        window = (observations, args.first_cutoff, args.last_cutoff, args.horizon)
        if args.compare:
            results = {method: evaluate(*window, method=method) for method in LOOKBACK}
        else:
            results = evaluate(*window, method=args.method)
    except (OSError, ValueError, OverflowError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
