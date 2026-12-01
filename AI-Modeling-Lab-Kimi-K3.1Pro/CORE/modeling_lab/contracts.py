from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .utils import now_iso, read_json, write_json

STAGES = [
    "intake", "analysis", "research", "candidates", "derivation",
    "solve", "validation", "improvement", "review", "paper",
]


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
