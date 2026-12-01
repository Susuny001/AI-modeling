import pytest

from modeling_lab.review import audit_result
from modeling_lab.utils import write_json


@pytest.mark.parametrize("evidence", [[], ["missing.csv"], ["tables"]])
def test_claim_requires_at_least_one_existing_file(tmp_path, evidence):
    (tmp_path / "tables").mkdir()
    result = write_json(tmp_path / "result.json", {
        "claims": [
            {"claim_id": "C1", "text": "记录一个观测量", "value": 3, "evidence_paths": evidence},
        ],
    })
    check = next(check for check in audit_result(result) if check.name == "关键主张可追溯")
    assert check.status == "FAIL"


def test_audit_accepts_a_documented_exact_integer(tmp_path):
    (tmp_path / "proof.md").write_text("结果采用任意精度整数。", encoding="utf-8")
    result = write_json(tmp_path / "result.json", {
        "claims": [
            {"claim_id": "C1", "text": "整数计算", "value": 10**400, "evidence_paths": ["proof.md"]},
        ],
    })
    assert all(check.status == "PASS" for check in audit_result(result))
