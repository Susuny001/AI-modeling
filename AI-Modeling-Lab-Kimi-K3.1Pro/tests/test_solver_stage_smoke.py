from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from modeling_lab.benchmark_solvers import CUMCM2009ASolver
from modeling_lab.furnace import (
    BASE_SETTINGS, ZONE_ENDS, ZONE_STARTS, ambient, curve_metrics,
    fit_furnace, rate_group, read_calibration_data,
)
from modeling_lab.utils import read_json, write_json


def test_2009a_improvement_stage_smoke_and_idempotence(tmp_path: Path):
    """实际走求解与改进后期阶段；重开改进不得重复追加主张。"""
    solver = CUMCM2009ASolver()
    result = solver.solve(tmp_path, "2009A")
    write_json(tmp_path / "result.json", result)
    solver.improve(tmp_path, "2009A")
    once = read_json(tmp_path / "result.json")
    solver.improve(tmp_path, "2009A")
    twice = read_json(tmp_path / "result.json")
    assert once == twice
    assert len(twice["claims"]) == 7
    assert sum(claim["claim_id"] == "C6" for claim in twice["claims"]) == 1
    assert sum(claim["claim_id"] == "C7" for claim in twice["claims"]) == 1
    assert twice["metrics"]["improved_control"]["relative_energy_error_percent"] < 0.001


def test_2020a_calibration_uses_the_tracked_workbook():
    attachment = Path(__file__).resolve().parents[1] / "BENCHMARKS/CUMCM2020A/A/附件.xlsx"
    data = read_calibration_data(attachment)
    assert len(data) == 709
    assert tuple(data.iloc[0]) == (19, 30.03)
    assert tuple(data.iloc[-1]) == (373, 143.79)

    _, metrics = fit_furnace(data)
    assert metrics["optimizer_success"]
    assert metrics["RMSE_C"] == pytest.approx(1.93554, abs=0.0001)


def test_furnace_profile_switches_at_the_cooling_zone_entry():
    entry = ZONE_STARTS[9]
    just_before = np.nextafter(entry, -np.inf)
    assert ambient(ZONE_ENDS[8], BASE_SETTINGS) == 255
    assert ambient(just_before, BASE_SETTINGS) == 255
    assert ambient(entry, BASE_SETTINGS) == 25
    assert rate_group(just_before) == 3
    assert rate_group(entry) == 4


def test_furnace_integrates_only_the_parts_above_the_threshold():
    curve = pd.DataFrame({
        "time_s": [0, 1, 2, 3, 4],
        "temperature_C": [215, 219, 215, 218, 215],
    })
    metrics = curve_metrics(curve)
    assert metrics["above_217_time_s"] == pytest.approx(1 + 2 / 3)
    assert metrics["area_217_to_peak_C_s"] == pytest.approx(0.5)
    assert metrics["symmetry_area_C_s"] == pytest.approx(0)
