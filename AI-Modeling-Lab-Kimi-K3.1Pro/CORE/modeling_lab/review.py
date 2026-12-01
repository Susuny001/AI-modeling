from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from .contracts import Check
from .utils import require_within, sha256_file


def _walk_numbers(value: Any, path: str = "result"):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _walk_numbers(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _walk_numbers(item, f"{path}[{index}]")
    elif isinstance(value, float):
        yield path, value


def _check_claims(claims: Any, run_dir: Path) -> Check:
    name = "关键主张可追溯"
    if not isinstance(claims, list) or not claims:
        return Check(name, "FAIL", "result.json 需要非空 claims 数组")
    errors = []
    seen_ids = set()
    for index, claim in enumerate(claims, start=1):
        if not isinstance(claim, dict):
            errors.append(f"第 {index} 条主张必须是对象")
            continue
        claim_id = claim.get("claim_id")
        if not isinstance(claim_id, str) or not claim_id.strip():
            errors.append(f"第 {index} 条主张缺少有效 claim_id")
        elif claim_id in seen_ids:
            errors.append(f"重复 claim_id：{claim_id}")
        else:
            seen_ids.add(claim_id)
        if not isinstance(claim.get("text"), str) or not claim["text"].strip() or "value" not in claim:
            errors.append(f"第 {index} 条主张需要说明文字与 value")
        paths = claim.get("evidence_paths")
        if not isinstance(paths, list) or not paths:
            errors.append(f"第 {index} 条主张需要至少一个证据文件")
            continue
        for evidence in paths:
            if not isinstance(evidence, str) or not evidence.strip() or Path(evidence).is_absolute():
                errors.append(f"第 {index} 条主张的证据必须是相对路径")
                continue
            try:
                evidence_path = require_within(run_dir / evidence, run_dir)
            except ValueError:
                errors.append(f"第 {index} 条主张的证据不在实验目录内")
                continue
            if not evidence_path.is_file():
                errors.append(f"证据文件不存在：{evidence}")
    if errors:
        return Check(name, "FAIL", "；".join(errors))
    return Check(name, "PASS", f"{len(claims)} 条主张均指向实验目录内的证据文件")


def audit_result(result_path: str | Path, paper_path: str | Path | None = None) -> list[Check]:
    """独立规则审查：不采信求解器的自报 PASS，直接读结果文件。"""
    path = Path(result_path)
    checks: list[Check] = []
    if not path.exists():
        return [Check("结果存在", "FAIL", str(path))]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [Check("结果 JSON 可解析", "FAIL", str(exc))]
    if not isinstance(data, dict):
        return [Check("结果 JSON 可解析", "FAIL", "result.json 顶层必须是对象")]
    checks.append(Check("结果 JSON 可解析", "PASS", path.name))
    bad = [(p, v) for p, v in _walk_numbers(data) if not math.isfinite(v)]
    checks.append(Check("数值有限性", "FAIL" if bad else "PASS", f"非有限值：{bad}" if bad else "所有数值均为有限值"))
    checks.append(_check_claims(data.get("claims"), path.parent))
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
