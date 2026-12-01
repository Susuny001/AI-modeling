from __future__ import annotations

from pathlib import Path

import pytest

from modeling_lab.demo import DemoRegressionSolver
from modeling_lab.engine import ModelingEngine
from modeling_lab.generic_llm import GenericLLMSolver, audit_generated_code
from modeling_lab.llm import LLMConfigurationError
from modeling_lab.utils import read_json


class FailOnceSolver(DemoRegressionSolver):
    def __init__(self):
        self.solve_calls = 0

    def solve(self, run_dir, problem):
        self.solve_calls += 1
        if self.solve_calls == 1:
            raise RuntimeError("受控故障：第一次求解故意中断")
        return super().solve(run_dir, problem)


class ValidationGateSolver(DemoRegressionSolver):
    status = "FAIL"

    def validate(self, run_dir, problem):
        data = super().validate(run_dir, problem)
        data["checks"].append({"name": "受控验证检查", "status": self.status, "detail": "测试证据"})
        return data


def make_problem(tmp_path: Path) -> Path:
    path = tmp_path / "problem.md"
    path.write_text("受控回归演示：比较线性与二次模型。", encoding="utf-8")
    return path


def test_failure_is_archived_and_resume_finishes_without_repeating_intake(tmp_path):
    engine = ModelingEngine(tmp_path)
    engine.new_run("recovery", make_problem(tmp_path), "controlled")
    solver = FailOnceSolver()
    with pytest.raises(RuntimeError, match="受控故障"):
        engine.resume("recovery", solver)
    failed = read_json(tmp_path / "EXPERIMENTS/recovery/run_state.json")
    assert failed["current_stage"] == "solve"
    assert len(failed["completed"]) == 5
    assert len(failed["failures"]) == 1
    intake_time = failed["completed"]["intake"]["finished_at"]
    archives = list((tmp_path / "CONTINUOUS_LEARNING_ENGINE/FAILURE_ARCHIVE").glob("*.json"))
    assert len(archives) == 1

    engine.resume("recovery", solver)
    recovered = read_json(tmp_path / "EXPERIMENTS/recovery/run_state.json")
    assert len(recovered["completed"]) == 10
    assert len(recovered["failures"]) == 1
    assert recovered["completed"]["intake"]["finished_at"] == intake_time
    assert (tmp_path / "EXPERIMENTS/recovery/paper.md").is_file()


def test_changed_artifact_invalidates_itself_and_downstream(tmp_path):
    engine = ModelingEngine(tmp_path)
    engine.new_run("hash-invalidation", make_problem(tmp_path), "controlled")
    solver = DemoRegressionSolver()
    engine.resume("hash-invalidation", solver)
    run = tmp_path / "EXPERIMENTS/hash-invalidation"
    original_paper_time = read_json(run / "run_state.json")["completed"]["paper"]["finished_at"]
    analysis = read_json(run / "analysis.json")
    analysis["summary"] = "受控篡改标记"
    (run / "analysis.json").write_text(__import__("json").dumps(analysis, ensure_ascii=False), encoding="utf-8")
    engine.resume("hash-invalidation", solver)
    state = read_json(run / "run_state.json")
    assert len(state["completed"]) == 10
    assert read_json(run / "analysis.json")["summary"] != "受控篡改标记"
    assert state["completed"]["paper"]["finished_at"] >= original_paper_time


def test_validation_failure_is_recorded_and_blocks_the_paper(tmp_path):
    engine = ModelingEngine(tmp_path)
    run = engine.new_run("validation-gate", make_problem(tmp_path), "controlled")
    solver = ValidationGateSolver()

    with pytest.raises(ValueError, match="受控验证检查"):
        engine.resume(run.name, solver)

    state = read_json(run / "run_state.json")
    assert state["current_stage"] == "validation"
    assert len(state["completed"]) == 6
    assert state["failures"][-1]["stage"] == "validation"
    assert read_json(run / "validation.json")["checks"][-1]["status"] == "FAIL"
    assert not (run / "paper.md").exists()

    solver.status = "PASS"
    engine.resume(run.name, solver)
    state = read_json(run / "run_state.json")
    assert state["completed"]["validation"]["checks"][-1]["status"] == "PASS"
    assert "paper" in state["completed"]


def test_blind_seal_tamper_is_blocked(tmp_path):
    engine = ModelingEngine(tmp_path)
    engine.new_run("blind-guard", make_problem(tmp_path), "controlled", blind=True)
    solver = DemoRegressionSolver()
    engine.resume("blind-guard", solver)
    seal = engine.unlock_comparison("blind-guard")
    original_seal = seal.read_bytes()
    assert engine.unlock_comparison("blind-guard").read_bytes() == original_seal
    run = tmp_path / "EXPERIMENTS/blind-guard"
    sealed_text = (run / "paper.md").read_text(encoding="utf-8")
    (run / "paper.md").write_text(sealed_text + "\n受控篡改", encoding="utf-8")
    with pytest.raises(RuntimeError, match="盲测封存文件已改变"):
        engine.resume("blind-guard", solver)
    with pytest.raises(RuntimeError, match="盲测封存文件已改变"):
        engine.unlock_comparison("blind-guard")
    with pytest.raises(ValueError, match="盲测已封存"):
        engine.reopen("blind-guard", "analysis")
    assert seal.read_bytes() == original_seal


def test_first_seal_rejects_stale_stage_artifacts(tmp_path):
    engine = ModelingEngine(tmp_path)
    run = engine.new_run("stale-paper", make_problem(tmp_path), "demo", blind=True)
    engine.resume(run.name, DemoRegressionSolver())
    (run / "paper.md").write_text("人工编辑草稿。", encoding="utf-8")

    with pytest.raises(ValueError, match="paper 阶段的产物已改变"):
        engine.unlock_comparison(run.name)

    assert not (run / "blind_seal.json").exists()


def test_generated_code_static_guards_reject_import_and_eval():
    with pytest.raises(ValueError, match="未允许依赖"):
        audit_generated_code("import os\nprint(os.getcwd())")
    with pytest.raises(ValueError, match="禁止调用"):
        audit_generated_code("eval('1+1')")
    audit_generated_code("import numpy as np\nx = np.mean([1, 2])\nprint(x)")


def test_generic_solver_fails_clearly_without_configuration(monkeypatch):
    monkeypatch.delenv("MODELING_LAB_API_BASE", raising=False)
    monkeypatch.delenv("MODELING_LAB_MODEL", raising=False)
    monkeypatch.delenv("MODELING_LAB_API_KEY", raising=False)
    with pytest.raises(LLMConfigurationError, match="MODELING_LAB_API_BASE"):
        GenericLLMSolver()


def test_duplicate_and_invalid_run_ids_are_rejected(tmp_path):
    engine = ModelingEngine(tmp_path)
    problem = make_problem(tmp_path)
    with pytest.raises(ValueError, match="run_id"):
        engine.new_run("bad/id", problem, "controlled")
    engine.new_run("unique", problem, "controlled")
    with pytest.raises(FileExistsError, match="实验已存在"):
        engine.new_run("unique", problem, "controlled")
