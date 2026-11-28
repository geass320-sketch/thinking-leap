# 思维跃迁 · Thinking Leap

**识其本，越其繁。**

> 设定正确的目标远比庞大的算力重要。

`thinking-leap` 是一个面向 AI Agent 的通用认知协议与可运行的离线研究仓库。它让 Agent 在大量执行之前，先澄清成果、区分目标与方法、寻找问题结构的关键连接，再选取最短且可验证的执行路径。

关键规则：**Agent 可以主动质疑任务分解与实现方法；不能未经授权替换用户目标、硬约束或验收标准。**

项目追求减少重复探索、无意义 Agent 对话和冗余执行。它不会强制任何任务进入多 Agent 循环。简单任务直接做，找不到可信捷径就用可靠的常规方案。

## v0.3.0：Goal Reframing

版本新增 **目标洞察与问题重构**：

- **Goal Contract（目标契约）**：记录用户原话、真正成果、方法是否强制、硬约束、验收条件。
- **Reframing Candidates（重构候选）**：说明如何更换方法或工作粒度，或作为单独的新目标建议。
- **Preflight（约束预检）**：纯 Python CLI 检查候选中的已知冲突、未验证前提及需要人工确认的决策。
- **Guardrails（边界）**：原目标保持锁定；工具永远不会因为输入了 `approval_ref` 就认定审批真实发生。

### 直接体验（Windows PowerShell）

要求 Python 3.10+，无需第三方运行依赖。解压或克隆仓库，在仓库根目录执行：

```powershell
python -m thinking_leap reframe examples/reframing/shot-style-granularity.json
python -m thinking_leap reframe examples/reframing/goal-change-needs-approval.json
python -m thinking_leap reframe examples/reframing/mandatory-method.json
python -m thinking_leap reframe examples/reframing/unknown-precondition.json
python -m thinking_leap reframe examples/reframing/direct-task.json
python -m unittest discover -s tests -v
```

预期状态分别为：`eligible_for_manual_pilot`、`human_decision_required`、`reject_use_baseline`、`verify_before_pilot`，最后一个简单任务则直接 `use_baseline`。

也保留 v0.2 的已有工具：

```powershell
python -m thinking_leap validate-card memory/cards/LC-001-shared-control.json
python -m thinking_leap match examples/tasks/blender-consistency.json
python -m thinking_leap match examples/tasks/ae-transfer.json
python -m thinking_leap compare examples/experiments/synthetic-pair.json
```

## 让 Codex 使用

仓库内置 `.agents/skills/thinking-leap/SKILL.md`，符合 Codex 的本地 Skill 目录约定。在 Codex 中打开仓库，可通过 `$thinking-leap` 明确调用。

你也可以将 `thinking-leap` Skill 目录复制到 `~/.agents/skills/`（Windows 环境为 `%USERPROFILE%\.agents\skills\`）供其他项目复用。参见 [官方 Skills 文档](https://learn.chatgpt.com/docs/build-skills)。

可以直接给 Agent 这段任务：

> 使用 `$thinking-leap` 审视当前任务。先锁定我真正要求的交付成果、硬约束和验收条件。你可以质疑任务拆分和实现方法，优先寻找能改变工作粒度的共同变量。只有发现可信的捷径才尝试，目标变化必须单独征得我同意。请在已有权限内完成实际工作和验证，找不到捷径就执行常规方法。

## 项目结构

```text
thinking-leap/
├── .agents/skills/thinking-leap/SKILL.md    # 通用认知 Skill
├── AGENTS.md                                # 当前仓库开发规范
├── README.md
├── PUBLISHING.md                           # 公开发布指南
├── docs/
│   ├── goal-reframing.md                    # 目标洞察与边界
│   ├── principles.md
│   ├── protocol.md
│   ├── evaluation.md
│   └── research.md
├── thinking_leap/
│   ├── reframing.py                         # 目标与候选方案预检
│   ├── core.py                              # LeapCard 和结构匹配
│   ├── evaluation.py                        # 基准和跃迁对照
│   └── __main__.py                          # 离线 CLI
├── templates/
│   └── goal-reframe.json                    # 目标重构模板
├── examples/reframing/                     # 真实工作问题的合成案例
├── memory/cards/                           # 经明确标记的经验卡
├── tests/
└── .github/workflows/tests.yml
```

## 三个核心概念

| 概念 | 目的 | 当前实现 |
| --- | --- | --- |
| **Goal Reframing** | 区分目标、方法与分解，避免努力用错方向 | Agent 协议 + JSON 预检 |
| **LeapCard** | 保存经结构化描述的可迁移认知连接 | 标签匹配与前提提示 |
| **Evaluation** | 比较真正的收益，不靠模型自评 | 可比性检查与指标计算 |

## 当前能力边界

- CLI 不调用 LLM、不联网、不修改项目文件或外部账号、不运行 Blender/AE/PPT。
- 新路径的创意、目标抽象和 `preserves` 标记由人或 Agent 提出，代码**无法自动核实其真假**。
- 所有示例都是教学性模拟，不能当作真实省时百分比或真实商业效果。
- `eligible_for_manual_pilot` 只表示结构性预检没有发现阻塞，并非真实项目已经合格。
- 保留原有 `match` 精确标签匹配，不宣称已实现语义嵌入或自动发现跨域同构。
- **不自动更改用户目标、生产 Skill 或正式工程；不自动公开发布。**

## Logo 资源

用户提供的视觉标志以 `assets/logo-reference.png` 保存为参考。它与已知 AI 品牌标志具有较高相似度，公开用作正式标识前建议完成品牌区分度与使用权核查。

## 研究路线

- v0.1：底层思维协议与候选结构。
- v0.2：LeapCard、标签匹配与评估基准。
- **v0.3：Goal Reframing、方法约束和权限边界。**
- 下一步：在多个真实领域开展配对实验，判断是否真正提升一次验收通过率和净时间成本。

当前仓库没有选择开源 License。公开可见不意味着任何人自动获得复制、修改、再分发的许可。正式开源前请单独决定授权类型。

发布步骤请看 [PUBLISHING.md](PUBLISHING.md)。
