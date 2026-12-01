from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

from .llm import OpenAICompatibleClient
from .utils import atomic_write_text, read_json, sha256_file

ALLOWED_IMPORTS = {"numpy", "scipy", "pandas", "sympy", "sklearn", "statsmodels", "matplotlib", "math", "json", "pathlib", "itertools", "functools", "collections"}


def audit_generated_code(code: str) -> None:
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            for name in names:
                if name.split(".")[0] not in ALLOWED_IMPORTS:
                    raise ValueError(f"生成代码使用了未允许依赖：{name}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec", "compile", "__import__"}:
            raise ValueError(f"生成代码含禁止调用：{node.func.id}")


class GenericLLMSolver:
    """通用题适配器。静态审计 + 子进程超时不是安全沙箱，不可用于不可信代码。"""

    def __init__(self) -> None:
        self.client = OpenAICompatibleClient()

    def analyze(self, run_dir: Path, problem: str) -> dict[str, Any]:
        data = self.client.json("你是题目分析 Agent。只依据题设，不编造数据。输出 title,summary,questions,keywords,sources。questions 为逐问字符串数组，sources 至少含原题；未知写未知。", problem)
        data.setdefault("sources", ["用户提供的原始题目 problem.md"])
        return data

    def candidates(self, run_dir: Path, problem: str) -> dict[str, Any]:
        analysis = (run_dir / "analysis.json").read_text(encoding="utf-8")
        return self.client.json("你是数学建模 Agent。至少提出两个有实际区别且合理的候选，输出 candidates 数组。每项含 name,pros,cons,decision,reason。decision 只能是待计算比较、采用或淘汰，并说明依据。", problem + "\n" + analysis)

    def derivation(self, run_dir: Path, problem: str) -> dict[str, Any]:
        context = (run_dir / "candidates.json").read_text(encoding="utf-8")
        return self.client.json("你是数学建模 Agent。输出 symbols（name/meaning/unit 数组）、assumptions（数组）、markdown。markdown 必须逐步定义变量、目标、约束、边界/初值、量纲和公式，不得跳过推导依据。", problem + "\n" + context)

    def _generate_code(self, run_dir: Path, problem: str, kind: str, extra: str = "") -> dict[str, Any]:
        target = "computed.json" if kind == "solve" else "computed_validation.json"
        schema = "algorithm 字符串和 claims 数组；每条 claim 含 claim_id,text,value,unit,evidence_paths,status" if kind == "solve" else "checks 数组（name/status/detail）和 interpretation 字符串"
        system = f"""你是编程与实验 Agent。生成 python_code 和说明。脚本在实验目录运行，只能读取该目录的 problem.md/input.json/result.json 及已有 CSV，只能写 {target}、CSV 和 PNG。禁止联网、安装包、删除文件、访问其他目录。可用 NumPy/SciPy/Pandas/SymPy/Sklearn/Statsmodels/Matplotlib。必须实际计算，不得编造输出。{target} 顶层含 {schema}。代码不得用 eval/exec。返回 JSON：python_code 字符串，notes 字符串。"""
        response = self.client.json(system, problem + "\n" + extra)
        code = response["python_code"]
        audit_generated_code(code)
        code_path = run_dir / ("generated_solution.py" if kind == "solve" else "generated_validation.py")
        atomic_write_text(code_path, code)
        env = {k: v for k, v in os.environ.items() if not any(secret in k.upper() for secret in ("API_KEY", "TOKEN", "SECRET"))}
        proc = subprocess.run([sys.executable, str(code_path)], cwd=run_dir, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, env=env)
        atomic_write_text(run_dir / f"{kind}_stdout.log", proc.stdout)
        atomic_write_text(run_dir / f"{kind}_stderr.log", proc.stderr)
        if proc.returncode:
            raise RuntimeError(f"生成代码运行失败，退出码 {proc.returncode}；见 {kind}_stderr.log")
        output_path = run_dir / target
        if not output_path.exists():
            raise RuntimeError(f"代码未生成 {target}")
        data = read_json(output_path)
        data["code_sha256"] = sha256_file(code_path)
        return data

    def solve(self, run_dir: Path, problem: str) -> dict[str, Any]:
        extra = (run_dir / "derivation.json").read_text(encoding="utf-8")
        return self._generate_code(run_dir, problem, "solve", extra)

    def validate(self, run_dir: Path, problem: str) -> dict[str, Any]:
        extra = "已有结果：\n" + (run_dir / "result.json").read_text(encoding="utf-8")
        return self._generate_code(run_dir, problem, "validation", extra)

    def improve(self, run_dir: Path, problem: str) -> dict[str, Any]:
        context = (run_dir / "validation.json").read_text(encoding="utf-8")
        decision = self.client.json("你是实验诊断 Agent。根据验证输出 needs_revision 布尔值、summary、limitations。证据不足时必须 needs_revision=true 或明确保留条件性结论。", context)
        if not decision.get("needs_revision"):
            return decision
        (run_dir / "result.json").replace(run_dir / "baseline_result.json")
        revised = self._generate_code(run_dir, problem + "\n请针对验证问题修改模型并比较前后结果。", "solve", context)
        atomic_write_text(run_dir / "result.json", json.dumps(revised, ensure_ascii=False, indent=2))
        decision["summary"] += " 已生成修订代码、保存基线结果并重算；修订结果仍需再次独立验证。"
        return decision
