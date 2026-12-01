# 项目状态

更新时间为 2026-12-02（Asia/Shanghai）。

## 当前基线

实验室代码位于 `Susuny001/AI-modeling` 的 `AI-Modeling-Lab-Kimi-K3.1Pro/`。代码包含中文命令行、九角色合同、十阶段流水线和持续学习记录。云端使用干净的 Python 3.12 环境复验。

续作变更逐轮测试并推送到 `main`。每次推送都会触发两套回归测试。[运行记录](https://github.com/Susuny001/AI-modeling/actions/workflows/regression.yml)

## 已完成并实测

- 离线回归演示与2009A、2020A、2021B三个专项求解器均完成10/10阶段。
- 三题均已有实际结果、验证、独立审查、论文初稿和盲测封印；公开论文研究没有回写封印。
- 三题七维公开论文对照和版本化研究登记完成，均为`COMPLETED_WITH_GAPS`，没有虚构国一、国二。
- 持续学习现有4道训练复盘、3项提案、3张启用知识卡；2020C作为`HOLDOUT_001`锁定，未用于改进。
- 开源工具采用矩阵完成：AgentLaboratory与URSA有本地源码证据，MathModelAgent仅网页/README证据；均未整库接入。
- 云端实验室 43 项测试通过，仓库根目录的预测回测另有 9 项测试通过。`doctor` 检查了 24 张方法卡，完整性错误为 0。
- 回归套件从跟踪的原始题面和附件复跑 2009A、2020A、2021B 的十个阶段。三题 15 个封存文件及 2020C 四个原始文件的 SHA256 均匹配。

## 主要入口

- 中文总手册：`USER_GUIDE.md`
- 能力验收：`CAPABILITY_REPORT.md`
- 开源采用矩阵：`RESEARCH/EXISTING_TOOLS/OPEN_SOURCE_ADOPTION.md`
- 三题初稿：`EXPERIMENTS/cumcm2009a-blind/paper.md`、`EXPERIMENTS/cumcm2020a-blind/paper.md`、`EXPERIMENTS/cumcm2021b-blind/paper.md`
- 三题公开对照：`RESEARCH/AWARD_PAPERS/CUMCM2009A|CUMCM2020A|CUMCM2021B/COMPARISON_REPORT.md`

## 恢复入口

1. 先读`USER_GUIDE.md`、本文件、`NEXT_ACTIONS.md`和`KNOWN_ISSUES.md`。
2. 在实验室目录按中文手册安装依赖。
3. 用 `python -m modeling_lab.cli doctor` 检查环境。这里的 `python` 指虚拟环境中的解释器。
4. 用 `python -m modeling_lab.cli status` 查看实验，再从 `run_state.json` 记录的首个未完成阶段恢复。
5. 不要改动已封存文件；事后改进另建实验或研究产物。

## 能力边界

通用大模型路径未配置和端到端验收；2020C尚未做最终迁移测试；三题不是外部专家评审的投稿级成稿。开源工具未做同题同预算对照，不能据此宣称本实验室更优。
