from pathlib import Path

import pytest

from modeling_lab.cli import get_solver
from modeling_lab.contracts import STAGES, verify_blind_seal
from modeling_lab.engine import ModelingEngine
from modeling_lab.utils import artifact_matches, read_json

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ("case_id", "problem_file"),
    [
        ("2009A", "problem_extracted.md"),
        ("2020A", "problem_official.md"),
        ("2021B", "problem_official.md"),
    ],
)
def test_official_benchmark_reproduces_from_tracked_inputs(tmp_path, case_id, problem_file):
    problem = PROJECT_ROOT / "BENCHMARKS" / f"CUMCM{case_id}" / problem_file
    engine = ModelingEngine(tmp_path)
    run = engine.new_run(case_id, problem, case_id)
    engine.resume(run.name, get_solver(case_id))

    state = read_json(run / "run_state.json")
    assert set(state["completed"]) == set(STAGES)
    assert state["failures"] == []
    assert read_json(run / "result.json")["claims"]
    assert (run / "paper.md").stat().st_size > 0
    assert state["completed"]["validation"]["checks"]
    assert state["completed"]["review"]["checks"]

    archived = PROJECT_ROOT / "EXPERIMENTS" / f"cumcm{case_id.lower()}-blind"
    verify_blind_seal(archived)


def test_locked_holdout_inputs_match_their_manifest():
    path = PROJECT_ROOT / "CONTINUOUS_LEARNING_ENGINE/HOLDOUT_TESTS/HOLDOUT_001.json"
    holdout = read_json(path)
    assert holdout["status"] == "LOCKED"
    assert holdout["used_for_improvement"] is False
    assert len(holdout["files"]) == 4
    for evidence in holdout["files"]:
        assert artifact_matches(PROJECT_ROOT, evidence), evidence["path"]
