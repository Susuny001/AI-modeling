from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from .utils import atomic_write_text, file_evidence, now_iso, read_json, require_within, sha256_file, write_json

POSTMORTEM_QUESTIONS = [
    "题目理解是否正确？", "哪些模型选择有效？", "哪些方案失败？", "失败的根本原因是什么？",
    "数学推导是否存在错误？", "程序是否存在缺陷？", "实验是否充分？",
    "是否存在更好的候选模型？", "本次任务暴露了实验室哪些能力不足？", "下次遇到类似问题应该怎样改进？",
]


class LearningStore:
    """外部研究记忆：原始记录、失败、提案、已验证知识严格分层。"""

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self.base = self.root / "CONTINUOUS_LEARNING_ENGINE"
        self.state_path = self.base / "learning_state.json"

    def ensure(self) -> None:
        for name in [
            "TRAINING_PROBLEMS", "CASE_ARCHIVE", "FAILURE_ARCHIVE", "POSTMORTEMS",
            "IMPROVEMENT_PROPOSALS", "VALIDATION", "REGRESSION_TESTS", "HOLDOUT_TESTS",
            "EVOLUTION_LOG", "AWARD_RESEARCH",
        ]:
            (self.base / name).mkdir(parents=True, exist_ok=True)
        if not self.state_path.exists():
            write_json(self.state_path, {"schema_version": 1, "problems": {}, "proposals": {}, "holdouts": {}, "active_knowledge": [], "updated_at": now_iso()})
        if not (self.base / "LEARNING_STATE.md").exists():
            atomic_write_text(self.base / "LEARNING_STATE.md", "# 持续学习状态\n\n尚无训练记录。新实验通过标准命令启动后会自动登记。\n")

    def _load(self) -> dict[str, Any]:
        self.ensure()
        return read_json(self.state_path)

    def _save(self, state: dict[str, Any]) -> None:
        state["updated_at"] = now_iso()
        write_json(self.state_path, state)
        self._render_state(state)

    def _render_state(self, state: dict[str, Any]) -> None:
        problems = state["problems"]
        lines = [
            "# 持续学习状态", "", f"更新时间：{state['updated_at']}", "",
            f"- 训练题：{len(problems)} 道", f"- 已完成复盘：{sum(p['status'] == 'COMPLETED' for p in problems.values())} 道",
            f"- 改进提案：{len(state['proposals'])} 项", f"- 已启用验证知识：{len(state['active_knowledge'])} 项",
            f"- 独立保留题：{len(state['holdouts'])} 道", "",
            "## 最近训练题", "",
        ]
        for pid, item in list(problems.items())[-20:]:
            lines.append(f"- {pid}｜{item['title']}｜{item['status']}｜实验 `{item['run_id']}`｜模式 {item['mode']}")
        lines += ["", "## 强制规则", "", "单次经验只能进入原始记录或待验证提案；只有验证通过的知识才可启用。保留题不得用于规则修改。", ""]
        atomic_write_text(self.base / "LEARNING_STATE.md", "\n".join(lines))

    def _event(self, kind: str, payload: dict[str, Any]) -> None:
        path = self.base / "EVOLUTION_LOG" / "events.jsonl"
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps({"time": now_iso(), "kind": kind, **payload}, ensure_ascii=False, default=str) + "\n")

    def register_problem(self, run_dir: str | Path, mode: str = "full") -> str:
        self.ensure()
        run = require_within(run_dir, self.root / "EXPERIMENTS")
        run_state = read_json(run / "run_state.json")
        state = self._load()
        for pid, item in state["problems"].items():
            if item["run_id"] == run_state["run_id"]:
                return pid
        number = len(state["problems"]) + 1
        while f"PROBLEM_{number:03d}" in state["problems"]:
            number += 1
        pid = f"PROBLEM_{number:03d}"
        folder = self.base / "TRAINING_PROBLEMS" / pid
        folder.mkdir(parents=True, exist_ok=False)
        manifest = {
            "problem_id": pid, "run_id": run_state["run_id"], "title": run_state["title"],
            "experiment_path": run.relative_to(self.root).as_posix(), "problem_sha256": sha256_file(run / "problem.md"),
            "blind": run_state.get("blind", False), "mode": mode, "status": "IN_PROGRESS",
            "registered_at": now_iso(), "updated_at": now_iso(), "resource_usage": {},
        }
        write_json(folder / "manifest.json", manifest)
        atomic_write_text(folder / "README.md", f"# {pid}：{manifest['title']}\n\n完整研究过程保存在 `{manifest['experiment_path']}`，本档案保存学习状态与资源账单。\n")
        write_json(folder / "resource_usage.json", {"wall_seconds": 0, "stages_executed": 0, "stages_reused": 0, "llm_calls": 0, "note": "内置求解器不调用付费模型；时间按 run_state 起止时间估算。"})
        state["problems"][pid] = manifest
        self._save(state)
        self._event("problem_registered", {"problem_id": pid, "run_id": run_state["run_id"], "mode": mode})
        return pid

    def _find_problem(self, run_id: str) -> tuple[str, dict[str, Any], dict[str, Any]]:
        state = self._load()
        for pid, item in state["problems"].items():
            if item["run_id"] == run_id:
                return pid, item, state
        raise KeyError(f"未登记实验：{run_id}")

    def record_failure(self, run_dir: str | Path, stage: str, error: BaseException) -> None:
        run = Path(run_dir).resolve()
        run_state = read_json(run / "run_state.json")
        pid, item, state = self._find_problem(run_state["run_id"])
        records = sorted((self.base / "FAILURE_ARCHIVE").glob(f"{pid}_*.json"))
        path = self.base / "FAILURE_ARCHIVE" / f"{pid}_{len(records) + 1:03d}.json"
        record = {
            "problem_id": pid, "run_id": run_state["run_id"], "stage": stage, "time": now_iso(),
            "error_type": type(error).__name__, "message": str(error), "status": "RAW_FAILURE",
            "root_cause": "待复盘确认；不得仅凭错误文本自动宣称根因。",
            "evidence_path": (run / "run_state.json").relative_to(self.root).as_posix(),
        }
        write_json(path, record)
        item["status"] = "NEEDS_RECOVERY"
        item["updated_at"] = now_iso()
        self._save(state)
        self._event("failure_archived", {"problem_id": pid, "path": path.relative_to(self.root).as_posix(), "stage": stage})

    def finalize_problem(self, run_dir: str | Path) -> str:
        run = Path(run_dir).resolve()
        state_path = run / "run_state.json"
        run_state = read_json(state_path)
        state_sha256 = sha256_file(state_path)
        if len(run_state.get("completed", {})) != 10:
            raise ValueError("十阶段尚未完成，不能生成完成复盘")
        pid, item, state = self._find_problem(run_state["run_id"])
        if (
            item["status"] == "COMPLETED"
            and item.get("run_state_sha256") == state_sha256
            and (self.base / "POSTMORTEMS" / f"{pid}.md").exists()
            and (self.base / "CASE_ARCHIVE" / f"{pid}.md").exists()
        ):
            return pid
        usage = self._resource_usage(run_state)
        solver_key = "".join(ch for ch in str(run_state.get("solver", "")).lower() if ch.isalnum())
        is_cumcm = solver_key.startswith("cumcm") or (len(solver_key) == 5 and solver_key[:4].isdigit() and solver_key[-1] in "abcd")
        if is_cumcm:
            item["award_research"] = {
                "status": "PENDING_AFTER_BLIND_SEAL" if run_state.get("blind") and not run_state.get("comparison_unlocked") else "PENDING",
                "rule": "初稿和独立审查完成后检索国一、国二及高质量公开论文；无法核实必须明示。",
            }
        item["status"] = "COMPLETED"
        item["run_state_sha256"] = state_sha256
        item["updated_at"] = now_iso()
        item["resource_usage"] = usage
        manifest_path = self.base / "TRAINING_PROBLEMS" / pid / "manifest.json"
        write_json(manifest_path, item)
        write_json(manifest_path.parent / "resource_usage.json", usage)
        postmortem = self._build_postmortem(pid, run, run_state)
        atomic_write_text(self.base / "POSTMORTEMS" / f"{pid}.md", postmortem)
        case = self._build_case(pid, item, run_state)
        atomic_write_text(self.base / "CASE_ARCHIVE" / f"{pid}.md", case)
        self._save(state)
        self._event("problem_completed", {"problem_id": pid, "wall_seconds": usage["wall_seconds"], "postmortem": f"POSTMORTEMS/{pid}.md"})
        return pid

    def _resource_usage(self, run_state: dict[str, Any]) -> dict[str, Any]:
        start = datetime.fromisoformat(run_state["created_at"])
        end = datetime.fromisoformat(run_state["updated_at"])
        return {
            "wall_seconds": max(0, round((end - start).total_seconds(), 3)),
            "stages_executed_or_reused": len(run_state.get("completed", {})),
            "historical_failures": len(run_state.get("failures", [])),
            "llm_calls": 0 if run_state.get("solver") != "generic" else None,
            "compute_scope": "本地 CPU；内置演示与注册赛题求解器不使用 GPU/付费 API",
            "accounting_limit": "generic 的 token 数需由适配器实际返回，未知时保持 null，不估算冒充测量。",
        }

    def _build_postmortem(self, pid: str, run: Path, state: dict[str, Any]) -> str:
        candidates = read_json(run / "candidates.json").get("candidates", [])
        names = [c.get("name", c.get("model", "未命名候选")) for c in candidates]
        review = read_json(run / "review.json")
        failed_checks = [c for c in review.get("checks", []) if c.get("status") == "FAIL"]
        warnings = [c for stage in state["completed"].values() for c in stage.get("checks", []) if c.get("status") == "WARN"]
        failures = state.get("failures", [])
        validation = read_json(run / "validation.json")
        responses = {
            "题目理解是否正确？": "结构完整性已通过；数值主张经独立文件审查。语义正确性只在本题审查证据覆盖范围内成立，不外推为国赛获奖保证。",
            "哪些模型选择有效？": "进入实际比较或求解的候选：" + ("、".join(names) if names else "无"),
            "哪些方案失败？": f"历史执行失败 {len(failures)} 次；" + ("；".join(f"{f['stage']}: {f['message']}" for f in failures) if failures else "无已记录失败。"),
            "失败的根本原因是什么？": "原始错误已归档；自动复盘只标注直接故障点，根因需结合对应阶段源码与输入确认，不把猜测写成事实。",
            "数学推导是否存在错误？": f"最终独立审查失败检查 {len(failed_checks)} 项。该结论只覆盖文件、有限数值、证据路径和占位符等已编码规则。",
            "程序是否存在缺陷？": f"历史失败 {len(failures)} 次，最终十阶段完成。缺陷细节见 FAILURE_ARCHIVE 与 run_state。",
            "实验是否充分？": validation.get("interpretation", "验证解释缺失"),
            "是否存在更好的候选模型？": "候选比较保留于 candidates.json；未实际计算的候选不得标为更优，只能作为后续研究假设。",
            "本次任务暴露了实验室哪些能力不足？": f"警告 {len(warnings)} 项、历史失败 {len(failures)} 次；通用 LLM 路径与专项数学语义审查不能由本案例自动证明。",
            "下次遇到类似问题应该怎样改进？": "优先复用本题产物；只针对已暴露故障提出提案，做相关历史回归，验证后再进入全局知识。",
        }
        lines = [f"# {pid} 研究复盘", "", f"实验：`{state['run_id']}`", "", "本文件由实际产物生成，原始失败不会因最终成功而删除。", ""]
        for question in POSTMORTEM_QUESTIONS:
            lines += [f"## {question}", "", responses[question], ""]
        return "\n".join(lines)

    def _build_case(self, pid: str, item: dict[str, Any], run_state: dict[str, Any]) -> str:
        return "\n".join([
            f"# {pid} 案例索引", "", f"- 题目：{item['title']}", f"- 实验：`{item['experiment_path']}`",
            f"- 盲测：{item['blind']}", f"- 求解器：{run_state['solver']}",
            f"- 论文：`{item['experiment_path']}/paper.md`", f"- 复盘：`POSTMORTEMS/{pid}.md`",
            f"- 历史失败：{len(run_state.get('failures', []))} 次", "",
            "该索引不复制实验结果；恢复时读取原实验及其哈希，避免多份结果漂移。", "",
        ])

    def create_proposal(self, data: dict[str, Any]) -> str:
        required = ["problem", "evidence", "scope", "out_of_scope", "validation_plan", "regression_tags"]
        missing = [key for key in required if not data.get(key)]
        if missing:
            raise ValueError("提案缺少：" + ", ".join(missing))
        state = self._load()
        number = len(state["proposals"]) + 1
        pid = f"EVOLVE_{number:03d}"
        while pid in state["proposals"]:
            number += 1
            pid = f"EVOLVE_{number:03d}"
        proposal = {"proposal_id": pid, **data, "status": "PROPOSED", "created_at": now_iso(), "validation_reports": []}
        write_json(self.base / "IMPROVEMENT_PROPOSALS" / f"{pid}.json", proposal)
        state["proposals"][pid] = proposal
        self._save(state)
        self._event("proposal_created", {"proposal_id": pid})
        return pid

    def validate_proposal(self, proposal_id: str, report_path: str | Path) -> None:
        state = self._load()
        proposal = state["proposals"][proposal_id]
        report_file = require_within(report_path, self.root)
        report = read_json(report_file)
        tests = report.get("tests", [])
        if report.get("proposal_id") != proposal_id or report.get("passed") is not True or not tests or any(t.get("status") != "PASS" for t in tests):
            raise ValueError("验证报告必须匹配提案，且至少一项实际测试全部 PASS")
        if report.get("holdout_used"):
            raise ValueError("保留题不得用于改进提案验证")
        copied = self.base / "VALIDATION" / f"{proposal_id}_{len(proposal['validation_reports']) + 1:02d}.json"
        shutil.copyfile(report_file, copied)
        proposal["validation_reports"].append(copied.relative_to(self.root).as_posix())
        proposal["status"] = "VALIDATED"
        state["proposals"][proposal_id] = proposal
        self._save(state)
        self._event("proposal_validated", {"proposal_id": proposal_id, "report": copied.relative_to(self.root).as_posix()})

    def promote_proposal(self, proposal_id: str, knowledge_card: str | Path) -> str:
        from .knowledge import REQUIRED_SECTIONS
        state = self._load()
        proposal = state["proposals"][proposal_id]
        if proposal["status"] != "VALIDATED" or not proposal["validation_reports"]:
            raise ValueError("只有验证通过的提案才能进入全局知识")
        source = require_within(knowledge_card, self.root)
        text = source.read_text(encoding="utf-8")
        missing = [section for section in REQUIRED_SECTIONS if f"## {section}" not in text]
        if missing:
            raise ValueError("知识卡缺少必要章节：" + ", ".join(missing))
        target_dir = self.root / "KNOWLEDGE" / "VALIDATED_UPDATES"
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{proposal_id}_{source.stem}.md"
        if target.exists():
            raise FileExistsError("知识更新已存在；请新建提案而不是覆盖历史")
        shutil.copyfile(source, target)
        entry = {"proposal_id": proposal_id, "path": target.relative_to(self.root).as_posix(), "sha256": sha256_file(target), "active": True, "promoted_at": now_iso()}
        state["active_knowledge"].append(entry)
        proposal["status"] = "PROMOTED"
        self._save(state)
        self._event("knowledge_promoted", entry)
        return target.relative_to(self.root).as_posix()

    def register_award_research(self, run_dir: str | Path, study_path: str | Path) -> dict[str, Any]:
        from .award_research import register_award_study
        return register_award_study(self, run_dir, study_path)

    def rollback_knowledge(self, proposal_id: str, reason: str) -> None:
        if not reason.strip():
            raise ValueError("回滚必须记录原因")
        state = self._load()
        matches = [entry for entry in state["active_knowledge"] if entry["proposal_id"] == proposal_id and entry["active"]]
        if not matches:
            raise ValueError("没有可回滚的启用知识")
        for entry in matches:
            entry["active"] = False
            entry["rolled_back_at"] = now_iso()
            entry["rollback_reason"] = reason
        state["proposals"][proposal_id]["status"] = "ROLLED_BACK"
        self._save(state)
        self._event("knowledge_rolled_back", {"proposal_id": proposal_id, "reason": reason})

    def lock_holdout(self, holdout_id: str, source_files: list[str | Path], note: str) -> None:
        state = self._load()
        if holdout_id in state["holdouts"]:
            raise ValueError("保留题已锁定，不能覆盖")
        files = [file_evidence(require_within(path, self.root), self.root) for path in source_files]
        entry = {"holdout_id": holdout_id, "locked_at": now_iso(), "status": "LOCKED", "files": files, "note": note, "used_for_improvement": False}
        write_json(self.base / "HOLDOUT_TESTS" / f"{holdout_id}.json", entry)
        state["holdouts"][holdout_id] = entry
        self._save(state)
        self._event("holdout_locked", {"holdout_id": holdout_id, "file_count": len(files)})
