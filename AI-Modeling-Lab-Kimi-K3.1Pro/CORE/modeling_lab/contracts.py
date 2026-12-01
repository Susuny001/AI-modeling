from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .utils import artifact_matches, now_iso, read_json, write_json

STAGES = [
    "intake", "analysis", "research", "candidates", "derivation",
    "solve", "validation", "improvement", "review", "paper",
]

BLIND_ARTIFACTS = ("result.json", "paper.md", "review.json", "derivation.md")


def verify_blind_seal(run: Path) -> Path:
    seal_path = run / "blind_seal.json"
    if not seal_path.is_file():
        raise RuntimeError("缺少盲测封存文件 blind_seal.json")
    seal = read_json(seal_path)
    artifacts = seal["artifacts"]
    if seal["run_id"] != run.name or not set(BLIND_ARTIFACTS).issubset(item["path"] for item in artifacts):
        raise RuntimeError("盲测封存清单与实验不一致")
    changed = [item["path"] for item in artifacts if not artifact_matches(run, item)]
    if changed:
        raise RuntimeError(f"盲测封存文件已改变或缺失：{changed}；事后改进请另建实验")
    return seal_path


@dataclass
class Check:
    name: str
    status: str
    detail: str
    evidence: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.status not in {"PASS", "FAIL", "WARN", "INCONCLUSIVE"}:
            raise ValueError(f"非法检查状态：{self.status}")


@dataclass
class Claim:
    claim_id: str
    text: str
    value: Any
    unit: str | None
    evidence_paths: list[str]
    status: str = "CONDITIONAL"


@dataclass
class RunState:
    run_id: str
    title: str
    solver: str
    created_at: str
    updated_at: str
    current_stage: str = "intake"
    completed: dict[str, dict[str, Any]] = field(default_factory=dict)
    failures: list[dict[str, Any]] = field(default_factory=list)
    blind: bool = False
    comparison_unlocked: bool = False
    solver_class: str | None = None

    @classmethod
    def create(cls, run_id: str, title: str, solver: str = "auto", blind: bool = False) -> "RunState":
        now = now_iso()
        return cls(run_id, title, solver, now, now, blind=blind)

    @classmethod
    def load(cls, path: str | Path) -> "RunState":
        return cls(**read_json(path))

    def save(self, path: str | Path) -> None:
        self.updated_at = now_iso()
        write_json(path, asdict(self))

    def invalidate_from(self, stage: str) -> None:
        for name in STAGES[STAGES.index(stage):]:
            self.completed.pop(name, None)
        self.current_stage = next(name for name in STAGES if name not in self.completed)

    def complete(self, stage: str, artifacts: list[dict[str, Any]], checks: list[Check]) -> None:
        if stage not in STAGES:
            raise ValueError(stage)
        failed = [check.name for check in checks if check.status == "FAIL"]
        if failed:
            raise ValueError(f"{stage} 存在 FAIL：{', '.join(failed)}")
        self.completed[stage] = {
            "finished_at": now_iso(), "artifacts": artifacts,
            "checks": [asdict(c) for c in checks],
        }
        index = STAGES.index(stage)
        self.current_stage = STAGES[min(index + 1, len(STAGES) - 1)]

    def record_failure(self, stage: str, error: BaseException) -> None:
        self.failures.append({"time": now_iso(), "stage": stage, "type": type(error).__name__, "message": str(error)})
