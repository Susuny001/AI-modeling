from __future__ import annotations

import json
from pathlib import Path

import pytest

from modeling_lab.award_research import validate_award_study
from modeling_lab.learning import LearningStore
from modeling_lab.utils import read_json, write_json


def _study(root: Path, report: Path, content: Path) -> dict:
    return {
        "benchmark": "2009A", "year": 2009, "problem": "A",
        "sources": [{
            "source_id": "S1", "title": "测试论文", "url": "https://example.com/paper",
            "authors": ["甲", "乙", "丙"], "school": "测试学校", "claimed_award": "全国一等奖",
            "award_status": "VERIFIED", "award_evidence_urls": ["https://www.mcm.edu.cn/winners"],
            "fulltext_status": "READ", "content_path": content.relative_to(root).as_posix(),
        }],
        "metric_comparisons": [{"name": "能量误差", "same_definition": True, "direct_rank": True}],
        "report_path": report.relative_to(root).as_posix(), "gaps": [],
    }


def _experiment(root: Path) -> Path:
    run = root / "EXPERIMENTS" / "award-test"
    run.mkdir(parents=True)
    (run / "problem.md").write_text("测试题", encoding="utf-8")
    write_json(run / "run_state.json", {
        "run_id": "award-test", "title": "2009A 测试", "blind": True,
        "comparison_unlocked": False, "completed": {str(i): {} for i in range(10)},
    })
    return run


def test_award_claim_requires_official_evidence_and_comparable_metrics(tmp_path: Path):
    report = tmp_path / "report.md"
    report.write_text("问题拆解 模型选择及创新 数学推导 算法与计算 实验设计 结果分析 论文结构和表达\n无法核实，不得虚构。", encoding="utf-8")
    content = tmp_path / "paper.txt"
    content.write_text("正文", encoding="utf-8")
    study = _study(tmp_path, report, content)
    study["sources"][0]["award_evidence_urls"] = ["https://example.com/title-says-first-prize"]
    study["metric_comparisons"] = [{"name": "能量误差与电流误差", "same_definition": False, "direct_rank": True}]
    errors = validate_award_study(tmp_path, study)
    assert any("组委会名单" in error for error in errors)
    assert any("禁止直接排名" in error for error in errors)


def test_blind_seal_gate_and_versioned_award_registration(tmp_path: Path):
    run = _experiment(tmp_path)
    store = LearningStore(tmp_path)
    store.register_problem(run)
    report = tmp_path / "report.md"
    report.write_text("问题拆解 模型选择及创新 数学推导 算法与计算 实验设计 结果分析 论文结构和表达\n无法核实，不得虚构。", encoding="utf-8")
    content = tmp_path / "paper.txt"
    content.write_text("正文", encoding="utf-8")
    study_path = tmp_path / "study.json"
    write_json(study_path, _study(tmp_path, report, content))
    with pytest.raises(ValueError, match="盲测尚未封存"):
        store.register_award_research(run, study_path)
    state_path = run / "run_state.json"
    state = read_json(state_path)
    state["comparison_unlocked"] = True
    write_json(state_path, state)
    first = store.register_award_research(run, study_path)
    second = store.register_award_research(run, study_path)
    assert first["status"] == "COMPLETED"
    assert (first["version"], second["version"]) == (1, 2)
    saved = read_json(tmp_path / "CONTINUOUS_LEARNING_ENGINE" / "AWARD_RESEARCH" / "PROBLEM_001" / "latest.json")
    assert saved["report_sha256"]
    assert saved["sources"][0]["award_status"] == "VERIFIED"
