# 开源数学建模与科研 Agent 调研、采用矩阵

核查日期：2026-12-01

## 结论

三个项目均有公开仓库证据，但本实验室没有整库接入其中任何一个。AgentLaboratory与URSA已取得可定位提交的本地源码并阅读关键文件；MathModelAgent只核实了公开仓库与README，历史源码下载仍无效。当前选择是保留本实验室可运行、证据可追溯的独立核心，只把第三方设计作为后续候选，不把“看过源码”写成“已经跑通”。

## 采用矩阵

| 项目 | 来源与本地证据 | 许可证证据 | 已核实能力 | 本次验证范围 | 采用决定 |
|---|---|---|---|---|---|
| MathModelAgent | https://github.com/jihe520/MathModelAgent ；公开仓库页与README已读取；本地没有有效源码快照 | README写明“个人免费使用，请勿商业用途”；LICENSE页面受自动访问限制，未独立读取全文 | README列出建模、编码、论文、多角色、知识库、人机协作、容错；当前主分支以Skills串联，含6阶段和验收Skill | 仅网页与README；未安装、未运行、未核实其实际论文质量和9步验收效果 | **仅作功能对照，暂不采用代码**；不以“获奖级”“直接提交”等宣传作为能力证据 |
| AgentLaboratory | https://github.com/SamuelSchmidgall/AgentLaboratory ；本地提交 `d9017d90e329112d2a80b7712f37ee9094d2cd27`，工作树无本地改动 | 本地LICENSE：MIT | 三阶段科研工作流；`LaboratoryWorkflow.perform_research`按阶段执行；`state_saves`保存检查点；README支持人工协作与中文设置 | 阅读README、LICENSE、requirements、agents与工作流关键代码；未安装整套旧依赖，未调用付费模型，未运行第三方端到端测试 | **参考分阶段、明确任务备注和可恢复设计；不引入运行依赖**；不加载不可信pickle检查点 |
| URSA | https://github.com/lanl/ursa ；本地提交 `07d11e33ad0fd2b6c212e04b83285593077a1fa8`，工作树无本地改动 | 本地LICENSE及pyproject：BSD-3-Clause | 规划—执行图、独立检查点命名空间、持久假设Markdown、生成—批评—反方视角的DeepReview；支持Python 3.11及以上 | 阅读README、LICENSE、pyproject、规划执行、持久化和DeepReview文档；未安装其LangChain等依赖，未运行第三方测试 | **参考状态边界、持久假设和对抗审查；当前不整库接入**；若采用须另做小型隔离验证 |

## 与本实验室的关系

本实验室已有十阶段流水线、九类角色合同、逐阶段状态文件、失败档案、独立数值复核和版本化知识晋升。第三方项目没有替代这些已实测能力，也没有被用于生成2009A、2020A或2021B的封存结果。

可借鉴但尚需验证的点：

- AgentLaboratory：把用户备注、可用资源和每阶段交付写得更明确；恢复点不能只保存“成功”，还要保留失败原因。
- URSA：规划与执行状态分开，跨轮次只传递受控摘要；把可修正假设保存成有历史的文件，而不是只留聊天上下文；对抗审查须保留每轮批评。
- MathModelAgent：功能覆盖值得对照，尤其是人机协作和分项验收；但其公开README本身把项目称为实验探索阶段，实际效果仍需独立基准测试。

## 不做整库接入的原因

1. 目标不同：通用科研Agent不自动等价于国赛题的盲测、原题附件哈希锁定、匿名论文奖项核验和知识晋升门禁。
2. 成本不同：AgentLaboratory依赖列表较长且固定旧版本；URSA包含多类模型、检索和界面依赖，直接并入会增加当前Windows环境的故障面。
3. 证据不足：没有在同一批国赛题、同一模型和同一资源预算下做第三方对照，不能声称接入会提高成绩。
4. 可恢复性不能只看“有保存”：本实验室还要求封存指纹、失败历史、知识版本与回滚记录。

## 下载失败证据

`RESEARCH/MathModelAgent-main.zip` 当前为11,704,720字节，SHA256为 `87f2df988090b5cc6171e4fe8a2aa184740dc71f38ac13308eb6784e5eb1c6a2`。Python `zipfile.is_zipfile` 返回 `False`，因此它不是有效ZIP，未被当作源码证据，也未解压或执行。

## 后续采用门槛

若未来要接入任一工具，应先在独立目录和独立环境运行其自带测试，再用不触碰2020C的公开小题做同预算对照；记录模型、费用、耗时、失败次数、数值正确性和人工修改量。只有真实对照优于当前流程，才登记改进提案；通过后也不能直接改写既有盲测封存结果。

## 证据文件

- `RESEARCH/EXISTING_TOOLS/AgentLaboratory/README.md`
- `RESEARCH/EXISTING_TOOLS/AgentLaboratory/ai_lab_repo.py`
- `RESEARCH/EXISTING_TOOLS/AgentLaboratory/agents.py`
- `RESEARCH/EXISTING_TOOLS/AgentLaboratory/LICENSE`
- `RESEARCH/EXISTING_TOOLS/ursa/README.md`
- `RESEARCH/EXISTING_TOOLS/ursa/pyproject.toml`
- `RESEARCH/EXISTING_TOOLS/ursa/docs/agents/planning-execution.md`
- `RESEARCH/EXISTING_TOOLS/ursa/docs/agents/deep-review.md`
- `RESEARCH/EXISTING_TOOLS/ursa/docs/persistence/checkpoints-and-sharing.md`
- MathModelAgent公开README：https://github.com/jihe520/MathModelAgent （2026-12-01访问）
