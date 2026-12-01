from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from .contracts import Check
from .utils import sha256_file


def _walk_numbers(value: Any, path: str = "result"):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _walk_numbers(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _walk_numbers(item, f"{path}[{index}]")
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        yield path, float(value)


def audit_result(result_path: str | Path, paper_path: str | Path | None = None) -> list[Check]:
    """独立规则审查：不采信求解器的自报 PASS，直接读结果文件。"""
    path = Path(result_path)
    checks: list[Check] = []
    if not path.exists():
        return [Check("结果存在", "FAIL", str(path))]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        checks.append(Check("结果 JSON 可解析", "PASS", path.name))
    except Exception as exc:
        return [Check("结果 JSON 可解析", "FAIL", str(exc))]
    bad = [(p, v) for p, v in _walk_numbers(data) if not math.isfinite(v)]
    checks.append(Check("数值有限性", "FAIL" if bad else "PASS", f"非有限值：{bad}" if bad else "所有数值均为有限值"))
    claims = data.get("claims", [])
    if not claims:
        checks.append(Check("关键主张可追溯", "FAIL", "result.json 中没有 claims"))
    else:
        missing = []
        for claim in claims:
            for field in ("claim_id", "text", "value", "evidence_paths"):
                if field not in claim:
                    missing.append(f"{claim.get('claim_id', '?')} 缺 {field}")
            for evidence in claim.get("evidence_paths", []):
                evidence_path = path.parent / evidence
                if not evidence_path.exists():
                    missing.append(f"证据不存在：{evidence}")
        checks.append(Check("关键主张可追溯", "FAIL" if missing else "PASS", "；".join(missing) if missing else f"{len(claims)} 条主张均有证据路径"))
    checks.append(Check("结果指纹", "PASS", f"SHA256={sha256_file(path)}"))
    if paper_path is not None:
        paper = Path(paper_path)
        if not paper.exists():
            checks.append(Check("论文文件存在", "FAIL", str(paper)))
        else:
            text = paper.read_text(encoding="utf-8")
            placeholders = [p for p in ("TODO", "待填写", "NaN", "Infinity") if p in text]
            checks.append(Check("论文占位符", "FAIL" if placeholders else "PASS", "、".join(placeholders) if placeholders else "未发现常见占位符"))
    return checks
