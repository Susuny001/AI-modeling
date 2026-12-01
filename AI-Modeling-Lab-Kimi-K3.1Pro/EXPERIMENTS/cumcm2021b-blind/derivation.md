### 收率定义与百分数换算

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

把温度、Co负载量、Co/SiO2质量、HAP质量、质量比、乙醇浓度和装料方式组成向量 \(\mathbf z\)。二次Ridge最小化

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
