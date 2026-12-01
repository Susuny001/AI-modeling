from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .demo import DemoRegressionSolver
from .engine import ModelingEngine
from .knowledge import load_cards, load_project_cards, rank_methods, validate_card_directory
from .learning import LearningStore
from .utils import read_json


def find_root() -> Path:
    return Path(__file__).resolve().parents[2]


def get_solver(name: str):
    if name == "auto":
        raise ValueError("实验尚未选择求解器。用 --solver 指定 2009A、2020A、2021B 或已配置的 generic；只检查流程时选 demo。")
    if name == "demo":
        return DemoRegressionSolver()
    if name == "generic":
        try:
            from .generic_llm import GenericLLMSolver
            return GenericLLMSolver()
        except Exception as exc:
            raise RuntimeError(f"通用大模型求解器不可用：{exc}") from exc
    from .benchmark_solvers import get_benchmark_solver
    return get_benchmark_solver(name)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="modeling-lab", description="中文数学建模实验室")
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("new", help="新建实验")
    new.add_argument("run_id"); new.add_argument("problem"); new.add_argument("--solver", default="auto"); new.add_argument("--blind", action="store_true")
    for name in ("run", "resume"):
        cmd = sub.add_parser(name, help="运行或恢复实验")
        cmd.add_argument("run_id"); cmd.add_argument("--solver", default=None)
    status = sub.add_parser("status", help="查看实验状态")
    status.add_argument("run_id", nargs="?")
    reopen = sub.add_parser("reopen", help="从指定阶段重算，并使后续旧结论失效")
    reopen.add_argument("run_id"); reopen.add_argument("stage")
    unlock = sub.add_parser("unlock-comparison", help="封存已完成盲测并允许公开论文对照")
    unlock.add_argument("run_id")
    methods = sub.add_parser("methods", help="检索方法卡")
    methods.add_argument("query")
    sub.add_parser("doctor", help="检查项目环境")
    sub.add_parser("learn-status", help="查看持续学习、复盘和进化状态")
    proposal = sub.add_parser("learn-proposal", help="登记待验证改进提案 JSON")
    proposal.add_argument("proposal_json")
    validate = sub.add_parser("learn-validate", help="用实际测试报告验证改进提案")
    validate.add_argument("proposal_id"); validate.add_argument("report_json")
    promote = sub.add_parser("learn-promote", help="启用已验证知识卡")
    promote.add_argument("proposal_id"); promote.add_argument("knowledge_card")
    award = sub.add_parser("learn-award", help="登记已完成的事后获奖论文核验与对照研究")
    award.add_argument("run_id"); award.add_argument("study_json")
    rollback = sub.add_parser("learn-rollback", help="停用一项已启用知识，不删除历史")
    rollback.add_argument("proposal_id"); rollback.add_argument("reason")
    holdout = sub.add_parser("learn-holdout", help="锁定独立验收题，禁止用于改进")
    holdout.add_argument("holdout_id"); holdout.add_argument("note"); holdout.add_argument("source_files", nargs="+")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = find_root()
    engine = ModelingEngine(root)
    if args.command == "new":
        run = engine.new_run(args.run_id, Path(args.problem), args.solver, args.blind)
        print(f"已创建：{run}")
    elif args.command in {"run", "resume"}:
        state_path = root / "EXPERIMENTS" / args.run_id / "run_state.json"
        state = read_json(state_path)
        solver_name = args.solver or state.get("solver", "auto")
        try:
            solver = get_solver(solver_name)
        except (ValueError, RuntimeError) as error:
            parser.error(str(error))
        engine.resume(args.run_id, solver, solver_name=solver_name)
        print(f"完成：{root / 'EXPERIMENTS' / args.run_id / 'paper.md'}")
    elif args.command == "status":
        base = root / "EXPERIMENTS"
        states = [base / args.run_id / "run_state.json"] if args.run_id else sorted(base.glob("*/run_state.json"))
        if not states:
            print("还没有实验。")
        for path in states:
            state = read_json(path)
            print(f"{state['run_id']}：下一阶段 {state['current_stage']}；已完成 {len(state['completed'])}/10；失败 {len(state['failures'])}")
    elif args.command == "reopen":
        engine.reopen(args.run_id, args.stage)
        print(f"已使 {args.run_id} 的 {args.stage} 及后续阶段失效；请用 resume 恢复。")
    elif args.command == "unlock-comparison":
        seal = engine.unlock_comparison(args.run_id)
        print(f"盲测已封存：{seal}。现在可以查阅公开优秀论文，事后改进须另建实验。")
    elif args.command == "methods":
        for card, score, hits in rank_methods(args.query, load_project_cards(root)):
            print(f"{card.title}（{card.slug}，匹配分 {score}）：{', '.join(hits)}")
    elif args.command == "learn-status":
        store = LearningStore(root); store.ensure()
        print((root / "CONTINUOUS_LEARNING_ENGINE" / "LEARNING_STATE.md").read_text(encoding="utf-8"))
    elif args.command == "learn-proposal":
        store = LearningStore(root)
        proposal_id = store.create_proposal(read_json(Path(args.proposal_json)))
        print(f"已登记待验证提案：{proposal_id}")
    elif args.command == "learn-validate":
        LearningStore(root).validate_proposal(args.proposal_id, Path(args.report_json))
        print(f"提案 {args.proposal_id} 已通过报告检查，可进入知识晋升。")
    elif args.command == "learn-promote":
        path = LearningStore(root).promote_proposal(args.proposal_id, Path(args.knowledge_card))
        print(f"已启用验证知识：{path}")
    elif args.command == "learn-award":
        record = LearningStore(root).register_award_research(root / "EXPERIMENTS" / args.run_id, Path(args.study_json))
        print(f"获奖论文研究已登记：{record['status']}；版本 {record['version']}。未核实缺口仍保留。")
    elif args.command == "learn-rollback":
        LearningStore(root).rollback_knowledge(args.proposal_id, args.reason)
        print(f"已回滚 {args.proposal_id}；历史文件保留。")
    elif args.command == "learn-holdout":
        LearningStore(root).lock_holdout(args.holdout_id, [Path(p) for p in args.source_files], args.note)
        print(f"已锁定独立保留题 {args.holdout_id}，不得用于改进。")
    elif args.command == "doctor":
        errors = validate_card_directory(root / "KNOWLEDGE" / "METHOD_CARDS")
        import numpy, scipy, pandas, sympy, sklearn, statsmodels, matplotlib
        print(f"项目根目录：{root}")
        print(f"Python：{sys.version.split()[0]}；NumPy：{numpy.__version__}；SciPy：{scipy.__version__}")
        print(f"方法卡：{len(load_project_cards(root))} 张（含已验证升级）；完整性错误：{len(errors)}")
        for error in errors: print(" - " + error)
        return 1 if errors else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
