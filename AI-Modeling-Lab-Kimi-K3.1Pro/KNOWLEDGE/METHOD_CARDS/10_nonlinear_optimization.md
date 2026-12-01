# 非线性优化与全局搜索

## 解决什么问题

目标或约束含非线性，求连续参数、设计量或反演参数。

## 适用场景

曲线拟合、工程参数设计、最优控制离散化、几何定位。

## 数学原理

局部算法沿梯度/近似 Hessian 改进；非凸问题需多起点、全局方法或界。

## 公式及推导

无约束可微目标在局部最优点满足 \(\nabla f(x^*)=0\)。等式约束下构造 \(L=f+\lambda^Tg\)，内部最优满足 \(\nabla f+\sum_i\lambda_i\nabla g_i=0\) 与 \(g=0\)；不等式还需互补松弛等 KKT 条件。

## 基本假设

目标有定义且尺度合理；约束可计算；局部最优不被误称全局。

## 数据要求

初值、边界、参数单位、目标和约束函数；观测反演还需数据权重。

## 求解方法

SciPy `least_squares/minimize/differential_evolution`；多起点并检查约束残差。

## Python 示例

```python
import numpy as np
from scipy.optimize import minimize
f=lambda x:(x[0]-2)**2+np.sin(3*x[0])**2
res=minimize(f,[0.],method='Nelder-Mead',options={'xatol':1e-9})
print(res.fun,res.x,res.success)
```

## 验证方式

多起点分布；目标与约束残差；有限差分梯度；全局搜索与局部精修对照。

## 常见错误

不缩放量级；忽略 `success`；把单次局部结果写成全局最优。

## 不适用条件

不连续黑箱和极高维昂贵目标需要专门代理或启发式，无法保证全局。

## 真实应用案例

炉温曲线可在过炉速度上下界内最大化速度，内层用 ODE 计算峰值和升温约束。
