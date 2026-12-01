"""生成完整方法卡；内容随脚本版本受 Git 管理，可审查、可再生成。"""
from pathlib import Path

FIELDS = [
    ("problem", "解决什么问题"), ("scenario", "适用场景"), ("principle", "数学原理"),
    ("derivation", "公式及推导"), ("assumptions", "基本假设"), ("data", "数据要求"),
    ("solution", "求解方法"), ("code", "Python 示例"), ("validation", "验证方式"),
    ("errors", "常见错误"), ("limits", "不适用条件"), ("case", "真实应用案例"),
]

METHODS = [
{
"slug":"00_model_selection","title":"模型选择：从题目结构到候选实验",
"problem":"把自然语言赛题转成可比较的候选模型，而不是看到‘预测’就套 ARIMA、看到‘评价’就套 AHP。",
"scenario":"任何新题的第一步，尤其是同一小问同时允许机理模型、统计模型和优化模型时。",
"principle":"先辨认输出类型、因果关系、决策变量、约束、数据生成过程，再用样本外表现、守恒关系和可解释性筛模型。",
"derivation":"候选评分可写为 \\(S_m=w_1F_m+w_2V_m+w_3I_m-w_4C_m\\)，分别表示结构匹配、验证表现、解释性和复杂度。权重只用于整理判断；若模型违反硬约束，直接淘汰，不允许高平均分抵消。",
"assumptions":"候选模型都忠实覆盖同一小问；评价数据未被调参泄漏；硬约束优先于主观评分。",
"data":"题设、字段字典、样本量、时间/空间顺序、单位、可用计算资源；无数据时仍需机理和量纲分析。",
"solution":"列出至少两个实质不同候选→写各自失效条件→设计同一验证集或同一物理算例→计算→保留证据→必要时混合模型。",
"code":"```python\nfrom modeling_lab.knowledge import load_cards, rank_methods\ncards = load_cards('KNOWLEDGE/METHOD_CARDS')\nfor card, score, hits in rank_methods('带约束的离散路径优化', cards):\n    print(card.title, score, hits)  # 初筛，不是自动定论\n```",
"validation":"检查每个小问是否都有模型；对照基线；由未参与建模的人按原题复核约束；记录淘汰原因。",
"errors":"堆砌模型名；把训练误差当选择依据；先定答案再补理由；用很复杂的模型解决简单线性问题。",
"limits":"关键词初筛不能理解新题；评分矩阵不能替代数学正确性和外部评审。",
"case":"2020A 炉温曲线可把牛顿冷却微分方程与纯数据拟合作为候选，再用温度边界、过炉速度约束和实测曲线共同筛选。"
},
{
"slug":"01_calculus","title":"微积分与变分思想",
"problem":"研究连续变化、累积量、极值以及‘单位微小变化的收益’。",
"scenario":"连续几何、速率、面积体积、边际成本、连续最优控制的基础；函数需足够光滑。",
"principle":"导数表示局部变化率，积分表示微元累积；驻点满足一阶必要条件和边界条件。",
"derivation":"若 \\(F(x)=\\int_a^x f(t)dt\\)，取增量：\\(F(x+h)-F(x)=\\int_x^{x+h}f(t)dt\\)。除以 \\(h\\) 并令 \\(h\\to0\\)，连续函数给出 \\(F'(x)=f(x)\\)。一元内部极小点可微时 \\(f'(x^*)=0\\)，再检查二阶条件与边界。",
"assumptions":"所用区间内函数连续/可微；极值存在；变量单位和积分方向明确。",
"data":"解析表达式或足够密的离散观测；数值微分还需误差尺度。",
"solution":"符号求导/积分用 SymPy；无数值解析式时用 SciPy 积分和优化；离散数据优先拟合后再微分或直接用数值方法。",
"code":"```python\nimport sympy as sp\nx = sp.symbols('x', real=True)\nf = x**3 - 3*x\nprint(sp.solve(sp.diff(f, x), x))\nprint(sp.integrate(f, (x, 0, 2)))\n```",
"validation":"量纲检查；对称/极限特例；数值导数与符号导数比较；极值同时检查边界。",
"errors":"把驻点当极值；忘记定义域和边界；对噪声数据直接高阶数值微分。",
"limits":"强不连续、纯粹离散决策或未知函数形式时不能单靠普通微积分。",
"case":"储油罐罐容计算先对截面积沿高度积分，再用罐容表数据校核变位修正。"
},
{
"slug":"02_linear_algebra","title":"线性代数与矩阵分解",
"problem":"处理线性方程组、线性变换、最小二乘、降维和稳定性。",
"scenario":"多变量回归、网络平衡、有限差分离散、主成分分析和马尔可夫链。",
"principle":"矩阵列空间描述可表示的输出；特征值描述线性变换沿特征方向的伸缩；奇异值揭示病态方向。",
"derivation":"最小二乘最小化 \\(\\|Xb-y\\|_2^2\\)。展开并对 \\(b\\) 求导：\\(2X^T(Xb-y)=0\\)，故 \\(X^TXb=X^Ty\\)。当列满秩时可写 \\(b=(X^TX)^{-1}X^Ty\\)，计算上通常用 QR/SVD 而非显式求逆。",
"assumptions":"线性结构合理；方程尺度和单位处理恰当；满秩或采用秩亏处理。",
"data":"数值矩阵、变量含义与尺度；缺失值和近共线性需诊断。",
"solution":"NumPy `linalg.solve/qr/svd/lstsq`；稀疏大矩阵用 SciPy 稀疏模块。",
"code":"```python\nimport numpy as np\nX = np.array([[1.,0.],[1.,1.],[1.,2.]])\ny = np.array([1.,2.,2.])\nb, residuals, rank, s = np.linalg.lstsq(X, y, rcond=None)\nprint(b, rank, s)\n```",
"validation":"代回残差 \\(Ax-b\\)；秩和条件数；缩放不变性；小矩阵解析解对照。",
"errors":"显式求逆造成不必要误差；混淆行/列含义；忽视条件数和量纲。",
"limits":"强非线性关系不能只因可矩阵化就称线性模型；秩亏时唯一解解释失效。",
"case":"炉温模型的离散热传导方程可写为三对角线性系统，用稀疏求解提高规模适应性。"
},
{
"slug":"03_probability_statistics","title":"概率论与数理统计",
"problem":"描述随机性、由样本推断总体，并量化结论不确定性。",
"scenario":"抽样调查、假设检验、区间估计、随机需求、测量误差和分布拟合。",
"principle":"随机变量用分布刻画；估计量本身也是随机变量；置信区间反映重复抽样的覆盖率而非单次参数随机。",
"derivation":"独立同分布样本均值 \\(\\bar X=n^{-1}\\sum_iX_i\\)。由线性性 \\(E\\bar X=\\mu\\)，独立性给出 \\(Var(\\bar X)=\\sigma^2/n\\)。标准化后 \\(Z=(\\bar X-\\mu)/(\\sigma/\\sqrt n)\\)，大样本下近似标准正态，据此构造区间。",
"assumptions":"抽样机制明确；独立性或相关结构可建模；所用矩存在；检验原假设清晰。",
"data":"原始观测、抽样设计、样本量、缺失机制；不能只保留均值。",
"solution":"SciPy 分布和检验、Statsmodels 推断；小样本考虑精确检验或 bootstrap。",
"code":"```python\nimport numpy as np\nfrom scipy import stats\nx = np.array([1.2,1.4,1.3,1.5,1.1])\nci = stats.t.interval(0.95, len(x)-1, loc=x.mean(), scale=stats.sem(x))\nprint(x.mean(), ci)\n```",
"validation":"残差和分布诊断；多重比较校正；模拟检验区间覆盖率；效应量与 p 值同时报告。",
"errors":"把 p 值当原假设为真的概率；忽略相关样本；反复试检验却不校正。",
"limits":"样本不是目标总体的代表时，再精细的推断也有选择偏差。",
"case":"原材料供货可靠性可用到货量的经验分布和置信区间描述，而非只给一个平均数。"
},
{
"slug":"04_ordinary_differential_equations","title":"常微分方程",
"problem":"描述状态随单一自变量连续演化的规律，如温度、人口、浓度和角速度。",
"scenario":"有明确速率机理、初值和守恒关系；空间变化可先离散成 ODE 系统。",
"principle":"用状态变化率 \\(dx/dt=f(t,x)\\) 表达因果，初值确定一条轨迹。",
"derivation":"指数衰减满足 \\(dx/dt=-kx\\)。分离变量 \\(dx/x=-kdt\\)，积分得 \\(\\ln|x|=-kt+C\\)，代入 \\(x(0)=x_0\\) 得 \\(x=x_0e^{-kt}\\)。",
"assumptions":"状态和参数定义一致；初值已知或可估计；右端满足所需光滑性；时间单位统一。",
"data":"初值、参数、若干轨迹观测；刚性问题需了解时间尺度。",
"solution":"SymPy 求简单解析解；SciPy `solve_ivp` 数值求解，刚性系统尝试 Radau/BDF。",
"code":"```python\nimport numpy as np\nfrom scipy.integrate import solve_ivp\nsol = solve_ivp(lambda t,x:-0.2*x, [0,10], [100.], dense_output=True)\nprint(sol.sol(5)[0], 100*np.exp(-1))\n```",
"validation":"平衡点和极限；能量/质量守恒；缩小容差对照；解析解或不同算法对照。",
"errors":"初值漏写；参数拟合不可辨识；把数值振荡当物理振荡。",
"limits":"空间分布显著时通常需偏微分方程；纯离散事件系统需其他模型。",
"case":"制动器试验台可用刚体转动方程描述主轴角速度，电流控制通过等效驱动力矩进入右端。"
},
{
"slug":"05_numerical_methods","title":"数值计算、插值与误差控制",
"problem":"在解析解不可得时求根、积分、微分方程和离散逼近，并估计误差。",
"scenario":"非线性方程、复杂积分、离散观测重建、微分方程数值解。",
"principle":"用可计算的近似替代连续对象；截断误差和舍入误差必须分别检查。",
"derivation":"中心差分：\\(f(x+h)=f+hf'+h^2f''/2+h^3f'''/6+O(h^4)\\)，\\(f(x-h)=f-hf'+h^2f''/2-h^3f'''/6+O(h^4)\\)。相减得 \\([f(x+h)-f(x-h)]/(2h)=f'(x)+O(h^2)\\)。",
"assumptions":"函数光滑阶数满足格式要求；网格与容差合理；浮点尺度不过小。",
"data":"节点、函数值或右端函数；插值需覆盖目标区间。",
"solution":"SciPy `brentq/quad/solve_ivp/interp1d/CubicSpline`；做步长减半研究。",
"code":"```python\nfrom scipy.optimize import brentq\nf=lambda x:x*x-2\nr=brentq(f,0,2,xtol=1e-12)\nprint(r, f(r))\n```",
"validation":"网格加密收敛阶；残差；保守量；与解析解/高精度解对照。",
"errors":"高次多项式全局插值振荡；把求解器默认容差当现实精度；外推不提示。",
"limits":"数据噪声很大时高精度插值不等于高准确度；不适定反问题需正则化。",
"case":"罐容几何积分可分别用符号积分和数值积分核对，变位参数再用数值优化识别。"
},
{
"slug":"06_regression","title":"回归分析与正则化",
"problem":"估计输入与响应的条件均值关系，做解释、预测和反演。",
"scenario":"连续响应、有自变量和可推广样本；线性、广义线性或正则化扩展。",
"principle":"用损失函数衡量拟合，用概率假设解释不确定性；岭回归用惩罚缓解病态。",
"derivation":"OLS 由 \\(X^TXb=X^Ty\\) 得估计。岭回归最小化 \\(\\|y-Xb\\|_2^2+\\lambda\\|b\\|_2^2\\)，求导得 \\((X^TX+\\lambda I)b=X^Ty\\)，因此改善近共线方向的可估性但引入偏差。",
"assumptions":"误差结构与模型匹配；训练测试同分布或偏移被处理；正则化前特征尺度已处理。",
"data":"响应、特征、时间/组别、异常值说明；推断需足够样本和误差诊断。",
"solution":"Statsmodels 做统计推断；Scikit-learn 做预测、管道和交叉验证。",
"code":"```python\nfrom sklearn.pipeline import make_pipeline\nfrom sklearn.preprocessing import StandardScaler\nfrom sklearn.linear_model import Ridge\nmodel=make_pipeline(StandardScaler(),Ridge(alpha=1.0))\n# model.fit(X_train,y_train); print(model.predict(X_test))\n```",
"validation":"按时间/组划分的样本外误差；残差、异方差、影响点；与简单基线比较。",
"errors":"数据泄漏；只看 R²；把相关当因果；未缩放就惩罚系数。",
"limits":"严重分布偏移、纯机理守恒问题或小样本高维无约束时需谨慎。",
"case":"2021B 可回归考察温度、乙醇浓度等条件与 C4 烯烃收率的关系，并必须用独立试验点验证。"
},
{
"slug":"07_time_series","title":"时间序列、ARIMA 与状态空间",
"problem":"利用时间依赖做预测和动态解释，保留时间顺序。",
"scenario":"按固定间隔观测的销量、温度、流量；有趋势、季节性或自相关。",
"principle":"AR 用历史值解释当前，MA 用历史冲击，差分处理部分非平稳；状态空间分离隐状态与观测。",
"derivation":"AR(1)：\\(y_t=c+\\phi y_{t-1}+e_t\\)。反复代入得 \\(y_t=c\\sum_{j=0}^{k-1}\\phi^j+\\phi^k y_{t-k}+\\sum_{j=0}^{k-1}\\phi^je_{t-j}\\)。当 \\(|\\phi|<1\\)，长期均值收敛到 \\(c/(1-\\phi)\\)。",
"assumptions":"时间戳和采样间隔可靠；平稳性或差分/季节项处理合理；残差近似无自相关。",
"data":"足够长的有序序列、缺失和异常记录、外部事件；不能随机打乱划分。",
"solution":"Statsmodels ARIMA/SARIMAX/状态空间；滚动起点评估；简单季节朴素法作基线。",
"code":"```python\n# from statsmodels.tsa.statespace.sarimax import SARIMAX\n# fit=SARIMAX(y_train,order=(1,1,1),enforce_stationarity=False).fit(disp=False)\n# pred=fit.get_forecast(len(y_test)).predicted_mean\n```",
"validation":"滚动/扩展窗口；多步预测误差；残差 ACF；与朴素预测比较。",
"errors":"随机 K 折泄漏未来；差分后忘记还原单位；只报拟合曲线。",
"limits":"结构突变、观测太短或未来外生变量未知时预测区间会很不可靠。",
"case":"蔬菜销量可用日周期、节假日和价格外生变量建立 SARIMAX，并用最近若干天滚动回测。"
},
{
"slug":"08_linear_programming","title":"线性规划",
"problem":"在线性等式/不等式约束下优化线性目标。",
"scenario":"资源配置、运输、生产计划、配比和收益成本均为线性或可分段线性化。",
"principle":"可行域为多面体；若有限最优解存在，至少一个顶点最优；对偶给出价值与资源影子价格。",
"derivation":"标准形 \\(\\min c^Tx,\\ Ax=b,\\ x\\ge0\\)。若对偶 \\(A^Ty\\le c\\)，则任意可行 \\(x,y\\) 有 \\(c^Tx-y^TAx=(c-A^Ty)^Tx\\ge0\\)，又 \\(y^TAx=y^Tb\\)，故 \\(c^Tx\\ge b^Ty\\)，即弱对偶界。",
"assumptions":"变量连续；目标和约束确为线性；模型尺度与系数可靠。",
"data":"成本、资源上限、需求、技术系数及单位；不需要历史样本但需参数来源。",
"solution":"PuLP/SciPy HiGHS；检查状态、可行性和对偶；大规模用稀疏矩阵。",
"code":"```python\nimport pulp\nx=pulp.LpVariable('x',0); y=pulp.LpVariable('y',0)\np=pulp.LpProblem('demo',pulp.LpMaximize); p+=3*x+2*y; p+=x+y<=4; p+=x+3*y<=6\np.solve(pulp.PULP_CBC_CMD(msg=False)); print(pulp.value(p.objective))\n```",
"validation":"逐条代回约束；目标手算；对偶界；参数扰动观察瓶颈。",
"errors":"最大化方向写反；单位混用；求解失败仍读取变量值。",
"limits":"整数选择或非凸关系不能直接当普通 LP；错误线性化会改变答案。",
"case":"供应商订购量可在产能、运输和需求约束下最小化总成本，并用影子价格识别关键资源。"
},
{
"slug":"09_integer_programming","title":"整数规划与混合整数规划",
"problem":"处理是否选择、离散批量、路径、排程等不可拆分的决策。",
"scenario":"0-1 选址、车辆路径、工序顺序、订单分配；目标约束可线性表达。",
"principle":"在离散可行域优化；分支定界用连续松弛给出界，逐步切分空间。",
"derivation":"选址激活约束：若 \\(y_j\\in\\{0,1\\}\\) 表示是否开放，\\(x_{ij}\\) 为分配量，则 \\(x_{ij}\\le M_{ij}y_j\\)。当 \\(y_j=0\\) 强制无分配；当 \\(y_j=1\\) 恢复容量范围。M 必须取尽可能紧的有效上界。",
"assumptions":"离散语义真实；大 M 有效且不过大；求解器 Gap 和时间限制被记录。",
"data":"离散选项、容量、固定成本、前后置关系和合理上界。",
"solution":"PuLP+CBC/HiGHS；先小例穷举对照；大规模再给启发式并报告最优间隙。",
"code":"```python\nimport pulp\nx=pulp.LpVariable('x',cat='Binary'); y=pulp.LpVariable('y',cat='Binary')\np=pulp.LpProblem('choose',pulp.LpMaximize); p+=4*x+5*y; p+=2*x+3*y<=4\np.solve(pulp.PULP_CBC_CMD(msg=False)); print(x.value(),y.value())\n```",
"validation":"小规模穷举；可行解重构；上下界与 Gap；约束逐条审计。",
"errors":"把连续结果四舍五入当最优；大 M 过大；忽略求解器超时。",
"limits":"巨大弱模型可能难求；强非凸离散问题需专门重构或近似。",
"case":"穿越沙漠可把每日位置、购买量和挖矿决策建成时空网络混合整数模型，并与动态规划对照。"
},
{
"slug":"10_nonlinear_optimization","title":"非线性优化与全局搜索",
"problem":"目标或约束含非线性，求连续参数、设计量或反演参数。",
"scenario":"曲线拟合、工程参数设计、最优控制离散化、几何定位。",
"principle":"局部算法沿梯度/近似 Hessian 改进；非凸问题需多起点、全局方法或界。",
"derivation":"无约束可微目标在局部最优点满足 \\(\\nabla f(x^*)=0\\)。等式约束下构造 \\(L=f+\\lambda^Tg\\)，内部最优满足 \\(\\nabla f+\\sum_i\\lambda_i\\nabla g_i=0\\) 与 \\(g=0\\)；不等式还需互补松弛等 KKT 条件。",
"assumptions":"目标有定义且尺度合理；约束可计算；局部最优不被误称全局。",
"data":"初值、边界、参数单位、目标和约束函数；观测反演还需数据权重。",
"solution":"SciPy `least_squares/minimize/differential_evolution`；多起点并检查约束残差。",
"code":"```python\nimport numpy as np\nfrom scipy.optimize import minimize\nf=lambda x:(x[0]-2)**2+np.sin(3*x[0])**2\nres=minimize(f,[0.],method='Nelder-Mead',options={'xatol':1e-9})\nprint(res.fun,res.x,res.success)\n```",
"validation":"多起点分布；目标与约束残差；有限差分梯度；全局搜索与局部精修对照。",
"errors":"不缩放量级；忽略 `success`；把单次局部结果写成全局最优。",
"limits":"不连续黑箱和极高维昂贵目标需要专门代理或启发式，无法保证全局。",
"case":"炉温曲线可在过炉速度上下界内最大化速度，内层用 ODE 计算峰值和升温约束。"
},
{
"slug":"11_multiobjective_optimization","title":"多目标优化与 Pareto 分析",
"problem":"同时处理成本、收益、风险等不可直接互换的目标。",
"scenario":"目标冲突且决策者能说明偏好，或需要展示权衡方案集合。",
"principle":"若一个方案在所有目标不劣且至少一个更好，则支配另一方案；非支配方案构成 Pareto 前沿。",
"derivation":"加权和 \\(\\min\\sum_kw_k f_k(x)\\) 可找部分支撑 Pareto 点；\\(\\varepsilon\\)-约束法保留一个主目标，其余 \\(f_k(x)\\le\\varepsilon_k\\)。改变 \\(\\varepsilon\\) 能探索部分非凸前沿，避免权重难选的问题。",
"assumptions":"目标方向、量纲和优先级明确；偏好不是伪装成客观事实。",
"data":"各目标函数、约束、偏好或阈值、尺度；不同目标需规范化。",
"solution":"先分别求单目标极值确定范围，再加权和/ε约束扫描；用真实约束重算每点。",
"code":"```python\n# 对 eps 网格逐一求解 min cost(x), s.t. risk(x) <= eps\n# 保存每点的 cost/risk/约束残差，再删除被支配点\n```",
"validation":"支配关系程序检查；极端权重；不同偏好下推荐是否稳定；约束余量。",
"errors":"未归一化直接相加；只给一个加权答案不解释偏好；把折线连接当真实前沿。",
"limits":"目标本身不可测或决策者完全无偏好时，不能武断给唯一最优。",
"case":"原材料订购可同时最小化成本和供应中断风险，用 ε 约束展示不同风险预算下的采购组合。"
},
{
"slug":"12_forecasting_models","title":"预测模型：灰色、马尔可夫与组合预测",
"problem":"在小样本、状态转移或多模型互补条件下预测未来。",
"scenario":"GM(1,1) 适合单调小样本近似指数趋势；马尔可夫链适合离散状态转移；组合预测利用互补误差。",
"principle":"灰色模型累加平滑趋势；马尔可夫模型估计 \\(P(X_{t+1}=j|X_t=i)\\)；组合用验证表现分配权重。",
"derivation":"GM(1,1) 对原序列一次累加 \\(x^{(1)}_k=\\sum_{i=1}^kx^{(0)}_i\\)，拟合 \\(dx^{(1)}/dt+ax^{(1)}=b\\)，其连续解 \\(x^{(1)}(t)=C e^{-at}+b/a\\)，再累减还原。推导只在模型假设下成立，不是小样本万能证明。",
"assumptions":"灰色序列非负且趋势稳定；马尔可夫状态定义充分且转移近似稳定；组合权重由历史外样本决定。",
"data":"有序时间戳；灰色模型通常需短而规则序列；转移矩阵需足够转移计数。",
"solution":"实现 GM 并用滚动回测；Statsmodels/Pandas 估计转移；与朴素法、回归或 ARIMA 比较。",
"code":"```python\nimport numpy as np\nP=np.array([[.8,.2],[.3,.7]])\np=np.array([1.,0.]); print(p@P)  # 下一期状态概率\n```",
"validation":"滚动预测、区间覆盖率、转移矩阵时间稳定性；朴素基线必须存在。",
"errors":"GM 用于强周期震荡；用同一数据调权重又报训练误差；状态概率不归一。",
"limits":"重大结构变化时历史规律可能失效；小样本并不自动证明灰色模型优于其他模型。",
"case":"销量突变频繁时，可用马尔可夫状态描述高/低需求转换，并与直接数值预测做误差对照。"
},
{
"slug":"13_machine_learning","title":"机器学习、树模型与模型解释",
"problem":"从复杂非线性特征中学习预测函数，处理表格数据交互。",
"scenario":"样本量足够、特征与标签明确、预测优先于闭式机理；树模型、随机森林、 boosting 等。",
"principle":"通过损失最小化和模型容量控制学习关系；集成降低单模型方差或偏差。",
"derivation":"随机森林对 B 棵树取 \\(\\hat y=B^{-1}\\sum_bT_b(x)\\)。若各树误差有方差 \\(\\sigma^2\\)、平均相关系数 \\(\\rho\\)，等权平均方差可写为 \\(\\rho\\sigma^2+(1-\\rho)\\sigma^2/B\\)，说明降低树间相关与增加树数都重要。",
"assumptions":"训练测试分布可比较；分组/时间泄漏被阻止；标签质量可靠。",
"data":"特征字典、样本来源、时间组标识、缺失和类别编码；数据量需支持复杂度。",
"solution":"Scikit-learn Pipeline；交叉验证调参；随机森林/梯度提升与线性基线比较。",
"code":"```python\nfrom sklearn.ensemble import RandomForestRegressor\nmodel=RandomForestRegressor(n_estimators=200,random_state=42,n_jobs=-1)\n# model.fit(X_train,y_train); pred=model.predict(X_test)\n```",
"validation":"嵌套或独立测试集；分组/时间切分；学习曲线；置换重要性和误差分层。",
"errors":"全数据先做特征选择；只报随机划分高分；把特征重要性当因果。",
"limits":"小样本、强外推或必须满足物理守恒时，纯黑箱通常不可靠。",
"case":"蔬菜定价可用历史销量、价格、品类和日期训练树模型，但测试集必须按时间后置。"
},
{
"slug":"14_neural_networks","title":"神经网络与物理约束学习",
"problem":"逼近高维非线性映射，或在数据和物理方程之间联合建模。",
"scenario":"较多样本、复杂感知/序列/函数逼近；PINN 需明确微分方程和初边值。",
"principle":"复合函数通过反向传播求梯度；正则化和验证集控制泛化；物理残差可作为额外损失。",
"derivation":"两层网络 \\(f(x)=W_2\\sigma(W_1x+b_1)+b_2\\)。总损失可设 \\(L=L_{data}+\\lambda L_{physics}+\\mu L_{boundary}\\)，各项量纲和尺度需处理；\\(\\lambda\\) 不是越大越好，应由验证选择。",
"assumptions":"数据量和质量足够；训练/测试隔离；物理项正确；计算预算允许。",
"data":"标准化输入、标签或 PDE 配点、初边值、独立测试数据；需固定随机种子。",
"solution":"PyTorch/JAX 等专门框架；先用小网络和简单基线；本实验室默认不引入 GPU 依赖。",
"code":"```python\n# 需要单独安装 PyTorch 后使用：\n# model=torch.nn.Sequential(torch.nn.Linear(d,32),torch.nn.Tanh(),torch.nn.Linear(32,1))\n# loss=torch.nn.functional.mse_loss(model(X),y)\n```",
"validation":"独立测试、学习曲线、不同种子、物理守恒与外推测试；和简单模型比较。",
"errors":"小样本直接深网；测试集参与早停调参；把 PINN 残差小等同于真实误差小。",
"limits":"默认无 GPU、小样本和强解释要求场景通常不划算；不保证外推。",
"case":"复杂热场可在数据不足时加入热传导方程残差，但必须用未参与训练的温度测点验证。"
},
{
"slug":"15_mechanistic_dynamics","title":"机理建模、守恒与动力学",
"problem":"从质量、能量、动量、热平衡等机制建立可解释模型。",
"scenario":"系统结构已知、需外推或解释参数物理意义；数据用于识别和校核而非替代机理。",
"principle":"控制体累积率=输入-输出+生成；本构关系把通量与状态联系。",
"derivation":"集中参数冷却：控制体能量 \\(C T\\) 的变化满足 \\(C\\,dT/dt=-hA(T-T_e)\\)。整理得 \\(dT/dt=-(hA/C)(T-T_e)\\)，令 \\(k=hA/C\\) 后积分得 \\(T-T_e=(T_0-T_e)e^{-kt}\\)。",
"assumptions":"控制体、集中参数或分布参数简化合理；守恒项无遗漏；参数符号和单位正确。",
"data":"几何、物性、初边值、边界环境、观测轨迹；参数可辨识性需检查。",
"solution":"量纲分析→守恒方程→本构关系→离散/求解→参数识别→独立轨迹验证。",
"code":"```python\n# dT/dt=-k*(T-Te)，使用 scipy.integrate.solve_ivp 求解\n# 比较不同容差和解析指数解，再拟合 k\n```",
"validation":"守恒余额、极限情形、单位、参数物理范围、不同工况外推。",
"errors":"模型复杂但参数不可识别；边界条件缺失；把拟合好当机理正确。",
"limits":"机理完全未知且数据丰富时，纯机理成本可能过高；可混合建模。",
"case":"2020A 炉温曲线以热平衡和牛顿冷却为骨架，利用附件温度数据辨识各温区换热参数。"
},
{
"slug":"16_monte_carlo","title":"蒙特卡洛模拟与随机实验",
"problem":"用随机样本估计概率、期望、风险和复杂系统输出分布。",
"scenario":"闭式积分困难、随机需求/天气/故障，或需要传播输入不确定性。",
"principle":"独立样本均值依大数定律趋近期望，中心极限定理给出 Monte Carlo 标准误。",
"derivation":"若 \\(X_i\\) 独立同分布、均值 \\(\\mu\\)、方差 \\(\\sigma^2\\)，则 \\(\\hat\\mu=n^{-1}\\sum X_i\\) 的方差为 \\(\\sigma^2/n\\)，标准误用 \\(s/\\sqrt n\\) 估计；因此误差通常按 \\(n^{-1/2}\\) 下降。",
"assumptions":"随机数种子固定；输入分布有相关结构依据；抽样独立或方差修正正确。",
"data":"输入分布、相关系数、系统规则和场景约束；分布不能只凭想象。",
"solution":"NumPy Generator；先做小样本调试，再增加样本；报告标准误和分位数。",
"code":"```python\nimport numpy as np\nrng=np.random.default_rng(42)\nx=rng.normal(0,1,10000)\nprint(x.mean(),x.std(ddof=1)/np.sqrt(len(x)))\n```",
"validation":"不同种子、样本量收敛、理论分布矩、极端场景；不要只画直方图。",
"errors":"未固定种子；把输入不确定性误称全部不确定性；忽略相关性。",
"limits":"分布完全未知时输出只反映主观假设；稀有事件需专门抽样。",
"case":"穿越沙漠可对未知天气序列做 Monte Carlo，比较固定策略的到达概率和资金分布。"
},
{
"slug":"17_comprehensive_evaluation","title":"综合评价、AHP 与 TOPSIS",
"problem":"把多指标转成可解释的排序，并显式处理权重和指标方向。",
"scenario":"指标可量化、方案有限、偏好需透明；适合辅助决策而非制造绝对真理。",
"principle":"AHP 用成对比较构造权重并检查一致性；TOPSIS 用到理想解和负理想解的相对距离排序。",
"derivation":"规范化向量 \\(r_{ij}=x_{ij}/\\sqrt{\\sum_i x_{ij}^2}\\)，加权 \\(v_{ij}=w_jr_{ij}\\)。到正/负理想距离 \\(D_i^\\pm=\\sqrt{\\sum_j(v_{ij}-v_j^\\pm)^2}\\)，得分 \\(C_i=D_i^-/(D_i^++D_i^-)\\)。成本型指标必须先正确转换理想点。",
"assumptions":"指标定义独立清楚；权重来源有依据；补偿性排序符合决策意图。",
"data":"方案×指标矩阵、成本/效益方向、缺失值、权重和阈值。",
"solution":"标准化和方向处理→权重→TOPSIS/其他方法→权重扰动→秩相关比较。",
"code":"```python\nimport numpy as np\nX=np.array([[1.,80.],[2.,60.],[3.,40.]])\nr=X/np.sqrt((X**2).sum(axis=0)); w=np.array([.5,.5]); v=r*w\nbest=v.max(axis=0); worst=v.min(axis=0)\nscore=np.linalg.norm(v-worst,axis=1)/(np.linalg.norm(v-best,axis=1)+np.linalg.norm(v-worst,axis=1))\nprint(score)\n```",
"validation":"一致性比率、权重敏感性、删指标实验、不同评价法秩相关。",
"errors":"成本指标方向弄反；主观权重装成客观；归一化方式改变却不报告。",
"limits":"指标高度重复、样本太少或不允许目标补偿时需谨慎。",
"case":"会议筹备可对宾馆距离、价格、容量等综合评价，并检验权重变化是否改变推荐。"
},
{
"slug":"18_model_validation","title":"模型检验、交叉验证与残差诊断",
"problem":"判断模型是否算对、是否泛化、是否满足题设和基本假设。",
"scenario":"所有模型；统计预测、机理仿真和优化分别需要不同证据。",
"principle":"正确性、泛化、现实有效性分层验证；训练拟合好只说明模型能重现训练集。",
"derivation":"测试误差 \\(E_{test}=n_t^{-1}\\sum_{i\\in test}(y_i-\\hat y_i)^2\\)。若测试集参与调参，它估计的是被选模型在已用数据上的表现，通常偏乐观；需独立最终测试或嵌套交叉验证。",
"assumptions":"验证指标对应题目目标；划分无泄漏；基线合理；数值容差独立设置。",
"data":"原始观测、划分标识、预测、模型版本、参数和随机种子；优化题需可行解与界。",
"solution":"小解析例→守恒/约束→样本外或独立工况→基线比较→残差/误差分层→复现。",
"code":"```python\nfrom modeling_lab.validation import regression_metrics\nprint(regression_metrics([1,2,3],[1.1,1.9,3.2]))\n```",
"validation":"元验证：人为制造错误模型，检验流程能否发现；恢复运行后结果哈希一致。",
"errors":"只画拟合图；测试集泄漏；所有检查由生成答案的同一逻辑自评。",
"limits":"开放问题没有唯一真值时，验证只能说明证据强弱，不能宣布绝对正确。",
"case":"制动器控制可先用零误差输入、恒定惯量等特例检查电流公式，再与实测转速曲线比较。"
},
{
"slug":"19_sensitivity_analysis","title":"敏感性分析：局部与全局",
"problem":"量化输入参数变化对输出和推荐方案的影响，识别关键因素。",
"scenario":"参数估计有误差、价格/天气/物性可能变化，或需要解释模型稳定性。",
"principle":"局部单参数法改变一个输入；全局方法联合采样，可发现交互；优化模型还需看决策是否改变。",
"derivation":"归一化局部敏感度 \\(S_p=\\partial\\ln f/\\partial\\ln p=(p/f)\\partial f/\\partial p\\)。中心差分 \\(\\partial f/\\partial p\\approx[f(p+h)-f(p-h)]/(2h)\\)，但 f 接近零时归一化指标不稳定，应改报绝对变化。",
"assumptions":"扰动范围合理；局部法不冒充交互分析；每次重算都满足约束。",
"data":"基线参数、扰动范围、输出函数、参数相关性和约束。",
"solution":"±5%/±10% OAT→必要用 Latin hypercube/Sobol→记录输出和最优决策变化→解释。",
"code":"```python\nfrom modeling_lab.validation import one_at_a_time_sensitivity\nf=lambda p:p['a']*p['b']\nprint(one_at_a_time_sensitivity({'a':2.,'b':3.},f))\n```",
"validation":"步长减半、扰动范围对照、排序是否稳定、交互项专项检查。",
"errors":"参数同时改却称单因素；输出接近零仍算百分比；只报图不解释决策。",
"limits":"模型结构错误时，参数敏感不代表模型可信；离散跳变处局部导数不够。",
"case":"炉温峰值可对各温区换热系数分别扰动，观察最优过炉速度是否改变。"
},
{
"slug":"20_robustness_analysis","title":"稳健性、不确定性与压力测试",
"problem":"检验模型在噪声、分布偏移、极端场景和近似假设破坏时是否仍可用。",
"scenario":"供应波动、天气未知、测量误差、参数漂移和安全相关决策。",
"principle":"敏感性关注输出变化，稳健性还关注约束违反、失败概率和决策可接受性。",
"derivation":"经验失败率 \\(\\hat p=k/n\\)，其独立 Bernoulli 标准误 \\(\\sqrt{\\hat p(1-\\hat p)/n}\\)。零失败不等于失败率为零，应给置信上界。分布鲁棒可写为 \\(\\min_x\\max_{P\\in\\mathcal P}E_P[L(x,\\xi)]\\)。",
"assumptions":"压力场景覆盖现实风险；噪声模型和相关性有依据；约束判定明确。",
"data":"基线与扰动分布、极端场景、输出和逐场景约束余量、失败标签。",
"solution":"Monte Carlo 噪声→参数漂移→结构偏差→极端天气/需求→报告分位数和失败率。",
"code":"```python\nfrom modeling_lab.validation import monte_carlo_robustness\nf=lambda p:p['capacity']-p['demand']\nr=monte_carlo_robustness({'capacity':110.,'demand':100.},f,n=1000)\nprint({k:v for k,v in r.items() if k!='samples'})\n```",
"validation":"不同种子、场景覆盖矩阵、失败率区间、最坏场景和修复后对照。",
"errors":"只加小高斯噪声；零失败写‘绝对可靠’；忽略离散决策重新优化。",
"limits":"未考虑的场景仍可能失败；经验模拟不能证明安全保证。",
"case":"原材料采购可对供应量下降、运输延迟和需求增加做压力测试，报告缺货概率而非只报平均成本。"
},
]


def render(m):
    lines = [f"# {m['title']}", ""]
    for key, heading in FIELDS:
        lines.extend([f"## {heading}", "", m[key], ""])
    return "\n".join(lines)


def main():
    out = Path(__file__).resolve().parents[1] / "KNOWLEDGE" / "METHOD_CARDS"
    out.mkdir(parents=True, exist_ok=True)
    for method in METHODS:
        (out / f"{method['slug']}.md").write_text(render(method), encoding="utf-8", newline="\n")
    index = ["# 数学建模方法卡索引", "", "每张卡均含问题、场景、原理、推导、假设、数据、求解、代码、验证、错误、边界和案例。", ""]
    index += [f"- [{m['title']}](METHOD_CARDS/{m['slug']}.md)" for m in METHODS]
    (out.parent / "README.md").write_text("\n".join(index) + "\n", encoding="utf-8", newline="\n")
    print(f"已生成 {len(METHODS)} 张完整方法卡")


if __name__ == "__main__":
    main()
