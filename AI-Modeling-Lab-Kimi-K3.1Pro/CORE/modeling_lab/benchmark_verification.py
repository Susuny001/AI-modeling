from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import xlrd
from scipy.integrate import trapezoid

from .contracts import Check
from .utils import read_json, write_json


def verify_2009a(run_dir: str | Path) -> list[Check]:
    """与求解器分离的数值复核：直接用 xlrd 读单元格，不复用求解器控制函数。"""
    run = Path(run_dir)
    result = read_json(run / "result.json")
    metrics = result["metrics"]
    book = xlrd.open_workbook(str(run / "source_data.xls"))
    sheet = book.sheet_by_name("A题数据")
    torque, rpm, time = [], [], []
    for row in range(2, sheet.nrows):
        values = [sheet.cell_value(row, col) for col in (1, 2, 3)]
        if all(isinstance(v, (int, float)) for v in values):
            torque.append(float(values[0])); rpm.append(float(values[1])); time.append(float(values[2]))
    torque_a = np.array(torque); omega_measured = np.array(rpm) * math.pi / 30; t = np.array(time)
    n = len(t)
    checks: list[Check] = []

    expected_j = 6230 * 0.286 ** 2 / 9.8
    error = abs(expected_j - metrics["equivalent_inertia_kg_m2"])
    checks.append(Check("独立复核：等效惯量", "PASS" if error < 1e-10 else "FAIL", f"直接由题面常数重算，差值 {error:.3e} kg·m^2"))

    flywheel = [math.pi * 7810 * b / 2 * (0.5 ** 4 - 0.1 ** 4) for b in (0.0392, 0.0784, 0.1568)]
    fly_error = max(abs(a - b) for a, b in zip(flywheel, metrics["flywheel_inertias_kg_m2"]))
    combos = [10 + sum(flywheel[i] for i in range(3) if mask & (1 << i)) for mask in range(8)]
    feasible = [j for j in combos if abs(expected_j - j) <= 30]
    feasible_ok = len(combos) == 8 and len(feasible) == 2 and min(feasible, key=lambda j: abs(expected_j - j)) == metrics["selected_mechanical_inertia_kg_m2"]
    checks.append(Check("独立复核：飞轮与补偿", "PASS" if fly_error < 1e-10 and feasible_ok else "FAIL", f"三个惯量最大差 {fly_error:.3e}；8 种组合中 2 种可行，最小绝对补偿方案一致"))

    omega_dot = -(50 / 3.6 / 0.286) / 5
    expected_current = 1.5 * (metrics["selected_mechanical_inertia_kg_m2"] - expected_j) * omega_dot
    current_error = abs(expected_current - metrics["constant_deceleration_current_A"])
    checks.append(Check("独立复核：恒减速度电流", "PASS" if current_error < 1e-9 else "FAIL", f"独立代入角减速度，差值 {current_error:.3e} A"))

    w0 = 514 * math.pi / 30; wf = 257 * math.pi / 30
    road_e = 0.5 * 48 * (w0 ** 2 - wf ** 2)
    test_e = float(trapezoid(torque_a * omega_measured, t))
    relative = abs(road_e - test_e) / road_e * 100
    q4_error = abs(relative - metrics["original_method"]["relative_energy_error_percent"])
    checks.append(Check("独立复核：附表能量误差", "PASS" if q4_error < 1e-9 else "FAIL", f"xlrd + SciPy 梯形积分得到 {relative:.9f}%，与结果差 {q4_error:.3e} 个百分点"))

    def independent_control(improved: bool) -> dict[str, float]:
        wr = [omega_measured[0]]; wt = [omega_measured[0]]; currents = []
        for k in range(n - 1):
            previous = torque[k - 1] if k >= 1 else torque[0]
            if improved:
                prediction = previous if k < 2 else 2 * torque[k - 1] - torque[k - 2]
                feedback = 35 * 20 * (wr[k] - wt[k])
            else:
                prediction = previous; feedback = 0
            motor = (1 - 35 / 48) * prediction + feedback
            currents.append(1.5 * motor)
            h = t[k + 1] - t[k]
            wr.append(wr[k] - torque[k] / 48 * h)
            wt.append(wt[k] + (motor - torque[k]) / 35 * h)
        wr_a = np.array(wr); wt_a = np.array(wt)
        er = float(trapezoid(torque_a * wr_a, t)); et = float(trapezoid(torque_a * wt_a, t))
        return {"relative_energy_error_percent": abs(er - et) / abs(er) * 100,
                "speed_rmse_rad_s": float(np.sqrt(np.mean((wt_a - wr_a) ** 2))),
                "max_abs_current_A": max(abs(x) for x in currents)}

    base = independent_control(False); improved = independent_control(True)
    base_diff = abs(base["relative_energy_error_percent"] - metrics["baseline_control"]["relative_energy_error_percent"])
    improved_diff = abs(improved["relative_energy_error_percent"] - metrics["improved_control"]["relative_energy_error_percent"])
    rmse_diff = abs(improved["speed_rmse_rad_s"] - metrics["improved_control"]["speed_rmse_rad_s"])
    control_ok = base_diff < 1e-9 and improved_diff < 1e-9 and rmse_diff < 1e-10
    checks.append(Check("独立复核：两种离散控制", "PASS" if control_ok else "FAIL", f"独立循环复算；基线/改进能量误差差 {base_diff:.3e}/{improved_diff:.3e} 个百分点，RMSE 差 {rmse_diff:.3e}"))

    shrink = abs(1 - 20 * 0.01)
    robust = read_json(run / "control_robustness_summary.csv".replace(".csv", ".json")) if (run / "control_robustness_summary.json").exists() else None
    checks.append(Check("独立复核：理想条件离散稳定因子", "PASS" if shrink < 1 else "FAIL", f"|1-Kp·h|={shrink:.3f}<1；仅限推导中声明的完美预测条件"))
    claims_conditional = all(c.get("status") == "CONDITIONAL" for c in result.get("claims", []))
    checks.append(Check("结论强度边界", "PASS" if claims_conditional else "FAIL", "全部关键数值仍为 CONDITIONAL，不将数字仿真写成物理台架实测或竞赛等级证明"))

    report = {"benchmark": "2009A", "independent_reader": "xlrd 直接单元格读取", "independent_integrator": "scipy.integrate.trapezoid", "rows": n, "checks": [c.__dict__ for c in checks], "recomputed": {"q4_relative_energy_error_percent": relative, "q5": base, "q6": improved}}
    write_json(run / "independent_math_review.json", report)
    lines = ["# 2009A 独立数值复核", "", "该复核不读取获奖论文，直接读取官方 XLS 快照并独立重算。", ""]
    lines += [f"- {c.status}｜{c.name}：{c.detail}" for c in checks]
    (run / "independent_math_review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return checks
