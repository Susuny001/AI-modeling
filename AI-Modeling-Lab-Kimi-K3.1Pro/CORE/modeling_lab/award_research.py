from __future__ import annotations

from pathlib import Path
from typing import Any

from .contracts import STAGES, verify_blind_seal
from .utils import read_json, require_within, sha256_file, write_json

AWARD_STATES = {"VERIFIED", "UNVERIFIED", "CONFLICT_RESOLVED"}
FULLTEXT_STATES = {"READ", "PARTIAL", "COVER_ONLY", "BIBLIOGRAPHIC_ONLY", "UNAVAILABLE"}
DIMENSIONS = ["问题拆解", "模型选择及创新", "数学推导", "算法与计算", "实验设计", "结果分析", "论文结构和表达"]


def validate_award_study(root: str | Path, study: dict[str, Any]) -> list[str]:
    """只检查证据纪律，不把网页标题或文件名当作获奖证明。"""
    root = Path(root).resolve()
    errors: list[str] = []
    for key in ["benchmark", "year", "problem", "sources", "report_path", "gaps"]:
        if key not in study:
            errors.append(f"缺少字段 {key}")
    if errors:
        return errors
    if not study["sources"]:
        errors.append("sources 不能为空；即使未找到论文也要记录检索证据")
    for index, source in enumerate(study["sources"]):
        label = source.get("source_id", f"sources[{index}]")
        for key in ["title", "url", "award_status", "fulltext_status"]:
            if not source.get(key):
                errors.append(f"{label} 缺少 {key}")
        award_state = source.get("award_status")
        if award_state and award_state not in AWARD_STATES:
            errors.append(f"{label} 的 award_status 非法")
        fulltext_state = source.get("fulltext_status")
        if fulltext_state and fulltext_state not in FULLTEXT_STATES:
            errors.append(f"{label} 的 fulltext_status 非法")
        if award_state in {"VERIFIED", "CONFLICT_RESOLVED"}:
            evidence = source.get("award_evidence_urls", [])
            if not evidence:
                errors.append(f"{label} 声称奖项已核实但没有 award_evidence_urls")
            elif not any("mcm.edu.cn" in url for url in evidence):
                errors.append(f"{label} 的全国奖核验缺少竞赛组委会名单；出版物或校方页面可作交叉证据")
        if fulltext_state in {"READ", "PARTIAL"}:
            content = source.get("content_path")
            if not content:
                errors.append(f"{label} 声称已读正文但没有 content_path")
            else:
                path = Path(content)
                if not path.is_absolute():
                    path = root / path
                if not path.is_file():
                    errors.append(f"{label} 的正文证据文件不存在：{content}")
    for i, comparison in enumerate(study.get("metric_comparisons", [])):
        if comparison.get("direct_rank") and not comparison.get("same_definition"):
            errors.append(f"metric_comparisons[{i}] 指标定义不同，禁止直接排名")
    report = Path(study["report_path"])
    if not report.is_absolute():
        report = root / report
    if not report.is_file():
        errors.append("对照报告不存在")
    else:
        text = report.read_text(encoding="utf-8")
        for dimension in DIMENSIONS:
            if dimension not in text:
                errors.append(f"对照报告缺少比较维度：{dimension}")
        if "不得虚构" not in text and "无法核实" not in text:
            errors.append("对照报告未声明无法核实材料不得虚构")
    if not study["gaps"] and not any(
        s.get("award_status") in {"VERIFIED", "CONFLICT_RESOLVED"} and s.get("fulltext_status") == "READ"
        for s in study["sources"]
    ):
        errors.append("没有已核验且通读全文的国奖论文时，必须在 gaps 中明确报告缺口")
    return errors


def register_award_study(store: Any, run_dir: str | Path, study_path: str | Path) -> dict[str, Any]:
    run = Path(run_dir).resolve()
    run_state = read_json(run / "run_state.json")
    if not all(stage in run_state.get("completed", {}) for stage in STAGES):
        raise ValueError("独立求解、初稿和审查未完成，不能进入事后优秀论文对照")
    if run_state.get("blind"):
        if not run_state.get("comparison_unlocked"):
            raise ValueError("盲测尚未封存解锁，禁止提前读取获奖论文")
        verify_blind_seal(run)
    pid, item, state = store._find_problem(run_state["run_id"])
    source = require_within(study_path, store.root)
    study = read_json(source)
    errors = validate_award_study(store.root, study)
    if errors:
        raise ValueError("优秀论文研究证据检查失败：" + "；".join(errors))
    report = Path(study["report_path"])
    if not report.is_absolute():
        report = store.root / report
    report = require_within(report, store.root)
    target_dir = store.base / "AWARD_RESEARCH" / pid
    target_dir.mkdir(parents=True, exist_ok=True)
    version = len(list(target_dir.glob("study_v*.json"))) + 1
    record = {
        **study,
        "problem_id": pid,
        "run_id": run_state["run_id"],
        "version": version,
        "report_sha256": sha256_file(report),
        "status": "COMPLETED" if any(
            s.get("award_status") in {"VERIFIED", "CONFLICT_RESOLVED"} and s.get("fulltext_status") == "READ"
            for s in study["sources"]
        ) else "COMPLETED_WITH_GAPS",
    }
    path = target_dir / f"study_v{version}.json"
    write_json(path, record)
    write_json(target_dir / "latest.json", record)
    item["award_research"] = {
        "status": record["status"], "version": version,
        "path": path.relative_to(store.root).as_posix(),
        "report_path": report.relative_to(store.root).as_posix(),
    }
    item["updated_at"] = record.get("registered_at", item.get("updated_at"))
    state["problems"][pid] = item
    manifest = store.base / "TRAINING_PROBLEMS" / pid / "manifest.json"
    write_json(manifest, item)
    store._save(state)
    store._event("award_research_registered", {"problem_id": pid, "status": record["status"], "path": item["award_research"]["path"]})
    return record
