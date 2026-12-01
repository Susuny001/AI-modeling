# AI数学建模实验室中文使用手册

## 1. 这套实验室能做什么

它把一道建模题拆成十个阶段：读题、分析、检索本地方法、提出候选、数学推导、实际求解、验证、改进、独立审查、生成论文初稿。每个阶段都保存文件和指纹；中断后可以恢复，失败后不会假装成功。

当前可直接运行：

- 离线回归演示 `demo`：只用于检查流程，不会把你的任意题目真的解出来。
- 已注册专项求解器 `2009A`、`2020A`、`2021B`：使用各自官方题目和附件计算。
- 通用大模型 `generic`：代码入口存在，但未配置、未做真实端到端验收，暂不作为主流程。

三题论文都是可追溯初稿，不是经评委确认的获奖论文，也尚未完成投稿级PDF排版。

## 2. 第一次打开

需要 Python 3.11 或更新版本。以下命令从仓库根目录开始。

**Windows PowerShell**

```powershell
cd AI-Modeling-Lab-Kimi-K3.1Pro
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m modeling_lab.cli doctor
```

若已安装其他受支持的 Python 版本，将 `py -3.12` 换成本机对应的命令。Windows 建议使用较短的仓库路径，以免超过旧式路径长度限制。

**Linux 和 macOS**

```sh
cd AI-Modeling-Lab-Kimi-K3.1Pro
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m modeling_lab.cli doctor
```

安装后，`doctor` 应显示“完整性错误：0”。项目依赖包括读取 2009A 附件所需的 `xlrd`。

## 3. 最常用的命令

以下示例从实验室目录运行。Linux 和 macOS 将命令中的 `.\.venv\Scripts\python.exe` 换成 `.venv/bin/python`。

查看所有实验：

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli status
```

查看一道实验：

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli status cumcm2021b-blind
```

继续中断的实验：

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli resume 实验编号
```

检索方法卡：

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli methods "传热 优化"
.\.venv\Scripts\python.exe -m modeling_lab.cli methods "回归 交叉验证"
```

运行全部测试：

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

测试套件会在临时目录复跑 2009A、2020A 和 2021B，并验证盲测封存及保留题文件指纹。每次推送也会触发同一套回归。[GitHub Actions 运行记录](https://github.com/Susuny001/AI-modeling/actions/workflows/regression.yml)

## 4. 新建和运行实验

先把题面保存为UTF-8编码的Markdown，例如`my_problem.md`。

### 只检查流水线

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli new my-demo ".\my_problem.md" --solver demo
.\.venv\Scripts\python.exe -m modeling_lab.cli run my-demo
```

这里仍使用内置的确定性回归数据，不是根据`my_problem.md`自动建模。

### 重跑已注册国赛题

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli new my-2020a ".\BENCHMARKS\CUMCM2020A\problem_official.md" --solver 2020A
.\.venv\Scripts\python.exe -m modeling_lab.cli run my-2020a
```

专项求解会实际计算，可能耗时较长。新实验编号不要与已有编号重复。未填 `--solver` 的实验会保存为待选择状态。运行时请指定求解器，例如 `run my-2020a --solver 2020A`。离线回归用 `--solver demo` 启动。

## 5. 中断、重算与恢复

正常中断后直接执行：

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli resume 实验编号
```

系统会跳过指纹未变的已完成阶段。若已完成文件被改动，该阶段及后续结论会失效并重算。

使用 `--solver` 选择或更换求解器后，后续续作用 `run_state.json` 中保存的选择。更换求解器或直接修改该求解器源码会重新执行题目分析及后续阶段。

验证检查出现 `FAIL` 时，流程会停在验证阶段并保留 `validation.json` 中的检查详情。修复后可用 `resume` 从该阶段继续。

需要从指定阶段主动重算时：

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli reopen 实验编号 validation
.\.venv\Scripts\python.exe -m modeling_lab.cli resume 实验编号
```

十个阶段名依次为：`intake`、`analysis`、`research`、`candidates`、`derivation`、`solve`、`validation`、`improvement`、`review`、`paper`。

`status`显示“下一阶段 paper；已完成10/10”表示最后阶段叫paper，不是还差一步。

## 6. 盲测和公开优秀论文研究

正确顺序是：独立求解和初稿 → 十阶段与审查完成 → 封存 → 才能查公开答案或优秀论文。

新建盲测时加`--blind`：

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli new my-blind ".\my_problem.md" --solver 2021B --blind
.\.venv\Scripts\python.exe -m modeling_lab.cli run my-blind
.\.venv\Scripts\python.exe -m modeling_lab.cli unlock-comparison my-blind
```

封存后，`result.json`、`paper.md`、`review.json`、`derivation.md`及存在的独立复核文件不能再修改。指纹变化会阻断恢复。事后改进必须另建实验或研究文件。

公开论文研究必须记录：真实URL、来源类型、获奖年份、奖项证据、正文读取范围和未解决缺口。官方展示编号不是获奖证书编号；无法核实国一或国二时，状态应为`COMPLETED_WITH_GAPS`，不能补猜。

三题七维对照位于：

- `RESEARCH/AWARD_PAPERS/CUMCM2009A/COMPARISON_REPORT.md`
- `RESEARCH/AWARD_PAPERS/CUMCM2020A/COMPARISON_REPORT.md`
- `RESEARCH/AWARD_PAPERS/CUMCM2021B/COMPARISON_REPORT.md`

## 7. 持续学习引擎怎么用

查看状态：

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli learn-status
```

知识分四层：原始记录、失败档案、待验证提案、已验证知识。一次成功或一次失败都不能直接变成通用规则。

登记提案：

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli learn-proposal ".\提案.json"
```

提案需写清问题、证据、适用范围、不适用条件和验证计划。系统会分配`EVOLVE_xxx`编号。

实际运行测试后，用真实报告验证：

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli learn-validate EVOLVE_003 ".\验证报告.json"
```

验证通过后，提交包含适用条件、公式、数据要求、验证、错误和案例的完整知识卡：

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli learn-promote EVOLVE_003 ".\知识卡.md"
```

需要停用时回滚，不删除历史：

```powershell
.\.venv\Scripts\python.exe -m modeling_lab.cli learn-rollback EVOLVE_003 "写明回滚原因"
```

2020C是`HOLDOUT_001`，不得用于调参、改规则或知识晋升验证。当前只锁定，尚未做最终迁移验收。

## 8. 文件夹里有什么

| 位置 | 用途 |
|---|---|
| `CORE/modeling_lab/` | 流水线、求解器、审查、论文、学习和命令入口 |
| `AGENTS.md` | 九类角色的输入、输出和否决规则 |
| `KNOWLEDGE/METHOD_CARDS/` | 21张基础方法卡 |
| `KNOWLEDGE/VALIDATED_UPDATES/` | 3张已验证升级卡及历史 |
| `BENCHMARKS/` | 官方题面、附件与来源记录 |
| `EXPERIMENTS/` | 每题实际结果、论文、验证、审查、状态和封存 |
| `RESEARCH/AWARD_PAPERS/` | 公开论文证据、阅读笔记和七维对照 |
| `RESEARCH/EXISTING_TOOLS/OPEN_SOURCE_ADOPTION.md` | 开源工具来源、许可证和采用矩阵 |
| `CONTINUOUS_LEARNING_ENGINE/` | 训练索引、失败档案、复盘、提案、验证、回滚和保留题 |
| `tests/` | 单元、阶段、故障注入和真实锚点测试 |
| `CAPABILITY_REPORT.md` | 已证明能力、数值结果与未证明边界 |

第三方仓库源码只作本地调研，默认不进入主项目Git；本实验室核心不依赖它们运行。

## 9. 结果应该怎么看

- `PASS`：已编码检查通过，不等于数学语义永远正确。
- `FAIL`：阻断，不应生成肯定结论。
- `WARN`：有警告，需要人工判断。
- `INCONCLUSIVE`：证据不足。
- `CONDITIONAL`：结论只在对应题设、模型、数据和方法范围内成立。

先看`result.json`中的数值和证据路径，再看验证、独立复核、审查，最后看论文。不要只看摘要。启发式算法的最佳已搜索解不等于全局最优；模型推荐不等于实测最优；锚点偏差不等于置信区间。

## 10. 常见问题

**提示缺少大模型配置**：离线演示和三个专项求解器不需要大模型。`generic`才需要`MODELING_LAB_API_BASE`和`MODELING_LAB_MODEL`，需要认证时再设`MODELING_LAB_API_KEY`。该路径尚未验收，不要为运行现有三题专门购买API。

**提示实验已存在**：换一个新编号，或用`resume`继续旧实验。不要手动删除历史失败。

**提示盲测封存文件已改变**：不要试图绕过。恢复原文件，或另建事后改进实验。

**中文字体或图中文字异常**：数值CSV和JSON仍是主证据；检查本机中文字体。当前没有自动证明所有Windows字体环境都一致。

**旧 XLS 读取警告**。Pandas 3.1 仍支持实验室使用的 `xlrd` 引擎。升级 Pandas 后请查看 2009A 回归结果。

**想判断是否达到国奖水平**：当前不能。需要外部专家或正式竞赛评审，系统自审不能替代。

## 11. 推荐阅读顺序

1. `CAPABILITY_REPORT.md`：先看能做什么和不能做什么。
2. `PROJECT_STATE.md`、`NEXT_ACTIONS.md`：了解当前状态和后续工作。
3. 三题`EXPERIMENTS/.../paper.md`：读独立初稿。
4. 三题`COMPARISON_REPORT.md`：读公开论文七维对照和缺口。
5. `RESEARCH/EXISTING_TOOLS/OPEN_SOURCE_ADOPTION.md`：看第三方工具为何暂未整库接入。
6. `CONTINUOUS_LEARNING_ENGINE/LEARNING_STATE.md`：看经验如何验证、启用和回滚。
