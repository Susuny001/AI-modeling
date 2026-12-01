# CONTINUOUS_LEARNING_ENGINE

持续学习引擎保存的是实验室的外部研究记忆，不训练或微调基础模型权重。

## 新题如何自动进入

通过 `modeling-lab new ...` 新建实验时，系统立即分配 `PROBLEM_NNN`，并记录原题哈希、盲测状态、训练模式和实验路径。`run` / `resume` 也会补登记旧实验，重复恢复不会重复建题。

十阶段全部完成后，系统自动生成：

- `CASE_ARCHIVE/PROBLEM_NNN.md`：可恢复案例索引；
- `POSTMORTEMS/PROBLEM_NNN.md`：十个固定复盘问题的证据化回答；
- `TRAINING_PROBLEMS/PROBLEM_NNN/resource_usage.json`：耗时、阶段、历史失败和模型调用账单；
- `EVOLUTION_LOG/events.jsonl`：追加式进化事件。

执行异常时，错误进入 `FAILURE_ARCHIVE`，最终成功也不会抹掉失败历史。

## 四层知识状态

1. **原始研究记录**：`EXPERIMENTS` 与 `TRAINING_PROBLEMS`，只说明实际做过什么。
2. **失败经验**：`FAILURE_ARCHIVE`，根因未确认前不得写成确定结论。
3. **待验证提案**：`IMPROVEMENT_PROPOSALS`，必须有问题、证据、适用/不适用范围、验证方案和回归标签。
4. **已验证知识**：验证报告全部通过后，才可晋升到 `KNOWLEDGE/VALIDATED_UPDATES` 并参与方法检索。

晋升不覆盖旧卡；每次升级记录哈希。`learn-rollback` 只停用对应知识，保留完整历史，便于追查与再次验证。

## 资源节约

- 同一实验重复恢复复用哈希未变的阶段，不让九类角色重复完整求解。
- `mode=full` 用于重点题；专项训练可只运行相关能力，后续会扩展更细的 focused 命令。
- 修改后按提案的 `regression_tags` 选择历史测试，不盲目重跑全部真题。
- 内置求解器记录本地 CPU 时间；通用模型调用量未知时写 `null`，不编造 token 数。

## 保留题纪律

`learn-holdout` 锁定原题及附件哈希。保留题不得用于规则修改、提案验证或针对性调参；只有系统版本稳定后才可运行，成绩不能包装成未受污染的独立测试。

当前保留题为 2020C。其题目内容尚未用于建模或系统修改。

## 国赛题的事后优秀论文研究

国赛求解器完成十阶段后，训练档案自动写入 `award_research=PENDING`。盲测题必须先执行 `unlock-comparison` 封存初稿、结果、推导和审查，然后才能检索公开论文。

1. 主动检索全国一等奖、二等奖和其他高质量公开论文。
2. 用组委会最终名单核实年份、学校、队员和奖项；校方或正式出版物用于交叉核对。文档标题自称“一等奖”不算证明。
3. 分开记录 `award_status` 和 `fulltext_status`：身份与奖项已核实但正文未获得、正文已读但奖项未核实、只有书目信息，必须明确区分。
4. 对照问题拆解、模型选择及创新、数学推导、算法与计算、实验设计、结果分析、论文结构和表达七个维度。
5. 指标定义、分子分母、数据或离散口径不同，不得直接排名。
6. 用 `modeling-lab learn-award RUN_ID STUDY.json` 登记。报告、证据状态和哈希保存到 `AWARD_RESEARCH/PROBLEM_NNN`；每次更新递增版本，不覆盖历史。

登记结果可以是 `COMPLETED_WITH_GAPS`。找不到可靠获奖论文或无法核实奖项时必须明说，不得虚构；事后经验仍须经过提案和验证，不能直接进入全局知识库。
