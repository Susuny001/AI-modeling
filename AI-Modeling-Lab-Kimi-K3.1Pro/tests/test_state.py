import json
from pathlib import Path
from modeling_lab.contracts import RunState, Check
from modeling_lab.utils import read_json, write_json
from modeling_lab.engine import ModelingEngine


class MutatingSolver:
    def analyze(self, run_dir, problem):
        return {"title": "哈希联动测试", "questions": ["验证改进后恢复"]}

    def candidates(self, run_dir, problem):
        return {"candidates": [{"name": "A"}, {"name": "B"}]}

    def derivation(self, run_dir, problem):
        return {"symbols": [{"name": "x"}], "assumptions": ["受控测试"], "markdown": "x=1"}

    def solve(self, run_dir, problem):
        return {"claims": [{"claim_id": "A", "text": "基础结果", "value": 1, "evidence_paths": ["result.json"]}]}

    def validate(self, run_dir, problem):
        return {"interpretation": "受控验证"}

    def improve(self, run_dir, problem):
        path = run_dir / "result.json"
        data = read_json(path)
        data["improved_value"] = 2
        write_json(path, data)
        return {"summary": "受控改进改写结果"}


def test_improvement_result_hash_does_not_trigger_recompute(tmp_path):
    problem = tmp_path / "problem.md"
    problem.write_text("受控哈希联动题", encoding="utf-8")
    engine = ModelingEngine(tmp_path)
    engine.new_run("hash-case", problem, "controlled")
    solver = MutatingSolver()
    engine.resume("hash-case", solver)
    first = read_json(tmp_path / "EXPERIMENTS" / "hash-case" / "run_state.json")
    assert first["completed"]["solve"]["postprocessed_by"] == "improvement"
    assert first["completed"]["solve"]["artifacts"]
    engine.resume("hash-case", solver)
    second = read_json(tmp_path / "EXPERIMENTS" / "hash-case" / "run_state.json")
    assert second["completed"]["paper"]["finished_at"] == first["completed"]["paper"]["finished_at"]
    assert len(second["failures"]) == 0


def test_run_state_roundtrip(tmp_path):
    path = tmp_path / "state.json"
    state = RunState.create("case", "测试")
    state.complete("intake", [], [Check("ok", "PASS", "通过")])
    state.save(path)
    loaded = RunState.load(path)
    assert loaded.current_stage == "analysis"
    assert loaded.completed["intake"]["checks"][0]["status"] == "PASS"


def test_fail_cannot_complete():
    state = RunState.create("case", "测试")
    try:
        state.complete("intake", [], [Check("bad", "FAIL", "失败")])
    except ValueError:
        pass
    else:
        raise AssertionError("FAIL 阶段不应完成")
