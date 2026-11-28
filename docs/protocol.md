# 认知协议：只做有价值的跃迁

## v0.4 统一入口

在原目标契约内执行：锁定目标 → 必要时重审假设 → 按缺口研究 → 保护上下文 → 比较至多两个路径 → 原标准验收。

深度研究和压缩属于同一认知流程，不要求每项任务都进入全部阶段。默认总研究工具步骤 8、每问题 3、临时并行上限 2、最多一次关键补查。示例：`python -m thinking_leap think examples/workflows/director-review.json`。

实际规则集中于可携带的 [目标规则](../.agents/skills/thinking-leap/references/decision.md)、[研究规则](../.agents/skills/thinking-leap/references/research.md) 和[压缩规则](../.agents/skills/thinking-leap/references/context.md)。避免在多处复制后产生冲突。CLI 是记录预检工具，宿主负责真实研究、工具调用、账本与验收。

## 目标与方法先分开

新版本先按 `docs/goal-reframing.md` 建立 Goal Contract：保留用户原话，锁定成果、硬约束、验收条件，并确认方法是建议还是强制。可以质疑分工和实现路径，若新方案改变了原目标必须先征得用户批准。离线候选预检命令为 `python -m thinking_leap reframe <case.json>`。

## 输入

- 最终目标、不可放松的约束、成功判据
- 当前工具/模型权限、已有材料、已确认条件
- 传统可靠方案（Baseline）

## 判断（轻量，一次即可）

**反拆分**：当前任务按什么单位拆分？是否存在共同的不变量，使任务能换成更高层级的操作？

**跨域映射**：其他领域是否存在同型问题？列出共同结构、不同结构和不能直接迁移的部分。

**复用与代价**：已有工具/Skill 是否更可靠？探索捷径、执行和验证的额外费用是否值得？

**不值得就停止探索**：不为得到“L3”而推迟交付。不要让多个 Agent 反复争论缺乏外部依据的方案。

## 路由与验收

本仓库的 `match` 工具只通过预先明确填写的 `pattern_tags` 匹配卡片。它**不自动蒸馏自然语言任务**，也**不证明跨域迁移可行**。

`documented_domains` 表示卡片作者记录过此类应用，并非自动验证。`candidate_domains` 表示待测试的新领域。`observed_conditions` 的 `null` 表示未知，绝不能当作 `true`。

当候选条件不满足时，使用 Baseline；条件尚未确认时，先做最小前提测试。涉及授权边界的操作先核对现有会话授权；已覆盖的动作继续执行，范围变化或权限缺失才请求新的决定。

## 与通用 Agent 的分层

- `AGENTS.md`：此仓库自己的开发规范，不应强迫所有 Agent 运行本协议。
- `SKILL.md`：供不同 Agent 按需加载的认知协议。
- `LeapCard`：可移植的结构性洞见候选。
- `Evaluation`：衡量净收益的观测工具。
- **可选专业 Agent**：承担任务执行，但不充当抽象的常驻协调层。
