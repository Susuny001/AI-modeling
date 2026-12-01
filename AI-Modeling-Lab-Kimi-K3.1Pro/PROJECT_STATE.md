# 项目状态

更新时间：2026-12-01（Asia/Shanghai）

## 当前基线

独立仓库位于`AI-Modeling-Lab-Kimi-K3.1Pro/`，与Codex项目隔离。Python 3.13虚拟环境、中文命令行、九角色合同、21张基础方法卡、十阶段流水线和持续学习引擎均已建成。

本轮形成Git `main`首次基线提交；具体提交哈希以`git log -1`为准。第三方源码和虚拟环境不进入主仓库。

## 已完成并实测

- 离线回归演示与2009A、2020A、2021B三个专项求解器均完成10/10阶段。
- 三题均已有实际结果、验证、独立审查、论文初稿和盲测封印；公开论文研究没有回写封印。
- 三题七维公开论文对照和版本化研究登记完成，均为`COMPLETED_WITH_GAPS`，没有虚构国一、国二。
- 持续学习现有4道训练复盘、3项提案、3张启用知识卡；2020C作为`HOLDOUT_001`锁定，未用于改进。
- 开源工具采用矩阵完成：AgentLaboratory与URSA有本地源码证据，MathModelAgent仅网页/README证据；均未整库接入。
- 最终23项pytest通过；`doctor`显示24张方法卡、0个完整性错误。
- 三题15个封存文件及2020C四个原始文件的SHA256均匹配。

## 主要入口

- 中文总手册：`USER_GUIDE.md`
- 能力验收：`CAPABILITY_REPORT.md`
- 开源采用矩阵：`RESEARCH/EXISTING_TOOLS/OPEN_SOURCE_ADOPTION.md`
- 三题初稿：`EXPERIMENTS/cumcm2009a-blind/paper.md`、`EXPERIMENTS/cumcm2020a-blind/paper.md`、`EXPERIMENTS/cumcm2021b-blind/paper.md`
- 三题公开对照：`RESEARCH/AWARD_PAPERS/CUMCM2009A|CUMCM2020A|CUMCM2021B/COMPARISON_REPORT.md`

## 恢复入口

1. 先读`USER_GUIDE.md`、本文件、`NEXT_ACTIONS.md`和`KNOWN_ISSUES.md`。
2. 在项目根目录设置`$env:PYTHONPATH = "$pwd\CORE"`。
3. 用`.venv\Scripts\python.exe -m modeling_lab.cli doctor`检查环境。
4. 用`.venv\Scripts\python.exe -m modeling_lab.cli status`查看实验；从`run_state.json`首个未完成阶段恢复。
5. 不要改动已封存文件；事后改进另建实验或研究产物。

## 能力边界

通用大模型路径未配置和端到端验收；2020C尚未做最终迁移测试；三题不是外部专家评审的投稿级成稿。开源工具未做同题同预算对照，不能据此宣称本实验室更优。
