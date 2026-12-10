# 日销量预测回测

给定一段按日期排列的日销量数据，在每个预测日结束时用已知销量预测接下来七天。用这个可复现的基线检验候选模型和提示词要求的输出。

使用 Python 3.10 及以上版本，从仓库根目录运行。

```sh
python -B -m benchmarking.backtest benchmarking/fixtures/daily_sales.csv \
  --first-cutoff 2024-01-14 --last-cutoff 2024-01-21 --compare
python -B -m unittest discover -s benchmarking/tests -v
```

测试数据为人工构造的 28 天销量，包含周内波动和逐周增长。替换为自己的 CSV 时，使用 `date,value` 表头、`YYYY-MM-DD` 日期和非负销量。每天需要一行，确认为零销量的日期填 0。

回测每天向前移动一次预测截止日，截止日当天的数据可用于预测。默认评估接下来的 7 天。用 `--method` 运行单个基线，或用 `--compare` 在相同日期上比较三个基线。

在上面的命令末尾加 `--by-horizon` 可同时查看提前 1 天、2 天直到指定天数的误差；也可与 `--method` 一起使用。每个 `by_horizon` 条目按 `lead_days` 区分，`predictions` 是该提前天数的预测次数。某一提前天数的实测销量全为零时，该条 WAPE 为 `null`，其绝对误差仍计入总体指标。因此不要把分项 WAPE 直接平均。

| 基线 | 预测方法 |
| --- | --- |
| `last`（默认） | 用截止日销量预测每一天 |
| `weekday` | 按顺序重复截止日往前七天的销量，包含截止日 |
| `mean7` | 用截止日往前七天销量的均值预测每一天，包含截止日 |

用 `--method weekday-median3` 可单独测试一个可选基线：取最近三周中与目标同星期几的销量中位数，至少需要连续 21 天历史。示例数据可用 `--first-cutoff 2024-01-21 --last-cutoff 2024-01-21`。默认方法和 `--compare` 的三项均不变。

每个截止日和预测天数的组合计入一次。MAE 是平均绝对误差，单位与原始销量一致。WAPE 是绝对误差之和除以实测销量之和，实测销量合计为 0 时输出 `null`。
