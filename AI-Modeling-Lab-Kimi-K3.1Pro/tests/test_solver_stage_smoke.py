from __future__ import annotations

from pathlib import Path

from modeling_lab.benchmark_solvers import CUMCM2009ASolver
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
