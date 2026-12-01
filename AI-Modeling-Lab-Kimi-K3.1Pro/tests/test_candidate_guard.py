from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from modeling_lab.candidate_guard import attach_observed_anchors


ROOT = Path(__file__).resolve().parents[1]


def test_anchor_guard_keeps_interior_candidate_experimental():
    observations = [
        {"group": "A", "temp": 300, "yield": 10},
        {"group": "A", "temp": 350, "yield": 20},
        {"group": "A", "temp": 400, "yield": 25},
    ]
    result = attach_observed_anchors(observations, [{"group": "A", "temp": 340, "pred": 20.5}], group_key="group", temperature_key="temp", observed_value_key="yield", predicted_value_key="pred", exploration_threshold=5)[0]
    assert result["anchor_temperature"] == 350
    assert result["anchor_observed_value"] == 20
    assert result["recommendation_class"] == "MODEL_CANDIDATE"
    assert result["requires_experiment"] is True


def test_anchor_guard_downgrades_endpoint_and_large_deviation():
    observations = [{"group": "A3", "temp": 400, "yield": 44.7}, {"group": "A3", "temp": 450, "yield": 43.1}]
    result = attach_observed_anchors(observations, [{"group": "A3", "temp": 450, "pred": 54.2}], group_key="group", temperature_key="temp", observed_value_key="yield", predicted_value_key="pred", exploration_threshold=5)[0]
    assert result["temperature_endpoint"] is True
    assert result["recommendation_class"] == "EXPLORATION"
    assert result["absolute_anchor_deviation"] == pytest.approx(11.1)


def test_anchor_guard_real_2021b_recommendation():
    run = ROOT / "EXPERIMENTS" / "cumcm2021b-blind"
    with (run / "clean_data.csv").open(encoding="utf-8-sig", newline="") as handle:
        observations = [
            {"catalyst_id": row["catalyst_id"], "temperature_C": float(row["temperature_C"]), "c4_yield_pct": float(row["c4_yield_pct"])}
            for row in csv.DictReader(handle)
        ]
    recommendation = json.loads((run / "q3_recommendations.json").read_text(encoding="utf-8"))["model_overall"]
    result = attach_observed_anchors(observations, [recommendation], group_key="catalyst_id", temperature_key="temperature_C", observed_value_key="c4_yield_pct", predicted_value_key="predicted_c4_yield_pct", exploration_threshold=5)[0]
    assert result["catalyst_id"] == "A3"
    assert result["anchor_temperature"] == 450
    assert result["recommendation_class"] == "EXPLORATION"
    assert result["absolute_anchor_deviation"] > 10
    assert result["requires_experiment"] is True
