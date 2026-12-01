from __future__ import annotations

import inspect
from pathlib import Path
from typing import Any, Protocol

from .contracts import BLIND_ARTIFACTS, STAGES, Check, RunState, verify_blind_seal
from .knowledge import load_project_cards, rank_methods
from .learning import LearningStore
from .paper import render_paper
from .review import audit_result
from .utils import artifact_matches, atomic_write_text, file_evidence, now_iso, read_json, write_json


class Solver(Protocol):
    def analyze(self, run_dir: Path, problem: str) -> dict[str, Any]: ...
    def candidates(self, run_dir: Path, problem: str) -> dict[str, Any]: ...
    def derivation(self, run_dir: Path, problem: str) -> dict[str, Any]: ...
    def solve(self, run_dir: Path, problem: str) -> dict[str, Any]: ...
    def validate(self, run_dir: Path, problem: str) -> dict[str, Any]: ...
    def improve(self, run_dir: Path, problem: str) -> dict[str, Any]: ...


class ModelingEngine:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    def new_run(self, run_id: str, problem_path: str | Path, solver: str = "auto", blind: bool = False) -> Path:
        if not run_id.replace("-", "").replace("_", "").isalnum():
            raise ValueError("run_id 只能含字母、数字、横线和下划线")
        run = self.root / "EXPERIMENTS" / run_id
        if run.exists():
            raise FileExistsError(f"实验已存在：{run_id}；请用 resume 继续")
        run.mkdir(parents=True)
        text = Path(problem_path).read_text(encoding="utf-8")
        atomic_write_text(run / "problem.md", text)
        write_json(run / "input.json", {"run_id": run_id, "solver": solver, "blind": blind})
        RunState.create(run_id, Path(problem_path).stem, solver, blind).save(run / "run_state.json")
        LearningStore(self.root).register_problem(run)
        return run

    def resume(self, run_id: str, solver: Solver, *, solver_name: str | None = None) -> Path:
        run = self.root / "EXPERIMENTS" / run_id
        if not run.is_dir():
            raise FileNotFoundError(run)
        state_path = run / "run_state.json"
        state = RunState.load(state_path)
        if state.blind and (state.comparison_unlocked or (run / "blind_seal.json").exists()):
            verify_blind_seal(run)
            return run
        LearningStore(self.root).register_problem(run)
        problem = (run / "problem.md").read_text(encoding="utf-8")
        self._prepare_solver(run, state, solver, solver_name or state.solver)
        for stage in STAGES:
            if stage in state.completed and self._artifacts_valid(run, state.completed[stage]["artifacts"]):
                continue
            # 任一阶段重算后，后续结论都可能失效，不能保留旧审查或旧论文。
            state.invalidate_from(stage)
            try:
                if stage == "intake":
                    data = {"title": state.title, "problem_chars": len(problem), "files": ["problem.md", "input.json"]}
                    self._save(stage, run, data)
                    checks = [Check("题目非空", "PASS" if problem.strip() else "FAIL", f"{len(problem)} 字符")]
                elif stage == "analysis":
                    data = solver.analyze(run, problem)
                    self._save(stage, run, data)
                    checks = [Check("题意结构化", "PASS" if data else "FAIL", "已生成 analysis.json")]
                elif stage == "research":
                    query = problem + "\n" + json_text(read_json(run / "analysis.json"))
                    ranked = rank_methods(query, load_project_cards(self.root))
                    data = {"local_methods": [{"slug": c.slug, "score": s, "hits": h} for c, s, h in ranked], "note": "关键词初筛不等于最终模型选择"}
                    self._save(stage, run, data)
                    checks = [Check("本地知识检索", "PASS" if ranked else "WARN", f"命中 {len(ranked)} 张方法卡")]
                elif stage == "candidates":
                    data = solver.candidates(run, problem)
                    self._save(stage, run, data)
                    checks = [Check("候选模型数量", "PASS" if len(data.get("candidates", [])) >= 2 else "FAIL", f"{len(data.get('candidates', []))} 个候选")]
                elif stage == "derivation":
                    data = solver.derivation(run, problem)
                    self._save(stage, run, data)
                    atomic_write_text(run / "derivation.md", data.get("markdown", ""))
                    checks = [Check("符号与假设", "PASS" if data.get("symbols") and data.get("assumptions") else "FAIL", "检查符号、假设和推导文本")]
                elif stage == "solve":
                    data = solver.solve(run, problem)
                    self._save(stage, run, data)
                    checks = [Check("程序实际完成", "PASS", "solve() 正常返回并生成 result.json")]
                elif stage == "validation":
                    data = solver.validate(run, problem)
                    self._save(stage, run, data)
                    checks = [Check("验证解释", "PASS" if data.get("interpretation") else "FAIL", "实验必须有文字解释")]
                    checks.extend(Check(**item) for item in data.get("checks", ()))
                elif stage == "improvement":
                    data = solver.improve(run, problem)
                    self._save(stage, run, data)
                    # 改进器允许精炼 result.json；同步 solve 的结果指纹，避免下次恢复误重算。
                    if "solve" in state.completed and (run / "result.json").exists():
                        solve_paths = self._stage_artifacts(run, "solve")
                        if getattr(solver, "extra_artifacts", None):
                            solve_paths.extend(run / name for name in solver.extra_artifacts("solve"))
                        state.completed["solve"]["artifacts"] = [file_evidence(p, run) for p in solve_paths]
                        state.completed["solve"]["postprocessed_by"] = "improvement"
                    checks = [Check("改进闭环", "PASS", data.get("summary", "已记录"))] 
                elif stage == "review":
                    checks = audit_result(run / "result.json")
                    independent_review = getattr(solver, "independent_review", None)
                    if independent_review:
                        checks.extend(independent_review(run))
                    data = {"checks": [c.__dict__ for c in checks], "independence": "通用审查直接解析结果文件；专项审查按各题复核报告独立读取和重算，不采信求解器自报状态，具体范围以独立复核文件为准"}
                    self._save(stage, run, data)
                elif stage == "paper":
                    text = render_paper(run)
                    atomic_write_text(run / "paper.md", text)
                    data = {"paper": "paper.md", "status": "DRAFT"}
                    self._save(stage, run, data)
                    paper_checks = audit_result(run / "result.json", run / "paper.md")
                    checks = paper_checks
                artifact_paths = self._stage_artifacts(run, stage)
                extra_artifacts = getattr(solver, "extra_artifacts", None)
                if extra_artifacts:
                    artifact_paths.extend(run / name for name in extra_artifacts(stage))
                artifacts = [file_evidence(p, run) for p in artifact_paths]
                state.complete(stage, artifacts, checks)
                state.save(state_path)
            except Exception as exc:
                state.record_failure(stage, exc)
                state.current_stage = stage
                state.save(state_path)
                LearningStore(self.root).record_failure(run, stage, exc)
                raise
        LearningStore(self.root).finalize_problem(run)
        return run

    @staticmethod
    def _prepare_solver(run: Path, state: RunState, solver: Solver, name: str) -> None:
        solver_type = type(solver)
        solver_class = f"{solver_type.__module__}.{solver_type.__qualname__}"
        source = inspect.getsourcefile(solver_type)
        snapshot = run / "solver_source.py"
        source_bytes = Path(source).read_bytes() if source else None
        source_changed = source_bytes is not None and (
            not snapshot.is_file() or snapshot.read_bytes() != source_bytes
        )
        if state.solver != name or state.solver_class not in (None, solver_class) or source_changed:
            state.invalidate_from("analysis")
        if state.solver != name or state.solver_class != solver_class or source_changed:
            state.solver = name
            state.solver_class = solver_class
            state.save(run / "run_state.json")
        if source_changed:
            snapshot.write_bytes(source_bytes)

    def unlock_comparison(self, run_id: str) -> Path:
        run = self.root / "EXPERIMENTS" / run_id
        state_path = run / "run_state.json"
        state = RunState.load(state_path)
        if not state.blind:
            raise ValueError("只有标记为 blind 的实验需要盲测封存")
        seal_path = run / "blind_seal.json"
        if state.comparison_unlocked or seal_path.exists():
            verify_blind_seal(run)
            if not state.comparison_unlocked:
                state.comparison_unlocked = True
                state.save(state_path)
            return seal_path
        if any(stage not in state.completed for stage in STAGES) or any(
            check["status"] == "FAIL"
            for stage in STAGES for check in state.completed[stage]["checks"]
        ):
            raise ValueError("十阶段和最终审查尚未全部通过，不能解锁公开论文对照")
        for stage in STAGES:
            if not self._artifacts_valid(run, state.completed[stage]["artifacts"]):
                raise ValueError(f"{stage} 阶段的产物已改变或缺失，请先用 resume 重算")
        names = list(BLIND_ARTIFACTS)
        if (run / "independent_math_review.json").exists():
            names.append("independent_math_review.json")
        seal = {"run_id": run_id, "sealed_at": now_iso(), "artifacts": [file_evidence(run / name, run) for name in names], "rule": "公开对照不得改写这些文件；事后改进另建实验。"}
        write_json(seal_path, seal)
        state.comparison_unlocked = True
        state.save(state_path)
        return seal_path

    def reopen(self, run_id: str, stage: str) -> None:
        """从指定阶段重新审查/计算，并显式使所有下游产物失效。"""
        if stage not in STAGES:
            raise ValueError(f"未知阶段：{stage}")
        run = self.root / "EXPERIMENTS" / run_id
        path = run / "run_state.json"
        state = RunState.load(path)
        if state.blind and (state.comparison_unlocked or (run / "blind_seal.json").exists()):
            raise ValueError("盲测已封存，事后改进请另建实验")
        state.invalidate_from(stage)
        state.save(path)

    def _save(self, stage: str, run: Path, data: Any) -> None:
        filenames = {"research": "research.json", "solve": "result.json"}
        filename = filenames.get(stage, f"{stage}.json")
        write_json(run / filename, data)

    def _stage_artifacts(self, run: Path, stage: str) -> list[Path]:
        names = {
            "intake": ["problem.md", "input.json"], "analysis": ["analysis.json"],
            "research": ["research.json"], "candidates": ["candidates.json"],
            "derivation": ["derivation.json", "derivation.md"], "solve": ["result.json", "solver_source.py"],
            "validation": ["validation.json"], "improvement": ["improvement.json"],
            "review": ["review.json"], "paper": ["paper.json", "paper.md"],
        }[stage]
        return [run / n for n in names]

    @staticmethod
    def _artifacts_valid(run: Path, artifacts: list[dict[str, Any]]) -> bool:
        return bool(artifacts) and all(artifact_matches(run, item) for item in artifacts)


def json_text(data: Any) -> str:
    import json
    return json.dumps(data, ensure_ascii=False)
