from __future__ import annotations

from typing import Any


def attach_observed_anchors(
    observations: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    *,
    group_key: str,
    temperature_key: str,
    observed_value_key: str,
    predicted_value_key: str,
    exploration_threshold: float,
) -> list[dict[str, Any]]:
    """给模型推荐点附最近同组实测锚点；所有推荐始终要求实验确认。"""
    if exploration_threshold < 0:
        raise ValueError("探索降级阈值不能为负数")
    audited = []
    for candidate in candidates:
        peers = [row for row in observations if row[group_key] == candidate[group_key]]
        if not peers:
            raise ValueError(f"候选点没有同组实测锚点：{candidate[group_key]}")
        temp = float(candidate[temperature_key])
        anchor = min(peers, key=lambda row: (abs(float(row[temperature_key]) - temp), float(row[temperature_key])))
        observed = float(anchor[observed_value_key])
        predicted = float(candidate[predicted_value_key])
        temperatures = [float(row[temperature_key]) for row in peers]
        endpoint = abs(temp - min(temperatures)) < 1e-9 or abs(temp - max(temperatures)) < 1e-9
        deviation = predicted - observed
        downgraded = endpoint or abs(deviation) > exploration_threshold
        audited.append({
            **candidate,
            "anchor_temperature": float(anchor[temperature_key]),
            "anchor_observed_value": observed,
            "predicted_minus_anchor": deviation,
            "absolute_anchor_deviation": abs(deviation),
            "temperature_endpoint": endpoint,
            "recommendation_class": "EXPLORATION" if downgraded else "MODEL_CANDIDATE",
            "requires_experiment": True,
            "audit_rule": f"端点或|预测-锚点|>{exploration_threshold:g}时只列探索；所有候选均需实验",
        })
    return audited
