# 历史回归选择规则

每次核心流程、算法或知识升级前，提案必须给出 `regression_tags`。

| 修改范围 | 至少运行 | 目的 |
|---|---|---|
| 状态、恢复、证据路径 | `tests/test_state.py`、持续学习测试、一次已完成实验 resume | 不重复计算且不丢历史失败 |
| 方法卡检索或知识晋升 | `tests/test_knowledge.py`、升级卡完整性检查 | 保留中文检索并拒绝未验证知识 |
| 数值算法 | `tests/test_validation.py`、对应历史案例的关键数值核对 | 修复目标问题且不改变无关结果 |
| 审查或论文 | 结果审查测试、演示论文重生成与哈希核对 | 关键主张仍可追溯 |
| 专项赛题求解器 | 该题数值断言及一个不同类型案例 | 防止过拟合单题 |

验证报告采用 JSON：`proposal_id`、`passed`、`tests[{name,status,evidence}]`、`holdout_used`。`passed=true` 且所有测试为 `PASS` 才允许晋升；使用保留题的报告直接拒绝。

测试日志与报告放在 `VALIDATION/`。仅写“应该有效”不算验证。
