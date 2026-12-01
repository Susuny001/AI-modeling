from pathlib import Path

import pytest

from modeling_lab import cli
from modeling_lab.utils import read_json


def test_unassigned_solver_does_not_run_the_demo(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "find_root", lambda: tmp_path)
    problem = tmp_path / "problem.md"
    problem.write_text("一项需要另行选择模型的新题。", encoding="utf-8")
    assert cli.main(["new", "new-problem", str(problem)]) == 0

    with pytest.raises(SystemExit) as error:
        cli.main(["run", "new-problem"])

    assert error.value.code == 2
    assert "实验尚未选择求解器" in capsys.readouterr().err
    run = tmp_path / "EXPERIMENTS" / "new-problem"
    assert read_json(run / "run_state.json")["completed"] == {}
    assert not (run / "paper.md").exists()

    assert cli.main(["run", "new-problem", "--solver", "demo"]) == 0
    assert cli.main(["resume", "new-problem"]) == 0
    state = read_json(run / "run_state.json")
    assert state["solver"] == "demo"
    assert "paper" in state["completed"]
