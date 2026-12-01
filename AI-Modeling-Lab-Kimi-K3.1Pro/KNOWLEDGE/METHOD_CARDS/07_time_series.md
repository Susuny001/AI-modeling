# 时间序列、ARIMA 与状态空间

## 解决什么问题

利用时间依赖做预测和动态解释，保留时间顺序。

## 适用场景

按固定间隔观测的销量、温度、流量；有趋势、季节性或自相关。

## 数学原理

AR 用历史值解释当前，MA 用历史冲击，差分处理部分非平稳；状态空间分离隐状态与观测。

## 公式及推导

AR(1)：\(y_t=c+\phi y_{t-1}+e_t\)。反复代入得 \(y_t=c\sum_{j=0}^{k-1}\phi^j+\phi^k y_{t-k}+\sum_{j=0}^{k-1}\phi^je_{t-j}\)。当 \(|\phi|<1\)，长期均值收敛到 \(c/(1-\phi)\)。

## 基本假设

时间戳和采样间隔可靠；平稳性或差分/季节项处理合理；残差近似无自相关。

## 数据要求

足够长的有序序列、缺失和异常记录、外部事件；不能随机打乱划分。

## 求解方法

Statsmodels ARIMA/SARIMAX/状态空间；滚动起点评估；简单季节朴素法作基线。

## Python 示例

```python
# from statsmodels.tsa.statespace.sarimax import SARIMAX
# fit=SARIMAX(y_train,order=(1,1,1),enforce_stationarity=False).fit(disp=False)
# pred=fit.get_forecast(len(y_test)).predicted_mean
```

## 验证方式

滚动/扩展窗口；多步预测误差；残差 ACF；与朴素预测比较。

## 常见错误

随机 K 折泄漏未来；差分后忘记还原单位；只报拟合曲线。

## 不适用条件

结构突变、观测太短或未来外生变量未知时预测区间会很不可靠。

## 真实应用案例

蔬菜销量可用日周期、节假日和价格外生变量建立 SARIMAX，并用最近若干天滚动回测。
