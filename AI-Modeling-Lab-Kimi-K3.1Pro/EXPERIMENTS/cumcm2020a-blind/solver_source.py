from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import brentq

from .furnace import (
    BASE_SETTINGS, ZONE_ENDS, ZONE_STARTS, FurnaceModel, curve_metrics,
    fit_furnace, optimize_curve, settings_from_vector,
)
from .contracts import Check
from .utils import read_json, sha256_file, write_json


class CUMCM2020ASolver:
    """2020A炉温曲线：单工况标定的分段一阶传热模型；结果不自动外推为工业最优。"""

    def _root(self) -> Path:
        return Path(__file__).resolve().parents[2]

    def _data_csv(self) -> Path:
        return self._root() / "BENCHMARKS" / "CUMCM2020A" / "data_values" / "sheet_01.csv"

    def analyze(self, run_dir: Path, problem: str) -> dict[str, Any]:
        return {
            "title": "2020年国赛A题：炉温曲线",
            "summary": "先用附件中70 cm/min的实测曲线标定分段一阶传热参数，再计算指定炉温曲线、最大可行速度、面积目标和面积—对称性联合目标。所有最优值只在本模型、约束和搜索预算内成立。",
            "questions": ["建立温度随时间和位置变化的模型，计算第1问四个位置及每0.5秒曲线", "在固定温区设定下求满足制程界限的最大过炉速度", "在制程界限内最小化超过217°C到峰值的面积", "结合面积目标，使峰值两侧超过217°C的曲线尽量对称"],
            "keywords": ["一阶传热", "参数标定", "约束优化", "炉温曲线", "对称性"],
            "sources": ["https://www.mcm.edu.cn/html_cn/node/10405905647c52abfd6377c0311632b5.html", "BENCHMARKS/CUMCM2020A/2020A.pdf", "BENCHMARKS/CUMCM2020A/A/附件.xlsx"],
        }

    def candidates(self, run_dir: Path, problem: str) -> dict[str, Any]:
        return {"candidates": [
            {"name": "分段环境的一阶传热模型", "pros": "参数有物理意义，可改变速度、温区设定并重新仿真；利用附件可标定", "cons": "把复杂对流、辐射和热容量压缩为6个速率，外推受单工况限制", "decision": "选用", "reason": "在可解释性、数据需求和四问计算之间折中"},
            {"name": "附件曲线插值或纯数据回归", "pros": "在70 cm/min原工况内可高精度复现", "cons": "不能自然回答速度和温区改变后的因果预测，容易把拟合当机理", "decision": "仅作对照", "reason": "不单独承担四问"},
            {"name": "二维/三维热传导偏微分方程", "pros": "可描述板厚方向及空间热场", "cons": "材料参数、边界换热系数和空间实测不足，标定欠定且计算昂贵", "decision": "暂不采用", "reason": "当前数据不足以识别额外参数"},
        ]}

    def derivation(self, run_dir: Path, problem: str) -> dict[str, Any]:
        symbols = [
            {"name": "t", "meaning": "电路板进入炉前区域后的时间", "unit": "s"},
            {"name": "x", "meaning": "距炉前区域起点的位置", "unit": "cm"},
            {"name": "v", "meaning": "传送带过炉速度", "unit": "cm/min"},
            {"name": "T", "meaning": "焊接区域中心温度", "unit": "°C"},
            {"name": "T_e", "meaning": "对应位置的炉内等效环境温度", "unit": "°C"},
            {"name": "k_g", "meaning": "第g空间分段的等效换热速率", "unit": "s^-1"},
            {"name": "A", "meaning": "超过217°C至峰值的温度—时间面积", "unit": "°C·s"},
            {"name": "S", "meaning": "峰值两侧同时间距的温度差绝对值面积", "unit": "°C·s"},
        ]
        assumptions = [
            "焊接区域厚度很小，用中心一点温度代表焊接区域，不解析厚度方向温差。",
            "车速恒定，位置满足 x=vt/60；炉前起点记为x=0，初始温度为25°C。",
            "温区内环境温度取设定值；一般间隙作线性插值；炉前和炉后区域与25°C线性连接。",
            "附件显示在热区至冷区间隙提前线性降温会造成明显峰值位置偏差，因此该间隙保持热区环境，到小温区10入口才切换；这是本题数据驱动的边界近似。",
            "换热速率分炉前、温区1~5、6~7、8~9、10、11及炉后6段；各段在同一工况内为常数。",
            "第3、4问的温度调整范围为原设定±10°C，温区1~5一致、8~9一致、10~11固定25°C，速度65~100 cm/min。",
        ]
        markdown = r"""### 位置—时间关系

设速度为 \(v\,\mathrm{cm/min}\)，则每秒前进 \(v/60\,\mathrm{cm}\)：

\[
x(t)=\frac{v}{60}t
\quad\text{（匀速直线运动定义；}v/60\text{ 的单位为 cm/s）}.
\]

每个小温区长 \(30.5\,\mathrm{cm}\)，节距为

\[
L_p=30.5+5=35.5\,\mathrm{cm}
\quad\text{（温区长度加相邻间隙长度）}.
\]

第 \(i\) 个温区的起点和终点分别为

\[
a_i=25+35.5(i-1),\qquad b_i=a_i+30.5
\quad\text{（炉前区域25 cm，再累计各温区和间隙）}.
\]

### 一阶传热方程及逐步离散

在每个空间分段内，设 \(k_g\) 和局部环境 \(T_e\) 近似常数：

\[
\frac{\mathrm dT}{\mathrm dt}=k_g(T_e-T)
\quad\text{（一阶集总热容模型；}k_g\text{ 单位是 s}^{-1}\text{）}.
\]

移项，把未知量放到左边：

\[
\frac{\mathrm dT}{\mathrm dt}+k_gT=k_gT_e
\quad\text{（等式两边同时加上 }k_gT\text{）}.
\]

令 \(y=T-T_e\)。因为本步内 \(T_e\) 固定，所以 \(\mathrm dy/\mathrm dt=\mathrm dT/\mathrm dt\)，原方程改写为

\[
\frac{\mathrm dy}{\mathrm dt}=-k_gy
\quad\text{（将 }T=T_e+y\text{ 代入传热方程）}.
\]

从 \(t_n\) 积分到 \(t_n+h\)：

\[
y_{n+1}=y_ne^{-k_gh}
\quad\text{（一阶线性常微分方程的指数解）}.
\]

再代回 \(y=T-T_e\)：

\[
T_{n+1}-T_e=(T_n-T_e)e^{-k_gh}
\quad\text{（按定义式还原温度差）}.
\]

两边同时加 \(T_e\)，得到程序使用的精确步进式：

\[
\boxed{T_{n+1}=T_e+(T_n-T_e)e^{-k_gh}}.
\]

这不是把斜率硬编码，而是对每一小步内的常系数方程积分。6个 \(k_g\) 通过附件实测温度残差的最小二乘优化标定。

### 制程界限

记峰前温度上升斜率最大值为 \(s_+\)，峰后下降斜率最小值为 \(s_-\)，上升过程150~190°C历时为 \(D_{150,190}\)，高于217°C总历时为 \(D_{217}\)，峰值为 \(T_p\)：

\[
0\le s_+\le3,\qquad-3\le s_-\le0
\quad\text{（表1斜率上下限，单位均为 °C/s）}
\]

\[
60\le D_{150,190}\le120,\qquad40\le D_{217}\le90,\qquad240\le T_p\le250
\quad\text{（表1时间单位s、温度单位°C）}.
\]

跨越阈值的时刻由相邻采样点线性插值，而不是把跨越时间四舍五入到最近0.5秒。

### 第3问面积

令首次达到217°C的时刻为 \(t_{217}\)，峰值时刻为 \(t_p\)，则

\[
\boxed{A=\int_{t_{217}}^{t_p}[T(t)-217]\,\mathrm dt}
\quad\text{（题图阴影面积定义；单位 °C·s）}.
\]

程序用梯形积分计算该积分；不把峰值后的面积混入第3问。

### 第4问对称指标

令峰前、峰后处于217°C以上的持续时间分别为 \(\tau_L,\tau_R\)，共同可比较范围为

\[
\tau_*=\min(\tau_L,\tau_R)
\quad\text{（只比较峰值两侧都存在高温曲线的部分）}.
\]

定义左右温度差的绝对值面积

\[
\boxed{S=\int_0^{\tau_*}|T(t_p-\tau)-T(t_p+\tau)|\,\mathrm d\tau}
\quad\text{（每个相同时间距上比较左右温度，再累计差异）}.
\]

第4问采用明确的多目标合成 \(J_4=A+S\)。两项单位都为 °C·s，权重均取1是本报告的选择，不是题目规定的唯一权重；同时单列 \(A,S\) 和左右温差RMSE，避免只报合成值。
"""
        return {"symbols": symbols, "assumptions": assumptions, "markdown": markdown}

    def solve(self, run_dir: Path, problem: str) -> dict[str, Any]:
        raw = self._root() / "BENCHMARKS" / "CUMCM2020A" / "A" / "附件.xlsx"
        shutil.copyfile(raw, run_dir / "source_attachment.xlsx")
        write_json(run_dir / "sources.json", {"official_page": "https://www.mcm.edu.cn/html_cn/node/10405905647c52abfd6377c0311632b5.html", "raw_attachment": "source_attachment.xlsx", "sha256": sha256_file(raw), "calibration_conditions": {"speed_cm_min": 70, "settings": BASE_SETTINGS.tolist()}})
        model, calibration = fit_furnace(self._data_csv())
        write_json(run_dir / "calibration_metrics.json", calibration)
        write_json(run_dir / "parameters.json", {"rates_s^-1": model.rates.tolist(), "segments": ["炉前", "温区1~5", "温区6~7", "温区8~9", "温区10", "温区11及炉后"], "dt_s": model.dt})
        observed = pd.read_csv(self._data_csv())
        observed.columns = ["time_s", "observed_C"]
        observed["predicted_C"] = model.predict_at(observed.time_s.to_numpy(), 70.0, BASE_SETTINGS)
        observed["residual_C"] = observed.predicted_C - observed.observed_C
        observed.to_csv(run_dir / "calibration_curve.csv", index=False)

        q1_settings = np.array([173.] * 5 + [198., 230.] + [257.] * 2 + [25.] * 2)
        q1 = model.simulate(78.0, q1_settings)
        q1.to_csv(run_dir / "q1_curve.csv", index=False)
        q1_metrics = curve_metrics(q1)
        write_json(run_dir / "q1_metrics.json", q1_metrics)
        sample_times = np.arange(0.0, np.floor(q1.time_s.iloc[-1] * 2) / 2 + 0.25, 0.5)
        sampled = pd.DataFrame({"time_s": sample_times, "temperature_C": np.interp(sample_times, q1.time_s, q1.temperature_C)})
        sampled.to_csv(run_dir / "result.csv", index=False)
        locations = [("小温区3中点", 2, "mid"), ("小温区6中点", 5, "mid"), ("小温区7中点", 6, "mid"), ("小温区8结束处", 7, "end")]
        location_rows = []
        for name, index, kind in locations:
            position = float(ZONE_ENDS[index] if kind == "end" else (ZONE_STARTS[index] + ZONE_ENDS[index]) / 2)
            time = float(position / (78 / 60))
            temp = float(np.interp(position, q1.position_cm, q1.temperature_C))
            location_rows.append({"location": name, "position_cm": position, "time_s": time, "temperature_C": temp})
        pd.DataFrame(location_rows).to_csv(run_dir / "q1_locations.csv", index=False)

        q2_settings = np.array([182.] * 5 + [203., 237.] + [254.] * 2 + [25.] * 2)
        scan_rows = []
        for speed in np.arange(65.0, 100.0001, 0.25):
            curve = model.simulate(float(speed), q2_settings)
            metrics = curve_metrics(curve)
            scan_rows.append({"speed_cm_min": speed, **{k: v for k, v in metrics.items() if k != "crossings_217_s"}})
        scan = pd.DataFrame(scan_rows)
        scan.to_csv(run_dir / "q2_speed_scan.csv", index=False)
        feasible = scan[scan.process_feasible]
        if feasible.empty:
            raise RuntimeError("第2问在65~100 cm/min扫描中没有可行速度")
        max_grid = float(feasible.speed_cm_min.max())
        next_speed = max_grid + 0.25
        max_speed = max_grid
        boundary_method = "0.25 cm/min网格最后一个可行点"
        if next_speed <= 100:
            try:
                root = brentq(lambda v: float(curve_metrics(model.simulate(v, q2_settings))["peak_temperature_C"]) - 240.0, max_grid, next_speed, xtol=1e-7)
                if curve_metrics(model.simulate(root, q2_settings))["process_feasible"]:
                    max_speed = float(root)
                    boundary_method = "在相邻可行/不可行网格间对峰值240°C边界二分求根"
            except ValueError:
                pass
        q2_curve = model.simulate(max_speed, q2_settings)
        q2_curve.to_csv(run_dir / "q2_max_speed_curve.csv", index=False)
        write_json(run_dir / "q2_summary.json", {"maximum_speed_cm_min": max_speed, "method": boundary_method, "metrics": curve_metrics(q2_curve), "grid_step_cm_min": 0.25})

        optimization = {}
        curves = {}
        metrics_by_question = {}
        for question, kind in [("q3", "area"), ("q4", "symmetry")]:
            x, curve, metrics, opt = optimize_curve(model, kind, seed=20261201 + (0 if question == "q3" else 1), maxiter=45)
            curves[question] = curve
            metrics_by_question[question] = metrics
            curve.to_csv(run_dir / f"{question}_curve.csv", index=False)
            optimization[question] = {
                "objective": "area" if kind == "area" else "area_plus_symmetry_area",
                "temperature_speed_vector": x.tolist(),
                "settings_11_zones": settings_from_vector(x).tolist(),
                "metrics": metrics, "objective_value": float(opt.fun),
                "de_success": bool(opt.success), "de_message": str(opt.message),
                "de_nfev": int(opt.nfev), "local_success": bool(opt.local_success),
                "local_message": str(opt.local_message), "local_nfev": int(opt.local_nfev),
                "global_optimality_proven": False,
            }
        write_json(run_dir / "optimization_summary.json", optimization)
        claims = [
            {"claim_id": "C1", "text": "第1问小温区3中点温度", "value": round(location_rows[0]["temperature_C"], 6), "unit": "°C", "evidence_paths": ["q1_locations.csv", "q1_curve.csv"], "status": "CONDITIONAL"},
            {"claim_id": "C2", "text": "第1问小温区6中点温度", "value": round(location_rows[1]["temperature_C"], 6), "unit": "°C", "evidence_paths": ["q1_locations.csv"], "status": "CONDITIONAL"},
            {"claim_id": "C3", "text": "第1问小温区7中点温度", "value": round(location_rows[2]["temperature_C"], 6), "unit": "°C", "evidence_paths": ["q1_locations.csv"], "status": "CONDITIONAL"},
            {"claim_id": "C4", "text": "第1问小温区8结束处温度", "value": round(location_rows[3]["temperature_C"], 6), "unit": "°C", "evidence_paths": ["q1_locations.csv"], "status": "CONDITIONAL"},
            {"claim_id": "C5", "text": "第2问模型内最大可行过炉速度", "value": round(max_speed, 6), "unit": "cm/min", "evidence_paths": ["q2_speed_scan.csv", "q2_summary.json", "q2_max_speed_curve.csv"], "status": "CONDITIONAL"},
            {"claim_id": "C6", "text": "第3问最佳可行解的217°C至峰值面积", "value": round(float(metrics_by_question["q3"]["area_217_to_peak_C_s"]), 6), "unit": "°C·s", "evidence_paths": ["q3_curve.csv", "optimization_summary.json"], "status": "CONDITIONAL"},
            {"claim_id": "C7", "text": "第4问联合目标最佳可行解的对称差异面积", "value": round(float(metrics_by_question["q4"]["symmetry_area_C_s"]), 6), "unit": "°C·s", "evidence_paths": ["q4_curve.csv", "optimization_summary.json"], "status": "CONDITIONAL"},
        ]
        return {
            "algorithm": "SciPy最小二乘标定6个换热速率；常系数ODE指数步进；0.25 cm/min速度扫描加局部二分；差分进化处理制程约束，SLSQP局部抛光；固定随机种子。",
            "metrics": {"calibration": calibration, "q1": q1_metrics, "q2": read_json(run_dir / "q2_summary.json"), **metrics_by_question},
            "claims": claims,
        }

    def validate(self, run_dir: Path, problem: str) -> dict[str, Any]:
        params = read_json(run_dir / "parameters.json")
        model = FurnaceModel(np.array(params["rates_s^-1"]), dt=0.25)
        optimization = read_json(run_dir / "optimization_summary.json")
        sensitivity_rows = []
        designs = {"q1": (78.0, np.array([173.] * 5 + [198., 230.] + [257.] * 2 + [25.] * 2))}
        for q in ["q3", "q4"]:
            x = np.array(optimization[q]["temperature_speed_vector"])
            designs[q] = (float(x[4]), settings_from_vector(x))
        for design, (speed, settings) in designs.items():
            for index in range(len(model.rates)):
                for factor in [0.95, 1.05]:
                    rates = model.rates.copy()
                    rates[index] *= factor
                    metrics = curve_metrics(FurnaceModel(rates).simulate(speed, settings))
                    sensitivity_rows.append({"design": design, "rate_index": index, "factor": factor, "peak_C": metrics["peak_temperature_C"], "area_C_s": metrics["area_217_to_peak_C_s"], "above217_s": metrics["above_217_time_s"], "feasible": metrics["process_feasible"]})
        sensitivity = pd.DataFrame(sensitivity_rows)
        sensitivity.to_csv(run_dir / "parameter_sensitivity.csv", index=False)
        convergence_rows = []
        for dt in [0.5, 0.25, 0.125, 0.0625]:
            metrics = curve_metrics(FurnaceModel(model.rates, dt=dt).simulate(*designs["q3"]))
            convergence_rows.append({"dt_s": dt, "peak_C": metrics["peak_temperature_C"], "peak_time_s": metrics["peak_time_s"], "area_C_s": metrics["area_217_to_peak_C_s"], "above217_s": metrics["above_217_time_s"]})
        pd.DataFrame(convergence_rows).to_csv(run_dir / "time_step_convergence.csv", index=False)
        repeat_rows = []
        for q, kind in [("q3", "area"), ("q4", "symmetry")]:
            x, curve, metrics, opt = optimize_curve(model, kind, seed=20261211 + (0 if q == "q3" else 1), maxiter=25)
            original = optimization[q]
            original_objective = original["objective_value"]
            new_objective = float(opt.fun)
            repeat_rows.append({"question": q, "seed": 20261211 + (0 if q == "q3" else 1), "feasible": metrics["process_feasible"], "original_objective": original_objective, "repeat_objective": new_objective, "relative_gap": abs(new_objective - original_objective) / max(abs(original_objective), 1e-12), "temperature_speed_vector": str(x.tolist())})
        repeat = pd.DataFrame(repeat_rows)
        repeat.to_csv(run_dir / "optimizer_repeat.csv", index=False)
        calibration = read_json(run_dir / "calibration_metrics.json")
        q2 = read_json(run_dir / "q2_summary.json")
        checks = [
            {"name": "附件标定拟合", "status": "PASS" if calibration["RMSE_C"] < 3 else "WARN", "detail": f"RMSE={calibration['RMSE_C']:.6f}°C，MAE={calibration['MAE_C']:.6f}°C，最大单点误差={calibration['max_abs_error_C']:.6f}°C；单工况标定仍有系统误差。"},
            {"name": "第2问边界可行", "status": "PASS" if q2["metrics"]["process_feasible"] else "FAIL", "detail": f"最大速度={q2['maximum_speed_cm_min']:.6f} cm/min；由峰值温度下界限制。"},
            {"name": "第3、4问制程界限", "status": "PASS" if all(optimization[q]["metrics"]["process_feasible"] for q in ["q3", "q4"]) else "FAIL", "detail": "两条优化曲线均逐项检查斜率、两段时间和峰值。"},
            {"name": "不同随机种子复搜", "status": "PASS" if bool(((repeat.feasible) & (repeat.relative_gap < 0.2)).all()) else "WARN", "detail": f"重复搜索相对目标差：{repeat.relative_gap.tolist()}；只检查搜索稳定性，不证明全局最优。"},
            {"name": "时间步收敛", "status": "PASS" if abs(convergence_rows[-1]["area_C_s"] - convergence_rows[-2]["area_C_s"]) < 1.0 else "WARN", "detail": f"0.125与0.0625秒的第3问面积差={abs(convergence_rows[-1]['area_C_s'] - convergence_rows[-2]['area_C_s']):.6g}°C·s。"},
        ]
        fig, axes = plt.subplots(1, 3, figsize=(15, 4))
        calibration_curve = pd.read_csv(run_dir / "calibration_curve.csv")
        axes[0].plot(calibration_curve.time_s, calibration_curve.observed_C, label="observed")
        axes[0].plot(calibration_curve.time_s, calibration_curve.predicted_C, label="fitted")
        axes[0].set_title("Calibration at 70 cm/min"); axes[0].legend()
        for q, color in [("q1", "C0"), ("q2", "C1"), ("q3", "C2"), ("q4", "C3")]:
            filename = {"q1": "q1_curve.csv", "q2": "q2_max_speed_curve.csv", "q3": "q3_curve.csv", "q4": "q4_curve.csv"}[q]
            frame = pd.read_csv(run_dir / filename)
            axes[1 if q in {"q1", "q2"} else 2].plot(frame.time_s, frame.temperature_C, label=q)
        axes[1].axhline(217, color="grey", lw=0.8); axes[1].set_title("Q1 and Q2"); axes[1].legend()
        axes[2].axhline(217, color="grey", lw=0.8); axes[2].set_title("Q3 and Q4"); axes[2].legend()
        for ax in axes:
            ax.set_xlabel("time (s)"); ax.set_ylabel("temperature (C)"); ax.grid(alpha=0.2)
        fig.tight_layout(); fig.savefig(run_dir / "furnace_analysis.png", dpi=160); plt.close(fig)
        return {"checks": checks, "interpretation": "标定、约束、不同随机种子和时间步收敛均已实际运行。参数±5%扰动表显示结论对单工况换热参数的敏感性；优化解不是脱离模型的工业保证。"}

    def improve(self, run_dir: Path, problem: str) -> dict[str, Any]:
        opt = read_json(run_dir / "optimization_summary.json")
        q3, q4 = opt["q3"]["metrics"], opt["q4"]["metrics"]
        return {"summary": f"第3问单独最小化面积得到A={q3['area_217_to_peak_C_s']:.6f}°C·s、S={q3['symmetry_area_C_s']:.6f}°C·s；第4问最小化A+S得到A={q4['area_217_to_peak_C_s']:.6f}°C·s、S={q4['symmetry_area_C_s']:.6f}°C·s。两个目标分别保存，未把合成目标伪装成唯一答案。", "selected_model": "六段一阶传热＋约束差分进化＋SLSQP", "limitations": "只用70 cm/min单工况标定，RMSE约2°C且存在更大的局部误差；环境温度边界和6段换热速率是简化假设。第3、4问是本次模型和搜索预算内的最佳可行解，未证明数学全局最优，也未在真实炉体上做外部试验。"}

    def independent_review(self, run_dir: Path):
        q1 = pd.read_csv(run_dir / "q1_curve.csv")
        sampled = pd.read_csv(run_dir / "result.csv")
        reconstructed = np.interp(sampled.time_s, q1.time_s, q1.temperature_C)
        q2_summary = read_json(run_dir / "q2_summary.json")
        high_speed_scan = pd.read_csv(run_dir / "q2_speed_scan.csv")
        high_speed_scan = high_speed_scan[high_speed_scan.speed_cm_min > q2_summary["maximum_speed_cm_min"] + 0.1]
        checks = [
            {"name": "每0.5秒结果与完整曲线一致", "status": "PASS" if np.max(np.abs(reconstructed - sampled.temperature_C)) < 1e-8 and np.allclose(np.diff(sampled.time_s), 0.5) else "FAIL", "detail": f"最大重构差={np.max(np.abs(reconstructed - sampled.temperature_C)):.3g}°C。"},
            {"name": "第2问高速侧不可行", "status": "PASS" if not bool(high_speed_scan.process_feasible.any()) else "WARN", "detail": "独立读取速度扫描表，检查高速侧没有遗漏的可行点。"},
        ]
        opt = read_json(run_dir / "optimization_summary.json")
        for q in ["q3", "q4"]:
            m = opt[q]["metrics"]
            feasible = 0 <= m["max_rising_slope_C_s"] <= 3 and -3 <= m["min_falling_slope_C_s"] <= 0 and 60 - 1e-8 <= m["rising_150_190_time_s"] <= 120 + 1e-8 and 40 - 1e-8 <= m["above_217_time_s"] <= 90 + 1e-8 and 240 - 1e-6 <= m["peak_temperature_C"] <= 250 + 1e-6
            checks.append({"name": f"{q}制程约束独立读取", "status": "PASS" if feasible else "FAIL", "detail": "从优化摘要重新逐项比较上下界，未调用优化器的可行标志。"})
        check_objects = [Check(**check) for check in checks]
        report = {"benchmark": "2020A", "summary": "独立审查复算采样一致性并重新读取制程约束；未重新进行真实炉体实验。", "checks": [c.__dict__ for c in check_objects]}
        write_json(run_dir / "independent_math_review.json", report)
        lines = ["# 2020A 独立数值审查", "", report["summary"], ""] + [f"- {c.status}｜{c.name}：{c.detail}" for c in check_objects]
        (run_dir / "independent_math_review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return check_objects

    def extra_artifacts(self, stage: str) -> list[str]:
        extras = {
            "solve": ["source_attachment.xlsx", "sources.json", "calibration_metrics.json", "calibration_curve.csv", "parameters.json", "q1_curve.csv", "result.csv", "q1_locations.csv", "q1_metrics.json", "q2_speed_scan.csv", "q2_summary.json", "q2_max_speed_curve.csv", "q3_curve.csv", "q4_curve.csv", "optimization_summary.json"],
            "validation": ["parameter_sensitivity.csv", "time_step_convergence.csv", "optimizer_repeat.csv", "furnace_analysis.png"],
            "review": ["independent_math_review.json", "independent_math_review.md"],
        }
        return extras.get(stage, [])
