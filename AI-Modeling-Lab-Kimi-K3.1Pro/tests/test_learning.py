from pathlib import Path

import pytest

from modeling_lab.knowledge import REQUIRED_SECTIONS, load_project_cards
from modeling_lab.learning import LearningStore
from modeling_lab.utils import read_json, write_json


def make_run(root: Path, run_id: str = "case"):
    run = root / "EXPERIMENTS" / run_id
    run.mkdir(parents=True)
    (run / "problem.md").write_text("一个用于持续学习单元测试的题目", encoding="utf-8")
    write_json(run / "run_state.json", {
        "run_id": run_id, "title": "学习测试", "solver": "demo", "blind": False,
        "created_at": "2026-01-01T00:00:00+08:00", "updated_at": "2026-01-01T00:00:01+08:00",
        "current_stage": "intake", "completed": {}, "failures": [], "comparison_unlocked": False,
    })
    return run


def proposal_data():
    return {
        "problem": "测试知识晋升门禁", "evidence": "一次受控单元测试", "scope": "仅测试项目",
        "out_of_scope": "不代表真实赛题能力", "validation_plan": "运行 pytest 并核对知识检索",
        "regression_tags": ["knowledge"],
    }


def test_registration_is_automatically_idempotent(tmp_path):
    store = LearningStore(tmp_path)
    run = make_run(tmp_path)
    first = store.register_problem(run)
    second = store.register_problem(run)
    assert first == second == "PROBLEM_001"
    store.record_failure(run, "solve", RuntimeError("受控故障"))
    failures = list((tmp_path / "CONTINUOUS_LEARNING_ENGINE" / "FAILURE_ARCHIVE").glob("*.json"))
    assert len(failures) == 1
    assert read_json(failures[0])["status"] == "RAW_FAILURE"


def test_unvalidated_knowledge_cannot_be_promoted_and_can_roll_back(tmp_path):
    store = LearningStore(tmp_path)
    store.ensure()
    (tmp_path / "KNOWLEDGE" / "METHOD_CARDS").mkdir(parents=True)
    proposal_id = store.create_proposal(proposal_data())
    card = tmp_path / "candidate.md"
    card.write_text("# 受控知识\n\n" + "\n\n".join(f"## {s}\n\n受控内容" for s in REQUIRED_SECTIONS), encoding="utf-8")
    with pytest.raises(ValueError):
        store.promote_proposal(proposal_id, card)
    report = tmp_path / "report.json"
    write_json(report, {"proposal_id": proposal_id, "passed": True, "holdout_used": False, "tests": [{"name": "受控测试", "status": "PASS", "evidence": "pytest"}]})
    store.validate_proposal(proposal_id, report)
    store.promote_proposal(proposal_id, card)
    assert len(load_project_cards(tmp_path)) == 1
    store.rollback_knowledge(proposal_id, "验证回滚开关")
    assert load_project_cards(tmp_path) == []
    state = read_json(tmp_path / "CONTINUOUS_LEARNING_ENGINE" / "learning_state.json")
    assert state["proposals"][proposal_id]["status"] == "ROLLED_BACK"


def test_holdout_is_hashed_and_cannot_be_replaced(tmp_path):
    store = LearningStore(tmp_path)
    store.ensure()
    source = tmp_path / "BENCHMARKS" / "holdout.pdf"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"controlled holdout")
    store.lock_holdout("HOLDOUT_001", [source], "只验收，不训练")
    with pytest.raises(ValueError):
        store.lock_holdout("HOLDOUT_001", [source], "重复锁定")
    record = read_json(tmp_path / "CONTINUOUS_LEARNING_ENGINE" / "HOLDOUT_TESTS" / "HOLDOUT_001.json")
    assert record["status"] == "LOCKED"
    assert len(record["files"][0]["sha256"]) == 64
