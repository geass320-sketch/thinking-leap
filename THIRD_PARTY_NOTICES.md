# 来源与独立实现说明

核查日期：2026-11-28。下列链接属于方法来源与可选依赖说明，不构成效果背书。本次没有复制这些仓库的技能全文、模型实现或训练资产。新增代码和中文规则独立编写。

| 来源 | 核查内容 | 本版采用 | 未采用 |
| --- | --- | --- | --- |
| [Google Gemini DemoLab](https://github.com/google-gemini/demolab/blob/main/skills/deep-research/SKILL.md) | Deep Research Skill，Apache-2.0；读取文件 blob `840a26b78cb9c270529560fe009b686b91e48b4c` | 问题分工、去重、预算、一手证据、一次关键补查、及时退出 | 默认英文长报告、固定大量研究分支 |
| [Microsoft LLMLingua](https://github.com/microsoft/LLMLingua) | [README](https://raw.githubusercontent.com/microsoft/LLMLingua/main/README.md) 与 MIT 许可证 | 区段预算及关键内容保护的思路 | 上游压缩模型、论文倍率与推理效果承诺 |
| [Microsoft ACON](https://github.com/microsoft/acon) | MIT；[论文](https://arxiv.org/abs/2510.00615) | 保留继续决策所需状态、区分历史与新观测、按失败样例修正规则 | 训练、蒸馏、基准运行和自动优化管线 |
| [Selective Context](https://github.com/liyucheng09/Selective_Context) | README 与 pyproject 声明 MIT；本次根目录未见独立 LICENSE | 删除重复和明确低任务价值背景的原则 | 自信息量模型及代码；以低自信息量判断约束可删 |
| [OpenAI tiktoken](https://github.com/openai/tiktoken) | MIT；公开编码器 API | 可选真实 Token 计量 | 未知模型编码推断、语义正确性判断 |
| [QianWenFlow/qwskill](https://github.com/QianWenFlow/qwskill) | [LICENSE](https://github.com/QianWenFlow/qwskill/blob/main/LICENSE)：CC BY-NC 4.0，blob `abd6fcf84f0eae6afcc6ddaad670737b20c5fdae` | 问题重审、假设检查、非诱导经验提取的通用方向，独立规则实现 | 上游技能文本、代码、模板及强制多 Agent 采访结构 |

本项目的总步骤 8、每问题 3、临时并行上限 2，以及成本异常触发，属于自身轻量设计选择，不能署名为上游原有参数或实验结论。

`tiktoken` 是可选安装依赖，原始许可证随其发布包提供；本仓库不分发其源码或词表。其他项目没有成为运行依赖。原项目未选择自身开源许可证，本版没有代替所有者授予新许可。

此前研究线索继续保留在 [docs/research.md](docs/research.md)，它们不代表当前实现能力或本版已复核的性能结论。
