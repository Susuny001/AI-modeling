from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .contracts import Check
from .utils import read_json, sha256_file


def render_paper(run_dir: str | Path) -> str:
    run = Path(run_dir)
    analysis = read_json(run / "analysis.json")
    candidates = read_json(run / "candidates.json")
    derivation = read_json(run / "derivation.json")
    result = read_json(run / "result.json")
    validation = read_json(run / "validation.json")
    improvement = read_json(run / "improvement.json")
    review = read_json(run / "review.json")
    title = analysis.get("title", run.name)
    lines = [
        f"# {title}：数学建模论文初稿", "",
        "> 本稿由证据文件自动组装。初稿不等于通过竞赛评审；条件与局限见文末。", "",
        "## 摘要", "",
        analysis.get("summary", "本题已按结构化流程完成分析，结论强度以审查结果为准。"), "",
        "**摘要中的主要数值结果（均为条件性结论）：**", "",
    ]
    for claim in result.get("claims", []):
        unit = claim.get("unit") or ""
        lines.append(f"- {claim.get('text','')}：{claim.get('value')} {unit}")
    lines += [
        "", "**关键词：** " + "；".join(analysis.get("keywords", ["数学建模", "实验验证"])), "",
        "## 1. 问题重述与拆解", "",
    ]
    for index, question in enumerate(analysis.get("questions", []), 1):
        lines.append(f"{index}. {question}")
    if not analysis.get("questions"):
        lines.append(analysis.get("problem_summary", "见原始题目文件 problem.md。"))
    if analysis.get("missing_inputs"):
        lines += ["", "### 待补充的数据与条件", ""]
        lines.extend(f"- {item}" for item in analysis["missing_inputs"])
    lines += ["", "## 2. 模型假设与符号", ""]
    for item in derivation.get("assumptions", []):
        lines.append(f"- {item}")
    lines += ["", "| 符号 | 含义 | 单位 |", "|---|---|---|"]
    for symbol in derivation.get("symbols", []):
        lines.append(f"| {symbol.get('name','')} | {symbol.get('meaning','')} | {symbol.get('unit','')} |")
    lines += ["", "## 3. 候选模型比较与选择", ""]
    for candidate in candidates.get("candidates", []):
        lines.append(f"### {candidate.get('name','未命名模型')}")
        lines.append(f"- 适用理由：{candidate.get('pros','')}")
        lines.append(f"- 局限：{candidate.get('cons','')}")
        lines.append(f"- 决策：{candidate.get('decision','待定')}；{candidate.get('reason','')}")
    lines += ["", "## 4. 模型建立与推导", "", derivation.get("markdown", "见 derivation.md。"), "",
              "## 5. 求解算法与实现", "", result.get("algorithm", "算法与停止条件见 result.json 和求解源码。"), "",
              "## 6. 结果", ""]
    for claim in result.get("claims", []):
        unit = claim.get("unit") or ""
        evidence = "、".join(f"`{p}`" for p in claim.get("evidence_paths", []))
        lines.append(f"- **{claim.get('text','')}**：{claim.get('value')} {unit}（{claim.get('status','CONDITIONAL')}）。证据：{evidence}。")
    lines += ["", "## 7. 实验验证", "", validation.get("interpretation", "见 validation.json/csv。"), ""]
    for check in validation.get("checks", []):
        lines.append(f"- {check.get('name','检查')}：{check.get('status','INCONCLUSIVE')}。{check.get('detail','')}")
    lines += ["", "## 8. 模型改进", "", improvement.get("summary", "未触发额外改进；保留当前模型限制。"), "",
              "## 9. 独立审查", ""]
    for check in review.get("checks", []):
        lines.append(f"- {check.get('status')}: {check.get('name')}——{check.get('detail')}")
    lines += ["", "## 10. 模型局限与可复现性", "",
              improvement.get("limitations", "结论仅在题设和已声明假设内成立；未覆盖的情形需另行实验。"), "",
              f"- 结果文件 SHA256：`{sha256_file(run / 'result.json')}`。",
              "- 运行状态：`run_state.json`；实验数据：`validation.json` 及相关 CSV。",
              "- 本文仅引用实际存在的机器可读结果，不据此外推竞赛奖项水平。", "",
              "## 参考资料", ""]
    for source in analysis.get("sources", []):
        lines.append(f"- {source}")
    if (run / "sources.json").is_file():
        lines.append("- 专项数据来源和文件指纹见 `sources.json`。")
    return "\n".join(lines) + "\n"
