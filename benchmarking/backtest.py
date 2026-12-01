"""Evaluate daily sales forecasts using rolling cutoffs."""

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import date
from math import fsum, isfinite
from pathlib import Path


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


def evaluate(
    observations: list[Observation],
    first_cutoff: date,
    last_cutoff: date,
    horizon: int,
) -> dict[str, int | float | None]:
    """Evaluate a last-observation forecast on consecutive daily observations."""
    if horizon < 1:
        raise ValueError("horizon must be at least one day")
    if not observations:
        raise ValueError("at least one observation is required")
    start = (first_cutoff - observations[0].day).days
    end = (last_cutoff - observations[0].day).days
    if not 0 <= start <= end < len(observations) - horizon:
        raise ValueError("cutoffs must be ordered and leave a full horizon in the data")

    errors = []
    actuals = []
    for cutoff in range(start, end + 1):
        prediction = observations[cutoff].value
        for lead in range(1, horizon + 1):
            actual = observations[cutoff + lead].value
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
    args = parser.parse_args()
    try:
        results = evaluate(read_daily(args.csv), args.first_cutoff, args.last_cutoff, args.horizon)
    except (OSError, ValueError, OverflowError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
