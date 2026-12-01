# 回归分析与正则化

## 解决什么问题

估计输入与响应的条件均值关系，做解释、预测和反演。

## 适用场景

连续响应、有自变量和可推广样本；线性、广义线性或正则化扩展。

## 数学原理

用损失函数衡量拟合，用概率假设解释不确定性；岭回归用惩罚缓解病态。

## 公式及推导

OLS 由 \(X^TXb=X^Ty\) 得估计。岭回归最小化 \(\|y-Xb\|_2^2+\lambda\|b\|_2^2\)，求导得 \((X^TX+\lambda I)b=X^Ty\)，因此改善近共线方向的可估性但引入偏差。

## 基本假设

误差结构与模型匹配；训练测试同分布或偏移被处理；正则化前特征尺度已处理。

## 数据要求

响应、特征、时间/组别、异常值说明；推断需足够样本和误差诊断。

## 求解方法

Statsmodels 做统计推断；Scikit-learn 做预测、管道和交叉验证。

## Python 示例

```python
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
model=make_pipeline(StandardScaler(),Ridge(alpha=1.0))
# model.fit(X_train,y_train); print(model.predict(X_test))
```

## 验证方式

按时间/组划分的样本外误差；残差、异方差、影响点；与简单基线比较。

## 常见错误

数据泄漏；只看 R²；把相关当因果；未缩放就惩罚系数。

## 不适用条件

严重分布偏移、纯机理守恒问题或小样本高维无约束时需谨慎。

## 真实应用案例

2021B 可回归考察温度、乙醇浓度等条件与 C4 烯烃收率的关系，并必须用独立试验点验证。
