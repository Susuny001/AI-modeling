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

用 `--method weekday-median3` 可单独测试一个可选基线：取最近三周中与目标同星期几的销量中位数，至少需要连续 21 天历史。示例数据可用 `--first-cutoff 2024-01-21 --last-cutoff 2024-01-21`。默认方法和 `--compare` 的三项均不变。要在相同日期上一并比较所有方法，用 `--all-methods`。最早的截止日必须满足所有方法的历史长度要求（目前为 21 天）；不会跳过历史不足的方法。`--by-horizon` 同样适用。

```sh
python -B -m benchmarking.backtest benchmarking/fixtures/daily_sales.csv \
  --first-cutoff 2024-01-21 --last-cutoff 2024-01-21 --all-methods
```

每个截止日和预测天数的组合计入一次。MAE 是平均绝对误差，单位与原始销量一致。WAPE 是绝对误差之和除以实测销量之和，实测销量合计为 0 时输出 `null`。

## 复现公开日消费指数对照

数据来自 Opportunity Insights Economic Tracker，底层数据由 Affinity Solutions 提供。下载[固定版本的美国全国日消费 CSV](https://raw.githubusercontent.com/OpportunityInsights/EconomicTracker/78c8e78563e3983de796370b05a20fc0b3a74c44/data/Affinity%20Daily%20Total%20Spending%20-%20National.csv)，保存到仓库外。把下面的 `/path/to/national.csv` 改成实际路径，从仓库根目录运行。实验不把数据提交到仓库，也不要求 CI 下载数据。

```sh
src=/path/to/national.csv
out=$(mktemp)
python -B - "$src" "$out" <<'PY'
import csv
import hashlib
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

p = Path(sys.argv[1])
expected = '295e9e6d9712829d16ac4e0c2826d6f57007216a98d26b3083177286b489986c'
if hashlib.sha256(p.read_bytes()).hexdigest() != expected:
    raise SystemExit('CSV SHA-256 does not match the pinned source.')
with p.open(newline='') as src, open(sys.argv[2], 'w', newline='') as out:
    writer = csv.writer(out)
    writer.writerow(['date', 'value'])
    for row in csv.DictReader(src):
        day = date(int(row['year']), int(row['month']), int(row['day']))
        if date(2021, 12, 1) <= day <= date(2022, 6, 5):
            writer.writerow([day, (1 + Decimal(row['daily_spend_19_all'])) * 100])
PY
for method in weekday weekday-median3; do
  python -B -m benchmarking.backtest "$out" \
    --first-cutoff 2022-01-01 --last-cutoff 2022-05-29 --horizon 7 --method "$method"
done
rm -f "$out"
```

| 方法 | 预测次数 | MAE（指数点） | WAPE |
| --- | ---: | ---: | ---: |
| `weekday` | 1,043 | 9.75353 | 6.09091% |
| `weekday-median3` | 1,043 | 8.76654 | 5.47455% |

这里用的是全国日消费指数，不是单店销量。按预测截止日分月，三周中位数在 1、2 月误差更高，3–5 月较低，因此保留为可选方法。CLI 输出的 WAPE 是比例，表内换算成百分数。
