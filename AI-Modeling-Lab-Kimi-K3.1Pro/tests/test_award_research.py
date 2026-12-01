from __future__ import annotations

from pathlib import Path

import pytest

from modeling_lab.award_research import validate_award_study
from modeling_lab.demo import DemoRegressionSolver
from modeling_lab.engine import ModelingEngine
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
    problem = tmp_path / "problem.md"
    problem.write_text("测试题", encoding="utf-8")
    engine = ModelingEngine(tmp_path)
    run = engine.new_run("award-test", problem, "demo", blind=True)
    engine.resume(run.name, DemoRegressionSolver())
    store = LearningStore(tmp_path)
    report = tmp_path / "report.md"
    report.write_text("问题拆解 模型选择及创新 数学推导 算法与计算 实验设计 结果分析 论文结构和表达\n无法核实，不得虚构。", encoding="utf-8")
    content = tmp_path / "paper.txt"
    content.write_text("正文", encoding="utf-8")
    study_path = tmp_path / "study.json"
    write_json(study_path, _study(tmp_path, report, content))
    with pytest.raises(ValueError, match="盲测尚未封存"):
        store.register_award_research(run, study_path)
    engine.unlock_comparison(run.name)
    first = store.register_award_research(run, study_path)
    second = store.register_award_research(run, study_path)
    assert first["status"] == "COMPLETED"
    assert (first["version"], second["version"]) == (1, 2)
    saved = read_json(tmp_path / "CONTINUOUS_LEARNING_ENGINE" / "AWARD_RESEARCH" / "PROBLEM_001" / "latest.json")
    assert saved["report_sha256"]
    assert saved["sources"][0]["award_status"] == "VERIFIED"

    (run / "paper.md").write_text("人工编辑草稿。", encoding="utf-8")
    with pytest.raises(RuntimeError, match="盲测封存文件已改变"):
        store.register_award_research(run, study_path)
