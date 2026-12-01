import json

import pytest

from modeling_lab import generic_llm
from modeling_lab.llm import OpenAICompatibleClient


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("MODELING_LAB_API_BASE", "https://example.test/v1")
    monkeypatch.setenv("MODELING_LAB_MODEL", "test-model")
    return OpenAICompatibleClient()


@pytest.mark.parametrize(
    ("response", "error"),
    [
        ("[]", "顶层必须是对象"),
        ('{"value": NaN}', "非有限数值"),
        ('{"value": 1e999}', "非有限数值"),
    ],
)
def test_json_rejects_invalid_stage_payloads(client, monkeypatch, response, error):
    monkeypatch.setattr(client, "complete", lambda *args: response)
    with pytest.raises(ValueError, match=error):
        client.json("数学建模任务", "题面")


def test_analysis_preserves_reported_gaps_and_cites_the_actual_input(client, monkeypatch, tmp_path):
    problem = "计算近七天日均销量。附件中的销量表尚未提供。"

    def respond(system, user, json_only):
        assert json_only
        assert "题面资料" in system
        assert json.loads(user) == {"problem_text": problem}
        return json.dumps({
            "title": "销量统计",
            "summary": "对七天销量求平均。",
            "questions": ["输出七天日均销量，单位为件/日。"],
            "missing_inputs": ["七天销量表"],
        })

    monkeypatch.setattr(client, "complete", respond)
    monkeypatch.setattr(generic_llm, "OpenAICompatibleClient", lambda: client)
    analysis = generic_llm.GenericLLMSolver().analyze(tmp_path, problem)
    assert analysis["missing_inputs"] == ["七天销量表"]
    assert analysis["sources"] == ["用户提供的原始题目 problem.md"]


def test_analysis_rejects_a_response_without_deliverables(client, monkeypatch, tmp_path):
    monkeypatch.setattr(client, "complete", lambda *args: '{"title":"销量统计","summary":"统计销量"}')
    monkeypatch.setattr(generic_llm, "OpenAICompatibleClient", lambda: client)
    with pytest.raises(ValueError, match="逐问交付物"):
        generic_llm.GenericLLMSolver().analyze(tmp_path, "计算近七天日均销量。")
