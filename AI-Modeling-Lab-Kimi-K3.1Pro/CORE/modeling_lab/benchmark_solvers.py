from __future__ import annotations

import json
import math
import shutil
from itertools import combinations
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .utils import read_json, sha256_file, write_json


class CUMCM2009ASolver:
    """2009A 独立盲测求解器。只读官方题面和原始数据，不读取优秀论文。"""

    title = "2009A 制动器试验台的控制方法分析"

    def analyze(self, run_dir: Path, problem: str) -> dict[str, Any]:
        return {
            "title": self.title,
            "summary": "以转动动力学和能量等效为主线，依次求等效惯量、飞轮组合与补偿电流；再用附表评价原方法，比较滞后转矩前馈与带转矩预测、转速反馈的离散控制。",
            "questions": [
                "由单轮载荷和滚动半径求等效转动惯量。",
                "计算三个环形飞轮惯量，枚举机械惯量并确定补偿量。",
                "建立电流依赖可观测转速/转矩的模型，并求恒减速度情形的电流。",
                "用能量误差和转速跟踪评价附表控制方法。",
                "设计仅使用前一时段观测量的电流控制方法并评价。",
                "针对一拍滞后和转速偏差设计改进方法，做敏感性与稳健性检验。",
            ],
            "keywords": ["转动动力学", "能量等效", "离散控制", "前馈反馈", "能量误差"],
            "sources": [
                "官方题面：https://www.mcm.edu.cn/html_cn/node/50a7a9fc36c5ce6fd242dbbc1da5878e.html",
                "官方 DOC：https://www.mcm.edu.cn/upload_cn/node/10/hwd1KstN1e7c7276f334833bdbc040c73bc39714.doc",
                "官方 XLS：https://www.mcm.edu.cn/upload_cn/node/10/NCgoFEh1193f3b5142994270563ae526bb76a14c.xls",
                "盲测约束：完成前未检索或阅读 2009A 获奖论文。",
            ],
        }

    def candidates(self, run_dir: Path, problem: str) -> dict[str, Any]:
        return {"candidates": [
            {"name": "能量等效与刚体转动动力学", "pros": "直接对应题设能量等效原则，变量和量纲明确，可得到解析电流关系。", "cons": "依赖制动转矩可测、主轴与车轮角速度一致等理想化假设。", "decision": "采用", "reason": "这是第1～3问的物理基础，也是后续控制模型的共同基准。"},
            {"name": "前一时段转矩前馈控制", "pros": "只需上一时段制动转矩，计算简单，严格满足第5问的信息限制。", "cons": "当前转矩用上一拍代替，转矩变化时产生滞后和转速偏差。", "decision": "采用为基线", "reason": "与实际离散控制周期相容，可量化能量误差。"},
            {"name": "转矩线性预测与转速误差反馈", "pros": "同时利用前两个转矩和当前转速差，能修正一拍滞后及累积偏差。", "cons": "预测可能放大测量噪声，反馈增益过大造成离散不稳定。", "decision": "作为改进候选", "reason": "第6问要求完善第5问；通过稳定性推导、参数扰动和噪声实验决定是否保留。"},
        ]}

    def derivation(self, run_dir: Path, problem: str) -> dict[str, Any]:
        symbols = [
            {"name": "G", "meaning": "单轮承受载荷（重量）", "unit": "N"},
            {"name": "g", "meaning": "重力加速度，取 9.8", "unit": "m/s^2"},
            {"name": "r", "meaning": "车轮滚动半径", "unit": "m"},
            {"name": "J_eq", "meaning": "路试等效转动惯量", "unit": "kg·m^2"},
            {"name": "J_m", "meaning": "试验台机械惯量", "unit": "kg·m^2"},
            {"name": "omega", "meaning": "主轴角速度", "unit": "rad/s"},
            {"name": "M_b", "meaning": "制动转矩的大小，正值表示阻碍转动", "unit": "N·m"},
            {"name": "M_e", "meaning": "电动机电磁转矩，正值表示驱动", "unit": "N·m"},
            {"name": "I", "meaning": "电动机驱动电流，与 M_e 同号", "unit": "A"},
            {"name": "h", "meaning": "离散控制步长", "unit": "s"},
            {"name": "K_p", "meaning": "转速偏差反馈增益", "unit": "1/s"},
        ]
        assumptions = [
            "轮胎无滑动且主轴角速度与车轮角速度一致，因此 v=r·omega。",
            "忽略车轮自身转动能量、观测误差和随机误差；附加噪声实验仅用于检验控制器稳健性。",
            "电流比例系数为 1.5 A/(N·m)，即 I=1.5 M_e；正电流驱动主轴，负电流提供反向转矩。",
            "离散仿真中，每个 10 ms 时段内制动转矩和电流按时段起点值保持不变。",
            "第5～6问的控制评价把附表制动转矩序列作为外生输入；这是受数据限制的数字仿真，不等同于重新进行物理台架试验。",
        ]
        markdown = r"""### 4.1 等效转动惯量（第1问）

以下每一步都标明依据，不省略用户点名的能量等效关系。

\[
E_{\text{平动}}=\frac12 m v^2
\quad\text{（质点/平动刚体动能定义）}
\]
\[
m=\frac{G}{g}
\quad\text{（载荷 }G\text{ 是重量而非质量）}
\]
\[
v=r\omega
\quad\text{（纯滚动、无滑动的线速度与角速度关系）}
\]
\[
E_{\text{转动}}=\frac12 J_{\mathrm{eq}}\omega^2
\quad\text{（定轴转动动能定义）}
\]
令两种运动在相同角速度下动能相等：
\[
\frac12\frac{G}{g}(r\omega)^2=\frac12J_{\mathrm{eq}}\omega^2
\quad\text{（题设的模拟试验能量等效原则）}
\]
两边依次乘以 \(2\)、除以 \(\omega^2\)（\(\omega\neq0\)），得到
\[
\boxed{J_{\mathrm{eq}}=\frac{G r^2}{g}}.
\]
量纲检查：\(\mathrm{N\,m^2/(m/s^2)}=\mathrm{kg\,m^2}\)，与转动惯量一致。

### 4.2 环形飞轮惯量（第2问）

设外半径为 \(R\)、内半径为 \(r_0\)、厚度为 \(b\)、密度为 \(\rho\)。取半径为 \(s\)、宽度为 \(\mathrm ds\) 的薄环：
\[
\mathrm dm=\rho\,b\,2\pi s\,\mathrm ds
\quad\text{（薄环体积乘密度）}
\]
\[
J=\int_{r_0}^{R}s^2\,\mathrm dm
\quad\text{（转动惯量定义 }J=\int s^2\mathrm dm\text{）}
\]
代入上一行：
\[
J=2\pi\rho b\int_{r_0}^{R}s^3\,\mathrm ds
\quad\text{（合并常数 }2\pi\rho b\text{）}
\]
\[
J=2\pi\rho b\left[\frac{s^4}{4}\right]_{r_0}^{R}
\quad\text{（幂函数积分 }\int s^3\mathrm ds=s^4/4\text{）}
\]
\[
\boxed{J=\frac{\pi\rho b}{2}(R^4-r_0^4)}
=\frac{\pi\rho b}{2}(R^2-r_0^2)(R^2+r_0^2).
\]
三个飞轮与基础惯量作子集枚举，不做四舍五入凑数。对任一机械惯量，定义补偿惯量
\[
J_c=J_{\mathrm{eq}}-J_m
\quad\text{（定义式：机械不足为正，机械过量为负）}.
\]
两个满足 \(|J_c|\leq30\) 的方案都保留，再以 \(|J_c|\) 较小为选取准则。

### 4.3 电流观测模型（第3问）

路试只受制动转矩，取转动正方向：
\[
J_{\mathrm{eq}}\dot\omega=-M_b
\quad\text{（路试定轴转动方程）}.
\]
台架同时受电机驱动转矩和制动转矩：
\[
J_m\dot\omega=M_e-M_b
\quad\text{（台架定轴转动方程）}.
\]
由路试方程得 \(M_b=-J_{\mathrm{eq}}\dot\omega\)，代入台架方程：
\[
J_m\dot\omega=M_e+J_{\mathrm{eq}}\dot\omega
\quad\text{（用同一时刻、同一制动过程的 }M_b\text{ 替换）}.
\]
两边减去 \(J_{\mathrm{eq}}\dot\omega\)：
\[
(J_m-J_{\mathrm{eq}})\dot\omega=M_e
\quad\text{（等式两边做同一减法）}.
\]
因此
\[
\boxed{M_e=(J_m-J_{\mathrm{eq}})\dot\omega},\qquad
\boxed{I=1.5(J_m-J_{\mathrm{eq}})\dot\omega}.
\]
等价地，用制动转矩表示：由 \(M_b=-J_{\mathrm{eq}}\dot\omega\) 得
\(\dot\omega=-M_b/J_{\mathrm{eq}}\)，代入上式：
\[
\boxed{I=1.5\left(1-\frac{J_m}{J_{\mathrm{eq}}}\right)M_b}.
\]
第3问的恒减速度情形还满足
\[
\dot\omega=\frac{0-v_0/r}{5}=-\frac{v_0}{5r}
\quad\text{（恒定角减速度与 }v=r\omega\text{）}.
\]

### 4.4 第4问的能量误差

路试制动器消耗能量按等效惯量的动能减少量计算：
\[
E_R=\frac12J_{\mathrm{eq}}(\omega_0^2-\omega_f^2).
\]
台架制动器消耗能量由实测转矩对角位移作功：
\[
E_T=\int_{t_0}^{t_f}M_b(t)\omega(t)\,\mathrm dt
\approx\operatorname{trapz}(M_{b,k}\omega_k,t_k).
\]
定义
\[
\Delta E=E_R-E_T,\qquad \delta_E=\frac{|\Delta E|}{E_R}\times100\%.
\]
另外计算实测转速相对首末转速线性插值的 RMSE，防止只看总能量而忽略过程偏离。

### 4.5 第5问：前一转矩前馈

在时段 \(k\) 只能使用 \(M_{b,k-1}\)，把连续电流模型离散化：
\[
\boxed{I_k=1.5\left(1-\frac{J_m}{J_{\mathrm{eq}}}\right)M_{b,k-1}},\qquad
M_{e,k}=I_k/1.5.
\]
每一步分别推进理想路试与台架：
\[
\omega_{R,k+1}=\omega_{R,k}-\frac{M_{b,k}}{J_{\mathrm{eq}}}h
\quad\text{（路试方程的显式欧拉离散）},
\]
\[
\omega_{T,k+1}=\omega_{T,k}+\frac{M_{e,k}-M_{b,k}}{J_m}h
\quad\text{（台架方程的显式欧拉离散）}.
\]
该式没有把当前未知转矩偷换成已知量；首时段用首个观测转矩初始化。

### 4.6 第6问：预测加反馈

先用两个历史转矩作一阶线性外推：
\[
\widehat M_{b,k}=M_{b,k-1}+\alpha(M_{b,k-1}-M_{b,k-2}),
\]
其中 \(\alpha=1\) 表示线性预测，\(\alpha=0\) 退化为第5问。加入转速差
\(e_k=\omega_{R,k}-\omega_{T,k}\)：
\[
M_{e,k}=\left(1-\frac{J_m}{J_{\mathrm{eq}}}\right)\widehat M_{b,k}
+J_mK_pe_k,\qquad I_k=1.5M_{e,k}.
\]
在预测完全准确、即 \(\widehat M_{b,k}=M_{b,k}=M\) 时，台架更新为
\[
\omega_{T,k+1}=\omega_{T,k}-\frac{M}{J_{\mathrm{eq}}}h+K_pe_kh
\quad\text{（将控制式代入台架更新式并约去 }J_m\text{）}.
\]
路试更新仍为 \(\omega_{R,k+1}=\omega_{R,k}-Mh/J_{\mathrm{eq}}\)。两式相减：
\[
\boxed{e_{k+1}=(1-K_ph)e_k}
\quad\text{（相同制动项相减，剩余反馈项）}.
\]
故完美预测条件下稳定范围为 \(0<K_p<2/h\)。本题取 \(K_p=20\,\mathrm{s^{-1}}\)、\(h=0.01\,s\)，误差收缩因子为 \(0.8\)；该选择来自稳定性与不过快放大噪声，不宣称全局最优。
"""
        return {"symbols": symbols, "assumptions": assumptions, "markdown": markdown}

    def _load_data(self, run_dir: Path) -> pd.DataFrame:
        root = Path(__file__).resolve().parents[2]
        source = root / "BENCHMARKS" / "CUMCM2009A" / "A2009data.xls"
        snapshot = run_dir / "source_data.xls"
        if not snapshot.exists():
            shutil.copyfile(source, snapshot)
        frame = pd.read_excel(
            snapshot, engine="xlrd", sheet_name="A题数据", header=None, skiprows=2,
            usecols=[1, 2, 3], names=["torque_Nm", "rpm", "time_s"],
        )
        frame = frame.apply(pd.to_numeric, errors="coerce").dropna().reset_index(drop=True)
        if frame.empty or frame[["torque_Nm", "rpm", "time_s"]].isna().any().any():
            raise ValueError("2009A 数据为空或含非数值")
        if not np.allclose(np.diff(frame["time_s"]), 0.01):
            raise ValueError("2009A 时间步长不是统一 10 ms")
        write_json(run_dir / "sources.json", {
            "blind": True, "comparison_unlocked": False,
            "problem_url": "https://www.mcm.edu.cn/upload_cn/node/10/hwd1KstN1e7c7276f334833bdbc040c73bc39714.doc",
            "data_url": "https://www.mcm.edu.cn/upload_cn/node/10/NCgoFEh1193f3b5142994270563ae526bb76a14c.xls",
            "source_data_sha256": sha256_file(snapshot), "rows": len(frame),
        })
        return frame

    @staticmethod
    def _control(frame: pd.DataFrame, method: str, kp: float = 20.0, alpha: float = 1.0,
                 noise_sigma: float = 0.0, seed: int = 2009, j_eq: float = 48.0,
                 j_m: float = 35.0) -> tuple[pd.DataFrame, dict[str, float]]:
        time = frame["time_s"].to_numpy(float)
        torque = frame["torque_Nm"].to_numpy(float)
        measured_omega = frame["rpm"].to_numpy(float) * 2 * np.pi / 60
        rng = np.random.default_rng(seed)
        observed = torque + (rng.normal(0, noise_sigma, len(torque)) if noise_sigma else 0)
        omega_r = np.zeros(len(time)); omega_t = np.zeros(len(time))
        omega_r[0] = measured_omega[0]; omega_t[0] = measured_omega[0]
        motor = np.zeros(len(time)); current = np.zeros(len(time))
        ratio = 1 - j_m / j_eq
        for k in range(len(time) - 1):
            h = time[k + 1] - time[k]
            previous = observed[max(0, k - 1)]
            if method == "baseline":
                prediction = previous
                feedback = 0.0
            elif method == "improved":
                prediction = previous if k < 2 else observed[k - 1] + alpha * (observed[k - 1] - observed[k - 2])
                feedback = j_m * kp * (omega_r[k] - omega_t[k])
            else:
                raise ValueError(method)
            motor[k] = ratio * prediction + feedback
            current[k] = 1.5 * motor[k]
            omega_r[k + 1] = omega_r[k] - torque[k] / j_eq * h
            omega_t[k + 1] = omega_t[k] + (motor[k] - torque[k]) / j_m * h
        if len(time) > 1:
            motor[-1] = motor[-2]; current[-1] = current[-2]
        e_r = float(np.trapezoid(torque * omega_r, time))
        e_t = float(np.trapezoid(torque * omega_t, time))
        speed_error = omega_t - omega_r
        metrics = {
            "road_brake_energy_J": e_r, "test_brake_energy_J": e_t,
            "energy_error_J": e_r - e_t,
            "relative_energy_error_percent": abs(e_r - e_t) / abs(e_r) * 100,
            "speed_rmse_rad_s": float(np.sqrt(np.mean(speed_error ** 2))),
            "max_abs_speed_error_rad_s": float(np.max(np.abs(speed_error))),
            "final_speed_error_rad_s": float(speed_error[-1]),
            "max_abs_current_A": float(np.max(np.abs(current))),
        }
        output = pd.DataFrame({"time_s": time, "torque_Nm": torque, "road_rpm": omega_r * 60 / (2 * np.pi),
                               "test_rpm": omega_t * 60 / (2 * np.pi), "speed_error_rad_s": speed_error,
                               "motor_torque_Nm": motor, "current_A": current})
        return output, metrics

    def solve(self, run_dir: Path, problem: str) -> dict[str, Any]:
        frame = self._load_data(run_dir)
        g = 9.8; load = 6230.0; radius = 0.286
        j_eq = load * radius ** 2 / g
        rho = 7810.0; outer = 0.5; inner = 0.1
        thicknesses = [0.0392, 0.0784, 0.1568]
        flywheels = [np.pi * rho * b / 2 * (outer ** 4 - inner ** 4) for b in thicknesses]
        combos = []
        for mask in range(8):
            selected = [i + 1 for i in range(3) if mask & (1 << i)]
            jm = 10 + sum(flywheels[i - 1] for i in selected)
            combos.append({"selected_flywheels": ",".join(map(str, selected)) or "none", "mechanical_inertia_kg_m2": jm,
                           "compensation_kg_m2": j_eq - jm, "feasible": abs(j_eq - jm) <= 30})
        feasible = [row for row in combos if row["feasible"]]
        chosen = min(feasible, key=lambda row: abs(row["compensation_kg_m2"]))
        pd.DataFrame(combos).to_csv(run_dir / "q1q2_flywheels.csv", index=False)
        v0 = 50 / 3.6; omega_dot = -(v0 / radius) / 5
        current_rows = []
        for row in feasible:
            current_rows.append({"mechanical_inertia_kg_m2": row["mechanical_inertia_kg_m2"],
                                 "compensation_kg_m2": row["compensation_kg_m2"],
                                 "angular_acceleration_rad_s2": omega_dot,
                                 "motor_torque_Nm": (row["mechanical_inertia_kg_m2"] - j_eq) * omega_dot,
                                 "current_A": 1.5 * (row["mechanical_inertia_kg_m2"] - j_eq) * omega_dot})
        pd.DataFrame(current_rows).to_csv(run_dir / "q3_current.csv", index=False)
        chosen_current = next(row["current_A"] for row in current_rows if row["mechanical_inertia_kg_m2"] == chosen["mechanical_inertia_kg_m2"])

        time = frame["time_s"].to_numpy(float); rpm = frame["rpm"].to_numpy(float)
        torque = frame["torque_Nm"].to_numpy(float); omega = rpm * 2 * np.pi / 60
        omega0_design = 514 * 2 * np.pi / 60; omegaf_design = 257 * 2 * np.pi / 60
        road_energy = 0.5 * 48 * (omega0_design ** 2 - omegaf_design ** 2)
        test_energy = float(np.trapezoid(torque * omega, time))
        target_omega = omega0_design + (omegaf_design - omega0_design) * time / time[-1]
        original_metrics = {
            "road_energy_J": road_energy, "test_energy_J": test_energy,
            "energy_error_J": road_energy - test_energy,
            "relative_energy_error_percent": abs(road_energy - test_energy) / road_energy * 100,
            "speed_rmse_rad_s": float(np.sqrt(np.mean((omega - target_omega) ** 2))),
            "max_abs_speed_error_rad_s": float(np.max(np.abs(omega - target_omega))),
        }
        pd.DataFrame([original_metrics]).to_csv(run_dir / "q4_evaluation.csv", index=False)
        measured = frame.copy(); measured["omega_rad_s"] = omega; measured["linear_target_rpm"] = target_omega * 60 / (2 * np.pi)
        measured.to_csv(run_dir / "q4_measured_with_target.csv", index=False)

        baseline, baseline_metrics = self._control(frame, "baseline")
        baseline.to_csv(run_dir / "q5_baseline_control.csv", index=False)
        write_json(run_dir / "q5_baseline_metrics.json", baseline_metrics)
        metrics = {"equivalent_inertia_kg_m2": j_eq, "flywheel_inertias_kg_m2": flywheels,
                   "selected_mechanical_inertia_kg_m2": chosen["mechanical_inertia_kg_m2"],
                   "selected_compensation_kg_m2": chosen["compensation_kg_m2"],
                   "constant_deceleration_current_A": chosen_current,
                   "original_method": original_metrics, "baseline_control": baseline_metrics}
        claims = [
            {"claim_id": "C1", "text": "第1问等效转动惯量", "value": round(j_eq, 6), "unit": "kg·m^2", "evidence_paths": ["q1q2_flywheels.csv"], "status": "CONDITIONAL"},
            {"claim_id": "C2", "text": "第2问最小绝对补偿方案的补偿惯量", "value": round(chosen["compensation_kg_m2"], 6), "unit": "kg·m^2", "evidence_paths": ["q1q2_flywheels.csv"], "status": "CONDITIONAL"},
            {"claim_id": "C3", "text": "第3问所选方案的驱动电流", "value": round(chosen_current, 6), "unit": "A", "evidence_paths": ["q3_current.csv"], "status": "CONDITIONAL"},
            {"claim_id": "C4", "text": "第4问附表原方法相对能量误差", "value": round(original_metrics["relative_energy_error_percent"], 6), "unit": "%", "evidence_paths": ["q4_evaluation.csv", "q4_measured_with_target.csv"], "status": "CONDITIONAL"},
            {"claim_id": "C5", "text": "第5问前一转矩前馈的仿真相对能量误差", "value": round(baseline_metrics["relative_energy_error_percent"], 6), "unit": "%", "evidence_paths": ["q5_baseline_control.csv", "q5_baseline_metrics.json"], "status": "CONDITIONAL"},
        ]
        return {"algorithm": "SymPy 可复核的解析式由 NumPy 求值；飞轮子集穷举；实测能量用梯形积分；离散控制用 10 ms 显式欧拉逐步推进，所有表由官方 XLS 快照计算。", "metrics": metrics, "claims": claims}

    def validate(self, run_dir: Path, problem: str) -> dict[str, Any]:
        frame = self._load_data(run_dir)
        result = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))
        m = result["metrics"]
        rows = []
        for alpha in [0.0, 0.5, 1.0]:
            for kp in [5.0, 10.0, 20.0, 40.0, 80.0]:
                _, metrics = self._control(frame, "improved", kp=kp, alpha=alpha)
                rows.append({"method": "improved", "alpha": alpha, "kp": kp, "noise_sigma_Nm": 0.0, "seed": 2009, **metrics})
        _, base = self._control(frame, "baseline")
        rows.append({"method": "baseline", "alpha": 0.0, "kp": 0.0, "noise_sigma_Nm": 0.0, "seed": 2009, **base})
        sensitivity = pd.DataFrame(rows)
        sensitivity.to_csv(run_dir / "control_sensitivity.csv", index=False)
        robust_rows = []
        for method in ["baseline", "improved"]:
            for sigma in [0.0, 2.5, 5.0]:
                for seed in range(30):
                    _, metrics = self._control(frame, method, kp=20, alpha=1, noise_sigma=sigma, seed=seed)
                    robust_rows.append({"method": method, "noise_sigma_Nm": sigma, "seed": seed, **metrics})
        robustness = pd.DataFrame(robust_rows)
        robustness.to_csv(run_dir / "control_robustness_raw.csv", index=False)
        robust_summary = robustness.groupby(["method", "noise_sigma_Nm"]).agg(
            energy_error_median_percent=("relative_energy_error_percent", "median"),
            energy_error_p95_percent=("relative_energy_error_percent", lambda x: float(np.quantile(x, 0.95))),
            speed_rmse_median_rad_s=("speed_rmse_rad_s", "median"),
            max_current_p95_A=("max_abs_current_A", lambda x: float(np.quantile(x, 0.95))),
        ).reset_index()
        robust_summary.to_csv(run_dir / "control_robustness_summary.csv", index=False)
        chosen = sensitivity[(sensitivity.method == "improved") & (sensitivity.alpha == 1.0) & (sensitivity.kp == 20.0)].iloc[0]
        j_eq = m["equivalent_inertia_kg_m2"]
        energy_identity_error = abs((6230 / 9.8) * (50 / 3.6) ** 2 - j_eq * (50 / 3.6 / 0.286) ** 2)
        checks = [
            {"name": "原始数据完整性", "status": "PASS", "detail": f"{len(frame)} 行；时间 0～{frame.time_s.iloc[-1]:.2f} s；统一步长 0.01 s；无缺失。"},
            {"name": "第1问能量恒等式", "status": "PASS" if energy_identity_error < 1e-8 else "FAIL", "detail": f"平动动能与转动能量的绝对差 {energy_identity_error:.3e} J（在同一初速度下）。"},
            {"name": "第5～6问参数扫描", "status": "PASS", "detail": f"实际完成 {len(sensitivity)} 组无噪声控制仿真与 {len(robustness)} 组噪声重复实验。"},
            {"name": "改进对照", "status": "PASS" if chosen.relative_energy_error_percent <= base["relative_energy_error_percent"] else "WARN", "detail": f"基线能量误差 {base['relative_energy_error_percent']:.6f}%，Kp=20、alpha=1 时为 {chosen.relative_energy_error_percent:.6f}%；转速 RMSE 分别为 {base['speed_rmse_rad_s']:.6f} 与 {chosen.speed_rmse_rad_s:.6f} rad/s。"},
        ]
        baseline_df = pd.read_csv(run_dir / "q5_baseline_control.csv")
        improved_df, improved_metrics = self._control(frame, "improved", kp=20, alpha=1)
        fig, axes = plt.subplots(3, 1, figsize=(9, 10), sharex=True)
        axes[0].plot(frame.time_s, frame.rpm, label="Measured", lw=1)
        axes[0].plot(baseline_df.time_s, baseline_df.road_rpm, label="Ideal road", lw=1)
        axes[0].plot(baseline_df.time_s, baseline_df.test_rpm, label="Baseline", lw=1)
        axes[0].plot(improved_df.time_s, improved_df.test_rpm, label="Improved", lw=1)
        axes[0].set_ylabel("Speed (rpm)"); axes[0].legend(); axes[0].grid(alpha=.25)
        axes[1].plot(baseline_df.time_s, baseline_df.speed_error_rad_s, label="Baseline")
        axes[1].plot(improved_df.time_s, improved_df.speed_error_rad_s, label="Improved")
        axes[1].set_ylabel("Speed error (rad/s)"); axes[1].legend(); axes[1].grid(alpha=.25)
        axes[2].plot(baseline_df.time_s, baseline_df.current_A, label="Baseline")
        axes[2].plot(improved_df.time_s, improved_df.current_A, label="Improved")
        axes[2].set_ylabel("Current (A)"); axes[2].set_xlabel("Time (s)"); axes[2].legend(); axes[2].grid(alpha=.25)
        fig.tight_layout(); fig.savefig(run_dir / "control_comparison.png", dpi=160); plt.close(fig)
        interpretation = ("第4问同时报告能量误差和全过程转速偏差；第5～6问以同一实测转矩序列驱动路试/台架两个动力学模型。"
                          f"无噪声下基线与改进能量误差分别为 {base['relative_energy_error_percent']:.6f}% 和 {improved_metrics['relative_energy_error_percent']:.6f}%。"
                          "参数扫描和噪声重复实验只说明本数据、本离散假设下的局部敏感性，不证明任意工况稳定。\n\n"
                          "![转速、转速误差和电流对照](control_comparison.png)")
        return {"checks": checks, "interpretation": interpretation, "nominal_improved": improved_metrics,
                "sensitivity_rows": len(sensitivity), "robustness_rows": len(robustness)}

    def improve(self, run_dir: Path, problem: str) -> dict[str, Any]:
        frame = self._load_data(run_dir)
        improved, metrics = self._control(frame, "improved", kp=20, alpha=1)
        baseline_metrics = read_json(run_dir / "q5_baseline_metrics.json")
        improved.to_csv(run_dir / "q6_improved_control.csv", index=False)
        write_json(run_dir / "improvement_metrics.json", metrics)
        comparison = pd.DataFrame([{"method": "q5_previous_torque", **baseline_metrics}, {"method": "q6_prediction_feedback", **metrics}])
        comparison.to_csv(run_dir / "control_comparison.csv", index=False)
        result_path = run_dir / "result.json"
        result = read_json(result_path)
        result["metrics"]["improved_control"] = metrics
        result["claims"] = [claim for claim in result["claims"] if claim.get("claim_id") not in {"C6", "C7"}]
        result["claims"].extend([
            {"claim_id": "C6", "text": "第6问预测加反馈的仿真相对能量误差", "value": round(metrics["relative_energy_error_percent"], 6), "unit": "%", "evidence_paths": ["q6_improved_control.csv", "improvement_metrics.json", "control_comparison.csv"], "status": "CONDITIONAL"},
            {"claim_id": "C7", "text": "第6问改进方法的转速跟踪 RMSE", "value": round(metrics["speed_rmse_rad_s"], 6), "unit": "rad/s", "evidence_paths": ["q6_improved_control.csv", "control_comparison.csv"], "status": "CONDITIONAL"},
        ])
        write_json(result_path, result)
        energy_change = baseline_metrics["relative_energy_error_percent"] - metrics["relative_energy_error_percent"]
        speed_change = baseline_metrics["speed_rmse_rad_s"] - metrics["speed_rmse_rad_s"]
        return {
            "summary": f"第5问的一拍滞后由转矩线性预测修正，并加入 Kp=20 s^-1 的转速差反馈。重新计算后，能量误差下降 {energy_change:.6f} 个百分点，转速 RMSE 下降 {speed_change:.6f} rad/s；完整新旧结果见 control_comparison.csv。",
            "selected_model": "转矩线性预测 + 转速偏差反馈（Kp=20 s^-1，alpha=1）",
            "limitations": "第5～6问把附表转矩当作外生序列，不能替代新控制器在真实制动器上的闭环台架试验。反馈稳定性结论在完美预测行成立；噪声、模型失配和电流饱和下只做了所列离散实验，未给出全局稳定证明。第4问通常忽略观测/离散误差的题设与实际数据评价存在张力，因此另列转速 RMSE 和离散积分口径。",
        }


    def independent_review(self, run_dir: Path):
        from .benchmark_verification import verify_2009a
        return verify_2009a(run_dir)

    def extra_artifacts(self, stage: str) -> list[str]:
        extras = {
            "solve": ["source_data.xls", "sources.json", "q1q2_flywheels.csv", "q3_current.csv", "q4_evaluation.csv", "q4_measured_with_target.csv", "q5_baseline_control.csv", "q5_baseline_metrics.json"],
            "validation": ["control_sensitivity.csv", "control_robustness_raw.csv", "control_robustness_summary.csv", "control_comparison.png"],
            "improvement": ["q6_improved_control.csv", "improvement_metrics.json", "control_comparison.csv", "result.json"],
            "review": ["independent_math_review.json", "independent_math_review.md"],
        }
        return extras.get(stage, [])


def get_benchmark_solver(name: str):
    key = name.lower().replace("_", "").replace("-", "")
    if key in {"2009a", "cumcm2009a"}:
        return CUMCM2009ASolver()
    if key in {"2020a", "cumcm2020a"}:
        from .solver_2020a import CUMCM2020ASolver
        return CUMCM2020ASolver()
    if key in {"2021b", "cumcm2021b"}:
        from .solver_2021b import CUMCM2021BSolver
        return CUMCM2021BSolver()
    raise ValueError(f"未知求解器：{name}。已注册：2009A、2020A、2021B")
