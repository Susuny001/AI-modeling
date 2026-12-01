from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def stable_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, default=str)


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def sha256_file(path: str | Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def atomic_write_text(path: str | Path, content: str) -> Path:
    """同目录临时文件 + os.replace，避免中断留下半个 JSON。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return target


def write_json(path: str | Path, data: Any) -> Path:
    return atomic_write_text(path, stable_json(data) + "\n")


def read_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def file_evidence(path: str | Path, base: str | Path) -> dict[str, Any]:
    p = Path(path).resolve()
    return {
        "path": p.relative_to(Path(base).resolve()).as_posix(),
        "sha256": sha256_file(p),
        "bytes": p.stat().st_size,
    }


def require_within(path: str | Path, root: str | Path) -> Path:
    p = Path(path).resolve()
    r = Path(root).resolve()
    if p != r and r not in p.parents:
        raise ValueError(f"路径越出项目边界：{p}")
    return p


def artifact_matches(base: Path, evidence: dict[str, Any]) -> bool:
    path = require_within(base / evidence["path"], base)
    return path.is_file() and sha256_file(path) == evidence["sha256"]
