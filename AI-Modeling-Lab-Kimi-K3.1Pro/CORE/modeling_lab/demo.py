from __future__ import annotations

from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import PolynomialFeatures
from sklearn.pipeline import make_pipeline
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .validation import cross_validate_regressor, one_at_a_time_sensitivity, regression_metrics


class DemoRegressionSolver:
    """可解析的 y=3+2x+噪声 演示：真实比较线性与二次模型，不用于伪装任意赛题。"""

    def _data(self) -> tuple[np.ndarray, np.ndarray]:
        rng = np.random.default_rng(20261201)
        x = np.linspace(-3, 3, 80)
        y = 3 + 2 * x + rng.normal(0, 0.45, len(x))
        return x.reshape(-1, 1), y

    def analyze(self, run_dir: Path, problem: str) -> dict[str, Any]:
        return {"title": "带噪声线性关系的回归演示", "summary": "根据 80 个带噪声观测比较线性和二次回归；用交叉验证而非训练误差选模型。", "questions": ["估计条件均值关系", "检验二次项是否带来样本外收益"], "keywords": ["回归", "交叉验证", "敏感性分析"], "sources": ["内置确定性演示数据，随机种子 20261201"]}

    def candidates(self, run_dir: Path, problem: str) -> dict[str, Any]:
        return {"candidates": [
            {"name": "线性回归", "pros": "参数少、可解释、适合单调线性条件均值", "cons": "无法表达曲率", "decision": "待交叉验证", "reason": "作为低复杂度基线"},
            {"name": "二次多项式回归", "pros": "可表达曲率", "cons": "多两个参数，可能过拟合", "decision": "待交叉验证", "reason": "检验更复杂模型是否有实际收益"},
        ]}

    def derivation(self, run_dir: Path, problem: str) -> dict[str, Any]:
        return {"symbols": [{"name": "x", "meaning": "输入变量", "unit": "1"}, {"name": "y", "meaning": "观测响应", "unit": "1"}, {"name": "beta", "meaning": "回归系数", "unit": "按对应项确定"}], "assumptions": ["条件均值由候选多项式表示", "误差均值为零且观测相互独立", "扰动实验只用于演示参数敏感性，不代表物理参数"], "markdown": "最小二乘目标为 \\[\\min_\\beta \\sum_{i=1}^{n}(y_i-\\hat y_i)^2.\\]\n线性模型令 \\(\\hat y=\\beta_0+\\beta_1x\\)；二次模型增加 \\(\\beta_2x^2\\)。先以五折交叉验证比较 RMSE，再决定是否接受额外复杂度。"}

    def solve(self, run_dir: Path, problem: str) -> dict[str, Any]:
        X, y = self._data()
        factories = {"linear": lambda: LinearRegression(), "quadratic": lambda: make_pipeline(PolynomialFeatures(2), LinearRegression())}
        rows, models, predictions = [], {}, {}
        for name, factory in factories.items():
            model = factory().fit(X, y)
            pred = model.predict(X)
            models[name], predictions[name] = model, pred
            rows.append({"model": name, **regression_metrics(y, pred)})
        pd.DataFrame(rows).to_csv(run_dir / "model_training_metrics.csv", index=False)
        pd.DataFrame({"x": X[:, 0], "y": y, "linear_pred": predictions["linear"], "quadratic_pred": predictions["quadratic"]}).to_csv(run_dir / "predictions.csv", index=False)
        linear = models["linear"]
        result = {"algorithm": "NumPy/Scikit-learn 最小二乘；固定随机种子；五折交叉验证在 validation 阶段执行。", "models": rows, "claims": [{"claim_id": "C1", "text": "线性模型斜率估计", "value": round(float(linear.coef_[0]), 6), "unit": "1", "evidence_paths": ["predictions.csv", "model_training_metrics.csv"], "status": "CONDITIONAL"}, {"claim_id": "C2", "text": "线性模型截距估计", "value": round(float(linear.intercept_), 6), "unit": "1", "evidence_paths": ["predictions.csv"], "status": "CONDITIONAL"}]}
        return result

    def validate(self, run_dir: Path, problem: str) -> dict[str, Any]:
        X, y = self._data()
        factories = {"linear": lambda: LinearRegression(), "quadratic": lambda: make_pipeline(PolynomialFeatures(2), LinearRegression())}
        all_rows = []
        for name, factory in factories.items():
            frame = cross_validate_regressor(factory, X, y, folds=5)
            frame.insert(0, "model", name)
            all_rows.append(frame)
        cv = pd.concat(all_rows, ignore_index=True)
        cv.to_csv(run_dir / "cross_validation.csv", index=False)
        summary = cv.groupby("model")[["MAE", "RMSE", "R2"]].mean().to_dict("index")
        linear_rmse, quad_rmse = summary["linear"]["RMSE"], summary["quadratic"]["RMSE"]
        def evaluate(params: dict[str, float]) -> float:
            return float(params["intercept"] + params["slope"] * 1.5)
        sensitivity = one_at_a_time_sensitivity({"intercept": 3.0, "slope": 2.0}, evaluate)
        sensitivity.to_csv(run_dir / "sensitivity.csv", index=False)
        checks = [{"name": "五折样本外比较", "status": "PASS", "detail": f"线性 RMSE={linear_rmse:.6f}，二次 RMSE={quad_rmse:.6f}"}]
        return {"cv_summary": summary, "checks": checks, "interpretation": f"五折交叉验证中，{'线性' if linear_rmse <= quad_rmse else '二次'}模型平均 RMSE 更低。二次项没有仅凭训练拟合就自动获胜。敏感性表是局部单参数扰动，不是全局敏感度。"}

    def improve(self, run_dir: Path, problem: str) -> dict[str, Any]:
        cv = pd.read_csv(run_dir / "cross_validation.csv")
        means = cv.groupby("model")["RMSE"].mean()
        winner = means.idxmin()
        return {"summary": f"根据样本外 RMSE 保留 {winner} 模型；若后续残差呈曲线或异方差，应重新检查条件均值和误差假设，而不是继续盲目加阶数。", "selected_model": winner, "limitations": "演示只覆盖独立同分布回归，不证明对时间序列、物理机理或优化题同样有效。"}
