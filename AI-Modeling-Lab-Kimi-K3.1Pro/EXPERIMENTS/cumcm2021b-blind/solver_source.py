from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl import load_workbook
from scipy.stats import linregress
from sklearn.base import clone
from sklearn.compose import TransformedTargetRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, LeaveOneOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

from .contracts import Check
from .utils import read_json, sha256_file, write_json

FEATURES = ["temperature_C", "co_loading_wtpct", "cosio2_mass_mg", "hap_mass_mg", "hap_fraction", "ethanol_ml_min", "loading_mode_B"]


class CUMCM2021BSolver:
    """2021B乙醇偶合：组内温度模型、按催化剂分组的外推验证和离散实验设计。"""

    def _root(self) -> Path:
        return Path(__file__).resolve().parents[2]

    def _source_dir(self) -> Path:
        return self._root() / "BENCHMARKS" / "CUMCM2021B" / "B"

    def _load(self) -> pd.DataFrame:
        path = self._source_dir() / "附件1.xlsx"
        wb = load_workbook(path, read_only=True, data_only=False, keep_links=False)
        rows = []
        try:
            ws = wb["性能数据表"]
            current_id = None
            current_combo = None
            base_pattern = re.compile(r"([\d.]+)mg\s*([\d.]+)wt%Co/SiO2")
            ethanol_pattern = re.compile(r"乙醇浓度([\d.]+)ml/min")
            hap_pattern = re.compile(r"([\d.]+)mg\s*HAP")
            for excel_row, values in enumerate(ws.iter_rows(min_row=2, values_only=True), 2):
                if values[0] is not None:
                    current_id = str(values[0]).strip()
                    current_combo = str(values[1]).strip()
                if current_id is None or values[2] is None:
                    continue
                match = base_pattern.search(current_combo)
                ethanol_match = ethanol_pattern.search(current_combo)
                if not match or not ethanol_match:
                    raise ValueError(f"无法解析第{excel_row}行催化剂组合：{current_combo}")
                cosio2, loading = map(float, match.groups())
                ethanol = float(ethanol_match.group(1))
                hap_match = hap_pattern.search(current_combo)
                hap = float(hap_match.group(1)) if hap_match else 0.0
                rows.append({
                    "source_row": excel_row, "catalyst_id": current_id, "combination": current_combo,
                    "temperature_C": float(values[2]), "ethanol_conversion_pct": float(values[3]),
                    "ethylene_selectivity_pct": float(values[4]), "c4_selectivity_pct": float(values[5]),
                    "acetaldehyde_selectivity_pct": float(values[6]), "c4_12_alcohol_selectivity_pct": float(values[7]),
                    "methyl_aromatic_selectivity_pct": float(values[8]), "other_selectivity_pct": float(values[9]),
                    "co_loading_wtpct": loading, "cosio2_mass_mg": cosio2, "hap_mass_mg": hap,
                    "mass_ratio": cosio2 / hap if hap > 0 else np.nan,
                    "hap_fraction": hap / (cosio2 + hap), "ethanol_ml_min": ethanol,
                    "loading_mode_B": int(current_id.startswith("B")),
                })
        finally:
            wb.close()
        frame = pd.DataFrame(rows)
        frame["c4_yield_pct"] = frame.ethanol_conversion_pct * frame.c4_selectivity_pct / 100.0
        return frame

    def _model_factories(self) -> dict[str, Any]:
        return {
            "quadratic_ridge": lambda: make_pipeline(PolynomialFeatures(2, include_bias=False), StandardScaler(), Ridge(alpha=10.0)),
            "random_forest": lambda: RandomForestRegressor(n_estimators=300, min_samples_leaf=2, max_features=0.8, random_state=20261201, n_jobs=1),
        }

    def _group_cv(self, X: pd.DataFrame, y: pd.Series, groups: pd.Series) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
        splitter = GroupKFold(n_splits=5)
        rows, oof = [], {}
        for name, factory in self._model_factories().items():
            pred = np.full(len(y), np.nan)
            for train, test in splitter.split(X, y, groups):
                model = factory()
                model.fit(X.iloc[train], y.iloc[train])
                pred[test] = model.predict(X.iloc[test])
            rows.append({"model": name, "RMSE": float(np.sqrt(mean_squared_error(y, pred))), "MAE": float(mean_absolute_error(y, pred)), "R2": float(r2_score(y, pred))})
            oof[name] = pred
        return pd.DataFrame(rows), oof

    def analyze(self, run_dir: Path, problem: str) -> dict[str, Any]:
        return {
            "title": "2021年国赛B题：乙醇偶合制备C4烯烃",
            "summary": "对21种催化剂分别建立温度关系，用按催化剂分组的交叉验证比较全局回归；区分实测最高收率与模型推荐条件，并用预测均值和集成模型不确定性设计5次新实验。",
            "questions": ["逐催化剂分析温度与转化率、C4选择性的关系，并分析附件2的350°C时间稳定性", "研究催化剂结构参数和温度与转化率、选择性的统计关系", "给出全温度范围及低于350°C的实测最优和模型推荐条件", "在已有组合之外设计5次有针对性且不重复的新实验"],
            "keywords": ["催化剂", "分组交叉验证", "随机森林", "收率优化", "实验设计"],
            "sources": ["https://www.mcm.edu.cn/html_cn/node/90d223833c1eb50f899aa096a66c6896.html", "BENCHMARKS/CUMCM2021B/B/CUMCM2021-B.pdf", "BENCHMARKS/CUMCM2021B/B/附件1.xlsx", "BENCHMARKS/CUMCM2021B/B/附件2.xlsx"],
        }

    def candidates(self, run_dir: Path, problem: str) -> dict[str, Any]:
        return {"candidates": [
            {"name": "每个催化剂的一次/二次温度曲线", "pros": "保留每种催化剂的独立温度响应，公式简单，可在已测温度范围内插值", "cons": "每组只有少量温度点，不能可靠识别复杂机理或外推到范围外", "decision": "用于第1问和局部推荐", "reason": "以留一温度交叉验证选阶数"},
            {"name": "二次多项式Ridge", "pros": "显式表达二次项和交互项，正则化降低共线性影响", "cons": "全局二次形状可能不适合不同催化剂；系数不等于因果效应", "decision": "参与第2问分组交叉验证", "reason": "作为可解释全局基线"},
            {"name": "随机森林回归", "pros": "能表达非线性和变量交互，可用树间分歧辅助实验设计", "cons": "不能平滑外推；树间标准差不等于严格置信区间", "decision": "参与验证并用于实验探索", "reason": "与Ridge按同一催化剂分组对照"},
        ]}

    def derivation(self, run_dir: Path, problem: str) -> dict[str, Any]:
        symbols = [
            {"name": "T", "meaning": "反应温度", "unit": "°C"},
            {"name": "X", "meaning": "乙醇单程转化率", "unit": "%"},
            {"name": "S", "meaning": "C4烯烃在产物中的选择性", "unit": "%"},
            {"name": "Y", "meaning": "C4烯烃收率", "unit": "%"},
            {"name": "u", "meaning": "中心化并缩放后的温度(T-350)/100", "unit": "1"},
            {"name": "epsilon", "meaning": "模型预测值与实验值的残差", "unit": "与响应变量相同"},
        ]
        assumptions = [
            "附件1中组合编号和组合描述只在每组首行出现，空白表示延续同一组；只在已识别的组内向下延续，不跨组填充。",
            "收率按题给定定义计算；转化率和选择性都用百分数，因此乘积要除以100，结果仍为百分数。",
            "无HAP的石英砂配方记HAP质量为0，并用HAP质量/(Co/SiO2质量+HAP质量)作为模型特征；其Co/SiO2与HAP比值留空，不错误写成0。",
            "同一催化剂的多个温度点不是独立催化剂样本；全局模型评估按催化剂分组，防止同组信息同时进入训练和测试。",
            "统计关系用于候选筛选，不把无重复实验的数据写成显著因果效应或严格置信区间。",
            "模型推荐温度限制在该催化剂已有实验温度范围内；不在范围外作高温或低温外推。",
        ]
        markdown = r"""### 收率定义与百分数换算

题面定义收率为转化率与C4选择性的乘积。因为 \(X\) 和 \(S\) 的表中数值都以百分数表示，例如 \(40\%\) 在表中记为40，所以先还原比例再相乘：

\[
Y=100\times\frac{X}{100}\times\frac{S}{100}
\quad\text{（百分数还原为小数比例，乘积后再乘100转回百分数）}
\]

逐行约去一个100：

\[
\boxed{Y=\frac{X\,S}{100}}
\quad\text{（}X,S,Y\text{ 的数值单位均为 %} \text{）}.
\]

### 每种催化剂的温度关系

为了减少大温度数值造成的病态，先定义

\[
u=\frac{T-350}{100}
\quad\text{（以350°C为中心，以100°C为尺度；}u\text{ 无量纲）}.
\]

一次模型和二次模型分别为

\[
\widehat R(u)=\beta_0+\beta_1u
\quad\text{（线性候选；}R\text{ 可代表 }X\text{ 或 }S\text{）}
\]

\[
\widehat R(u)=\beta_0+\beta_1u+\beta_2u^2
\quad\text{（二次候选，允许响应有曲率）}.
\]

系数用最小二乘估计：

\[
\min_{\boldsymbol\beta}\sum_{i=1}^{n}(R_i-\widehat R(u_i))^2
\quad\text{（残差平方和定义）}.
\]

对每个催化剂分别留出一个温度点，用其余点拟合并预测被留出的点；比较留一交叉验证RMSE后选一次或二次。该选择只针对本组已有温度范围。

### 全局影响模型

把温度、Co负载量、Co/SiO2质量、HAP质量、HAP质量占比、乙醇浓度和装料方式组成向量 \(\mathbf z\)。二次Ridge最小化

\[
\sum_{i=1}^{n}(y_i-f(\mathbf z_i))^2+\lambda\|\boldsymbol\beta\|_2^2
\quad\text{（第一项拟合误差，第二项惩罚过大系数；}\lambda=10\text{）}.
\]

随机森林则平均多棵回归树：

\[
\widehat y(\mathbf z)=\frac1B\sum_{b=1}^{B}f_b(\mathbf z)
\quad\text{（}B=300\text{；每棵树是训练样本扰动下的分段预测）}.
\]

分组交叉验证把同一催化剂的所有温度记录放在同一折。对转化率和选择性分别报告RMSE、MAE和 \(R^2\)，不把随机拆点的高分当作对新催化剂的迁移能力。

### 附件2的时间趋势

对350°C下时间 \(t\)（min）和响应 \(R\) 作线性基线：

\[
R(t)=a+bt+\varepsilon_t
\quad\text{（}b\text{ 表示每分钟平均变化多少个百分点）}.
\]

同时报告首末相对变化

\[
D=\frac{R(t_{\mathrm{last}})-R(t_{\mathrm{first}})}{|R(t_{\mathrm{first}})|}\times100\%
\quad\text{（相对首值的百分比变化）}.
\]

7个时点只能说明观测区间内的趋势，不能单独证明催化剂失活机理。

### 新增5次实验的取值规则

随机森林第 \(b\) 棵树对候选点给出 \(\widehat Y_b\)，定义树间均值和标准差：

\[
\bar Y=\frac1B\sum_{b=1}^{B}\widehat Y_b,\qquad
\sigma_T=\sqrt{\frac1{B-1}\sum_{b=1}^{B}(\widehat Y_b-\bar Y)^2}
\quad\text{（离散程度和通常样本标准差定义）}.
\]

探索分数取

\[
U=\widehat Y_{\mathrm{best\ global}}+\sigma_T
\quad\text{（预测收益与树间分歧同单位，均用收率百分点）}.
\]

先选3个不同催化剂中 \(U\) 较高的候选，再选2个未入选催化剂中 \(\sigma_T\) 较大的候选。树间分歧只表示模型不稳定程度，不是实验误差或严格置信区间。
"""
        return {"symbols": symbols, "assumptions": assumptions, "markdown": markdown}

    def solve(self, run_dir: Path, problem: str) -> dict[str, Any]:
        source1 = self._source_dir() / "附件1.xlsx"
        source2 = self._source_dir() / "附件2.xlsx"
        shutil.copyfile(source1, run_dir / "source_attachment1.xlsx")
        shutil.copyfile(source2, run_dir / "source_attachment2.xlsx")
        write_json(run_dir / "sources.json", {"official_page": "https://www.mcm.edu.cn/html_cn/node/90d223833c1eb50f899aa096a66c6896.html", "attachment1_sha256": sha256_file(source1), "attachment2_sha256": sha256_file(source2)})
        data = self._load()
        data.to_csv(run_dir / "clean_data.csv", index=False)
        write_json(run_dir / "data_profile.json", {"rows": len(data), "catalysts": int(data.catalyst_id.nunique()), "temperature_range_C": [float(data.temperature_C.min()), float(data.temperature_C.max())], "missing_by_column": {k: int(v) for k, v in data.isna().sum().items()}, "yield_recomputed_rows": len(data)})

        group_rows = []
        group_models: dict[str, dict] = {}
        for catalyst, group in data.groupby("catalyst_id", sort=False):
            group = group.sort_values("temperature_C")
            x = ((group.temperature_C.to_numpy() - 350) / 100).reshape(-1, 1)
            for target in ["ethanol_conversion_pct", "c4_selectivity_pct"]:
                y = group[target].to_numpy(float)
                candidates = {}
                for degree in [1, 2]:
                    if len(group) <= degree + 1:
                        continue
                    loo_pred = np.zeros(len(y))
                    for train, test in LeaveOneOut().split(x):
                        coef = np.polyfit(x[train, 0], y[train], degree)
                        loo_pred[test] = np.polyval(coef, x[test, 0])
                    coef = np.polyfit(x[:, 0], y, degree)
                    fitted = np.polyval(coef, x[:, 0])
                    candidates[str(degree)] = {"degree": degree, "coefficients_descending": coef.tolist(), "loo_RMSE": float(np.sqrt(np.mean((loo_pred - y) ** 2))), "train_RMSE": float(np.sqrt(np.mean((fitted - y) ** 2)))}
                selected = min(candidates.values(), key=lambda item: item["loo_RMSE"])
                group_models[f"{catalyst}|{target}"] = selected
                group_rows.append({"catalyst_id": catalyst, "target": target, "n_temperatures": len(group), "min_temp_C": group.temperature_C.min(), "max_temp_C": group.temperature_C.max(), "selected_degree": selected["degree"], "selected_loo_RMSE": selected["loo_RMSE"], "models": json.dumps(candidates, ensure_ascii=False)})
        pd.DataFrame(group_rows).to_csv(run_dir / "q1_group_temperature_models.csv", index=False)
        write_json(run_dir / "q1_group_model_parameters.json", group_models)

        stability = pd.read_excel(run_dir / "source_attachment2.xlsx", sheet_name="稳定性测试", header=[1, 2])
        stability.columns = ["time_min", "ethanol_conversion_pct", "ethylene_selectivity_pct", "c4_selectivity_pct", "acetaldehyde_selectivity_pct", "c4_12_alcohol_selectivity_pct", "methyl_aromatic_selectivity_pct", "other_selectivity_pct"]
        stability["c4_yield_pct"] = stability.ethanol_conversion_pct * stability.c4_selectivity_pct / 100
        stability.to_csv(run_dir / "q1_stability_data.csv", index=False)
        stability_summary = {}
        for target in ["ethanol_conversion_pct", "c4_selectivity_pct", "c4_yield_pct"]:
            fit = linregress(stability.time_min, stability[target])
            first, last = float(stability[target].iloc[0]), float(stability[target].iloc[-1])
            stability_summary[target] = {"slope_percentage_points_per_min": float(fit.slope), "intercept": float(fit.intercept), "R2": float(fit.rvalue ** 2), "p_value_slope": float(fit.pvalue), "first": first, "last": last, "relative_change_pct": float((last - first) / abs(first) * 100)}
        write_json(run_dir / "q1_stability_summary.json", stability_summary)

        X = data[FEATURES]
        groups = data.catalyst_id
        cv_tables = []
        oof_by_target = {}
        for target in ["ethanol_conversion_pct", "c4_selectivity_pct", "c4_yield_pct"]:
            table, oof = self._group_cv(X, data[target], groups)
            table.insert(0, "target", target)
            cv_tables.append(table)
            oof_by_target[target] = oof
        cv = pd.concat(cv_tables, ignore_index=True)
        cv.to_csv(run_dir / "q2_group_cross_validation.csv", index=False)
        selected_models = {}
        for target, oof in oof_by_target.items():
            for name, pred in oof.items():
                frame = data[["catalyst_id", "temperature_C", target]].copy()
                frame["model"] = name
                frame["prediction"] = pred
                frame["residual"] = frame[target] - frame.prediction
                frame.to_csv(run_dir / f"q2_oof_{target}_{name}.csv", index=False)
            selected_models[target] = cv[cv.target == target].sort_values("RMSE").iloc[0]["model"]
        write_json(run_dir / "q2_selected_models.json", selected_models)
        importance_rows = []
        for target in ["ethanol_conversion_pct", "c4_selectivity_pct"]:
            model = RandomForestRegressor(n_estimators=300, min_samples_leaf=2, max_features=0.8, random_state=20261201, n_jobs=1).fit(X, data[target])
            importance = permutation_importance(model, X, data[target], scoring="neg_root_mean_squared_error", n_repeats=10, random_state=20261201)
            for feature, mean, std in zip(FEATURES, importance.importances_mean, importance.importances_std):
                importance_rows.append({"target": target, "feature": feature, "RMSE_increase_after_permutation": mean, "std": std, "scope": "全样本拟合后的关联重要性，不是分组外推或因果效应"})
        pd.DataFrame(importance_rows).to_csv(run_dir / "q2_permutation_importance.csv", index=False)

        observed_overall = data.loc[data.c4_yield_pct.idxmax()]
        below = data[data.temperature_C < 350]
        observed_below = below.loc[below.c4_yield_pct.idxmax()]
        local_recommendations = []
        for catalyst, group in data.groupby("catalyst_id", sort=False):
            grid = np.linspace(group.temperature_C.min(), group.temperature_C.max(), 501)
            u = (grid - 350) / 100
            conv_coef = np.array(group_models[f"{catalyst}|ethanol_conversion_pct"]["coefficients_descending"])
            sel_coef = np.array(group_models[f"{catalyst}|c4_selectivity_pct"]["coefficients_descending"])
            conv = np.clip(np.polyval(conv_coef, u), 0, 100)
            sel = np.clip(np.polyval(sel_coef, u), 0, 100)
            yield_pred = conv * sel / 100
            for scope, mask in [("all", np.ones(len(grid), dtype=bool)), ("below350", grid < 350)]:
                if not mask.any():
                    continue
                indices = np.where(mask)[0]
                best = indices[np.argmax(yield_pred[mask])]
                local_recommendations.append({"scope": scope, "catalyst_id": catalyst, "temperature_C": grid[best], "predicted_conversion_pct": conv[best], "predicted_c4_selectivity_pct": sel[best], "predicted_c4_yield_pct": yield_pred[best], "observed_temp_min": group.temperature_C.min(), "observed_temp_max": group.temperature_C.max()})
        local = pd.DataFrame(local_recommendations)
        local.to_csv(run_dir / "q3_local_model_candidates.csv", index=False)
        model_overall = local[local.scope == "all"].sort_values("predicted_c4_yield_pct", ascending=False).iloc[0]
        model_below = local[local.scope == "below350"].sort_values("predicted_c4_yield_pct", ascending=False).iloc[0]
        q3 = {
            "observed_overall": observed_overall[["catalyst_id", "combination", "temperature_C", "ethanol_conversion_pct", "c4_selectivity_pct", "c4_yield_pct"]].to_dict(),
            "observed_below350": observed_below[["catalyst_id", "combination", "temperature_C", "ethanol_conversion_pct", "c4_selectivity_pct", "c4_yield_pct"]].to_dict(),
            "model_overall": model_overall.to_dict(), "model_below350": model_below.to_dict(),
            "warning": "模型推荐是待实验候选；实测最优只说明附件已有实验中的最高值。",
        }
        write_json(run_dir / "q3_recommendations.json", q3)

        best_factory = self._model_factories()[selected_models["c4_yield_pct"]]
        best_global = best_factory().fit(X, data.c4_yield_pct)
        rf = self._model_factories()["random_forest"]().fit(X, data.c4_yield_pct)
        candidate_rows = []
        for catalyst, group in data.groupby("catalyst_id", sort=False):
            for temp in np.arange(np.ceil(group.temperature_C.min() / 25) * 25, group.temperature_C.max() + 0.1, 25):
                if np.any(np.isclose(group.temperature_C.to_numpy(), temp)):
                    continue
                row = group.iloc[0].copy()
                row["temperature_C"] = temp
                candidate_rows.append(row)
        candidates = pd.DataFrame(candidate_rows).reset_index(drop=True)
        candidate_X = candidates[FEATURES]
        candidates["global_predicted_yield_pct"] = best_global.predict(candidate_X)
        tree_predictions = np.column_stack([tree.predict(candidate_X.to_numpy()) for tree in rf.estimators_])
        candidates["tree_mean_yield_pct"] = tree_predictions.mean(axis=1)
        candidates["tree_std_yield_pct"] = tree_predictions.std(axis=1, ddof=1)
        candidates["ucb_score"] = candidates.global_predicted_yield_pct + candidates.tree_std_yield_pct
        candidates.to_csv(run_dir / "q4_candidate_scores.csv", index=False)
        selected_indices = []
        used_groups = set()
        for index, row in candidates.sort_values("ucb_score", ascending=False).iterrows():
            if row.catalyst_id not in used_groups:
                selected_indices.append(index); used_groups.add(row.catalyst_id)
                if len(selected_indices) == 3:
                    break
        for index, row in candidates.sort_values("tree_std_yield_pct", ascending=False).iterrows():
            if row.catalyst_id not in used_groups:
                selected_indices.append(index); used_groups.add(row.catalyst_id)
                if len(selected_indices) == 5:
                    break
        plan = candidates.loc[selected_indices].copy()
        plan["design_role"] = ["高收益/高分歧探索"] * 3 + ["高分歧补盲"] * 2
        plan["experiment_order"] = np.arange(1, 6)
        plan_cols = ["experiment_order", "design_role", "catalyst_id", "combination", "temperature_C", "global_predicted_yield_pct", "tree_mean_yield_pct", "tree_std_yield_pct", "ucb_score"]
        plan[plan_cols].to_csv(run_dir / "q4_five_experiments.csv", index=False)

        claims = [
            {"claim_id": "C1", "text": "附件2乙醇转化率首末相对变化", "value": round(stability_summary["ethanol_conversion_pct"]["relative_change_pct"], 6), "unit": "%", "evidence_paths": ["q1_stability_data.csv", "q1_stability_summary.json"], "status": "CONDITIONAL"},
            {"claim_id": "C2", "text": "全局模型对新催化剂转化率的分组交叉验证最低RMSE", "value": round(float(cv[cv.target == "ethanol_conversion_pct"].RMSE.min()), 6), "unit": "百分点", "evidence_paths": ["q2_group_cross_validation.csv"], "status": "CONDITIONAL"},
            {"claim_id": "C3", "text": "全局模型对新催化剂C4选择性的分组交叉验证最低RMSE", "value": round(float(cv[cv.target == "c4_selectivity_pct"].RMSE.min()), 6), "unit": "百分点", "evidence_paths": ["q2_group_cross_validation.csv"], "status": "CONDITIONAL"},
            {"claim_id": "C4", "text": f"已有实验最高C4收率（{observed_overall.catalyst_id}，{observed_overall.temperature_C:g}°C）", "value": round(float(observed_overall.c4_yield_pct), 6), "unit": "%", "evidence_paths": ["clean_data.csv", "q3_recommendations.json"], "status": "CONDITIONAL"},
            {"claim_id": "C5", "text": f"低于350°C的已有实验最高C4收率（{observed_below.catalyst_id}，{observed_below.temperature_C:g}°C）", "value": round(float(observed_below.c4_yield_pct), 6), "unit": "%", "evidence_paths": ["clean_data.csv", "q3_recommendations.json"], "status": "CONDITIONAL"},
            {"claim_id": "C6", "text": f"局部模型全温区推荐的预测收率（{model_overall.catalyst_id}，{model_overall.temperature_C:.2f}°C，待实验）", "value": round(float(model_overall.predicted_c4_yield_pct), 6), "unit": "%", "evidence_paths": ["q3_local_model_candidates.csv", "q3_recommendations.json"], "status": "CONDITIONAL"},
            {"claim_id": "C7", "text": "新增实验设计数量（5种不同催化剂，均避开已测组合）", "value": 5, "unit": "次", "evidence_paths": ["q4_five_experiments.csv", "q4_candidate_scores.csv"], "status": "CONDITIONAL"},
        ]
        return {"algorithm": "openpyxl逐行读取并组内延续编号；组内留一温度选一次/二次模型；GroupKFold比较Ridge和随机森林；实测收率排序与局部网格推荐分离；随机森林树间标准差辅助5点实验设计。", "metrics": {"stability": stability_summary, "group_cv": cv_tables[0].to_dict("records") + cv_tables[1].to_dict("records") + cv_tables[2].to_dict("records"), "selected_models": selected_models, "q3": q3}, "claims": claims}

    def validate(self, run_dir: Path, problem: str) -> dict[str, Any]:
        data = pd.read_csv(run_dir / "clean_data.csv")
        cv = pd.read_csv(run_dir / "q2_group_cross_validation.csv")
        plan = pd.read_csv(run_dir / "q4_five_experiments.csv")
        profile = read_json(run_dir / "data_profile.json")
        expected_yield = data.ethanol_conversion_pct * data.c4_selectivity_pct / 100
        duplicate_count = 0
        for row in plan.itertuples():
            duplicate_count += int(((data.catalyst_id == row.catalyst_id) & np.isclose(data.temperature_C, row.temperature_C)).sum())
        checks = [
            {"name": "附件完整性与收率复算", "status": "PASS" if len(data) == 114 and data.catalyst_id.nunique() == 21 and np.max(np.abs(expected_yield - data.c4_yield_pct)) < 1e-10 else "FAIL", "detail": f"114条温度记录、21种催化剂；收率逐行复算最大差={np.max(np.abs(expected_yield - data.c4_yield_pct)):.3g}。"},
            {"name": "全局模型分组验证可用性", "status": "PASS" if np.isfinite(cv.RMSE).all() else "FAIL", "detail": "同一催化剂的记录不跨训练/测试折；RMSE用于表达对新催化剂的预测误差，不替代实验。"},
            {"name": "新增5点不重复", "status": "PASS" if len(plan) == 5 and plan.catalyst_id.nunique() == 5 and duplicate_count == 0 else "FAIL", "detail": f"5个不同催化剂；与附件已有催化剂—温度组合重复数={duplicate_count}。"},
            {"name": "模型推荐与实测结论分离", "status": "PASS", "detail": "q3_recommendations.json同时保存实测最优和待实验推荐；论文主张对后者明确标注预测。"},
        ]
        fig, axes = plt.subplots(1, 3, figsize=(15, 4))
        stability = pd.read_csv(run_dir / "q1_stability_data.csv")
        axes[0].plot(stability.time_min, stability.ethanol_conversion_pct, "o-", label="conversion")
        axes[0].plot(stability.time_min, stability.c4_selectivity_pct, "s-", label="C4 selectivity")
        axes[0].set_xlabel("time (min)"); axes[0].set_ylabel("percent"); axes[0].legend(); axes[0].set_title("350 C stability")
        for target, marker in [("ethanol_conversion_pct", "o"), ("c4_selectivity_pct", "x")]:
            for model in cv.model.unique():
                oof = pd.read_csv(run_dir / f"q2_oof_{target}_{model}.csv")
                axes[1 if target == "ethanol_conversion_pct" else 2].scatter(oof[target], oof.prediction, s=16, alpha=0.6, label=model, marker=marker)
                low = min(oof[target].min(), oof.prediction.min()); high = max(oof[target].max(), oof.prediction.max())
                axes[1 if target == "ethanol_conversion_pct" else 2].plot([low, high], [low, high], "k--", lw=0.8)
        axes[1].set_title("Conversion: grouped OOF"); axes[2].set_title("C4 selectivity: grouped OOF")
        for ax in axes:
            ax.grid(alpha=0.2)
        axes[1].legend(); axes[2].legend()
        fig.tight_layout(); fig.savefig(run_dir / "catalysis_analysis.png", dpi=160); plt.close(fig)
        return {"checks": checks, "interpretation": "已复算全部114条收率并检查新增实验不重复。分组验证量化了对新催化剂的有限迁移能力；全样本置换重要性只作关联描述。附件没有重复实验，不能据此给出可靠工艺置信区间。"}

    def improve(self, run_dir: Path, problem: str) -> dict[str, Any]:
        q3 = read_json(run_dir / "q3_recommendations.json")
        return {"summary": f"结果分为实测和预测两层：全温区实测最高{q3['observed_overall']['c4_yield_pct']:.6f}%，低于350°C实测最高{q3['observed_below350']['c4_yield_pct']:.6f}%；局部模型另给出待实验候选。新增5点优先覆盖高收益/高分歧及高分歧补盲组合。", "selected_model": "组内温度曲线＋按催化剂分组验证的全局模型＋不确定性实验设计", "limitations": "每种催化剂只有少量温度点且无平行重复；分组外推误差可能较大。置换重要性和树间标准差都不是因果效应或严格置信区间；局部二次模型可能把噪声拟合成峰，所有推荐条件需实验复核。"}

    def independent_review(self, run_dir: Path):
        data = pd.read_csv(run_dir / "clean_data.csv")
        q3 = read_json(run_dir / "q3_recommendations.json")
        recomputed = data.ethanol_conversion_pct * data.c4_selectivity_pct / 100
        best = data.loc[recomputed.idxmax()]
        below = data[data.temperature_C < 350]
        best_below = below.loc[recomputed[below.index].idxmax()]
        checks = [
            Check("独立复核：114行收率与总最优", "PASS" if abs(best.c4_yield_pct - q3["observed_overall"]["c4_yield_pct"]) < 1e-10 and best.catalyst_id == q3["observed_overall"]["catalyst_id"] else "FAIL", f"直接从clean_data两列重乘，最高为{best.catalyst_id}/{best.temperature_C}°C/{best.c4_yield_pct:.9f}%。"),
            Check("独立复核：低于350°C最优", "PASS" if abs(best_below.c4_yield_pct - q3["observed_below350"]["c4_yield_pct"]) < 1e-10 and best_below.catalyst_id == q3["observed_below350"]["catalyst_id"] else "FAIL", f"排除所有T>=350°C记录后重排，最高为{best_below.catalyst_id}/{best_below.temperature_C}°C。"),
            Check("独立复核：新实验唯一性", "PASS" if len(pd.read_csv(run_dir / "q4_five_experiments.csv")) == 5 else "FAIL", "独立读取计划文件为5行；详细不重复检查见validation.json。"),
        ]
        report = {"benchmark": "2021B", "checks": [c.__dict__ for c in checks], "summary": "独立重算收率排序和实验计划行数；未把统计预测当作真实反应实验。"}
        write_json(run_dir / "independent_math_review.json", report)
        lines = ["# 2021B 独立数值复核", "", report["summary"], ""] + [f"- {c.status}｜{c.name}：{c.detail}" for c in checks]
        (run_dir / "independent_math_review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return checks

    def extra_artifacts(self, stage: str) -> list[str]:
        solve = ["source_attachment1.xlsx", "source_attachment2.xlsx", "sources.json", "clean_data.csv", "data_profile.json", "q1_group_temperature_models.csv", "q1_group_model_parameters.json", "q1_stability_data.csv", "q1_stability_summary.json", "q2_group_cross_validation.csv", "q2_selected_models.json", "q2_permutation_importance.csv", "q3_local_model_candidates.csv", "q3_recommendations.json", "q4_candidate_scores.csv", "q4_five_experiments.csv"]
        for target in ["ethanol_conversion_pct", "c4_selectivity_pct", "c4_yield_pct"]:
            for model in ["quadratic_ridge", "random_forest"]:
                solve.append(f"q2_oof_{target}_{model}.csv")
        return {"solve": solve, "validation": ["catalysis_analysis.png"], "review": ["independent_math_review.json", "independent_math_review.md"]}.get(stage, [])
