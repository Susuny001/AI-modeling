### 4.1 等效转动惯量（第1问）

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
