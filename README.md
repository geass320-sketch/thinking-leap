# 思维跃迁 · Thinking Leap

**识其本，越其繁。设定正确的目标远比庞大的算力重要。**

面向现有 AI Agent 的轻量认知协议：锁定成果和验收，重审假设，按决策缺口研究，压缩冗余上下文，再寻找更短的可信路径。简单任务直接做。

**当前版本：v0.4.0-beta.1（Python 包版本 `0.4.0b1`）。** 适合人工监督下的实际试用。离线规则已验证，真实生产任务的效果仍待对照；详见[验证记录](docs/validation/README.md)。

## 本次吸收

| 核心动作 | 新行为 |
| --- | --- |
| 目标重构 | 保留用户原话、交付、硬约束、验收和强制方法；已有授权继续有效 |
| 假设检查 | 重复失败、目标冲突、成本异常触发一次重审，区分事实、推断与未知 |
| 深度研究 | 去重问题，记录来源与冲突；默认总步骤 8、每问题 3、并行建议上限 2，最多一轮关键补查 |
| 上下文压缩 | 保护约束、证据与出处，只去重或筛选明确可删背景；保留原文和恢复索引 |
| 路径选择 | 最多两个不同候选，说明旧/新工作单位、条件、反例、最小试验和回退 |
| 结果验证 | 按原验收检查结果，比较总时间、费用和人工投入；经验卡保持证据等级 |

这些规则统一进入 `thinking-leap` Skill 和 `think` 入口，无新增常驻 Agent。内部 Python 文件便于测试，研究、压缩都服务于同一个决策。

## Windows 快速使用

要求 Python 3.10+。进入仓库目录后执行，无需先安装第三方依赖：

```powershell
python -m thinking_leap --version
python -m thinking_leap think examples/workflows/simple-task.json
python -m thinking_leap think examples/workflows/director-review.json
python -m unittest discover -s tests -v
```

两个示例分别返回 `use_baseline` 与 `bounded_research`。它们是合成案例，工具只预检输入记录，不运行模型、搜索、Blender 或 AE。

### 在 Agent 中使用

入口为 [SKILL.md](.agents/skills/thinking-leap/SKILL.md)。核心指令保持精简，具体规则位于同目录的 `references/`，按需读取。复制完整 Skill 目录可保留这些规则；Python 工具仍需单独保留本仓库。

```text
使用 $thinking-leap 审视当前任务。保留我的交付成果、硬约束和验收，
检查真正影响选择的假设，优先复用成熟能力；找到可信捷径就小样验证，
没有优势就按常规路径完成。在已有授权范围内继续，不重复索要同一批准。
```

无需为普通工作强制生成 JSON 或研究长文。需要可复现检查时再使用 CLI。

## Token 计量

中文优先用于表达。是否省 Token，要用明确编码器实测。

```powershell
python -m pip install -e ".[tokens]"
python -m thinking_leap context examples/context/director-brief.json --encoding o200k_base --allow-tokenizer-download
```

`--allow-tokenizer-download` 明确允许加载或下载公开编码词表，不调用模型。默认只使用本进程已预载的编码器；不可用时返回 `unmeasured`，保留原文。`o200k_base` 是示例编码，不能自动代表当前使用的模型。

候选必须更省 Token 且保留声明的保护项，才成为 `candidate_for_review`。仍需核对任务语义；实际上下文仅传 `selected_text`，原文归档及索引留在提示外。

本次本地样例测得：重复背景去除后，`o200k_base` 从 180 降至 150 Token；核心 Skill 从 v0.3 的 915 降至 660 Token。以上仅覆盖指定文本，未计按需参考、聊天封装、模型输出或返工，不能外推总费用。完整记录见 [token-measurements.json](docs/validation/token-measurements.json)。

## 兼容与目录

原有 `reframe`、`match`、`validate-card`、`compare` 命令保留。新增 `think` 统一入口，`research`、`context` 供局部检查。

| 位置 | 用途 |
| --- | --- |
| `.agents/skills/thinking-leap/` | 可独立使用的技能与按需规则 |
| `thinking_leap/` | 默认离线、标准库优先的预检代码 |
| `examples/`、`templates/` | 模拟输入与记录模板 |
| `memory/cards/` | 明确标为假设的结构性经验卡 |
| `tests/` | 目标边界、预算、压缩与旧版本回归 |
| `docs/validation/` | 本次验证范围与实际计量记录 |

## 能力与成熟度边界

- 创意、证据内容、块分类、使用次数和批准引用均由人或宿主 Agent 提供。代码不认证这些声明。
- 预算是离线快照预检；宿主必须维护真实账本，不能重新建计划来重置预算。
- 标签匹配保留原实现，未实现自然语言同构发现或自动能力图谱。
- 没有部署 LLMLingua、ACON 或 Selective Context 模型；未宣称继承论文效果。
- 尚无真实影片生产对照结果。当前定位为可试用测试版，不作为无人值守生产保证。

来源与许可证核查见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。原项目尚未选定开源许可证，本版保持该状态。公开可见与开放复制、修改、分发许可需要区分。

发布与回退见 [PUBLISHING.md](PUBLISHING.md)，变更见 [RELEASE_NOTES.md](RELEASE_NOTES.md)。原有 Logo 参考资产保留，未设置为发布标识。
