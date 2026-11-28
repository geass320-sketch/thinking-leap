# 相关研究与可借鉴机制

## v0.4 已落地的来源

DemoLab 的有界研究纪律、LLMLingua/ACON/Selective Context 的保护与压缩原则、tiktoken 的明确编码计量，以及 qwskill 的问题重审方向，已通过独立实现接入同一 Skill。核查版本、许可边界与未采用能力见 [来源说明](../THIRD_PARTY_NOTICES.md)。未部署上游模型，也没有继承论文中的性能数据。

以下为 v0.2/v0.3 已记录的研究线索，继续保留供后续按需查证。

本项目独立实现轻量协议，并未复制以下项目代码。若后续引入第三方依赖，应另行审阅版本、许可证和安全边界。

- **Buffer of Thoughts**: https://github.com/YangLing0818/buffer-of-thought-llm ；借鉴任务提炼与复用高层思维模板的思想。原论文的基准结论不能直接外推到设计生产。
- **SkillDAG**: https://github.com/Ericbai06/SkillDAG ；借鉴有类型关系、冲突提示及按证据建议编辑。V1 仅有可选、显式声明的关系标签，无大型 DAG 和 embedding。
- **HyperSkill**: https://github.com/rux001/HyperSkill ；超图用于保存多任务、多技能共现与组合上下文。V1 先不引入。
- **Dynamic Cheatsheet**: https://github.com/suzgunmirac/dynamic-cheatsheet ；借鉴轻量、可迁移的经验笔记。V1 使用 LeapCard JSON。
- **Live-Evo**: https://github.com/ag2ai/Live-Evo ；借鉴分离“经历”和“如何应用经历”，及基于对照结果筛选经验。V1 只做离线成对观测，不自动修改权重。

## 待研究的差异化能力

**主动重构问题粒度**：在“多个对象逐项修改”等表面任务下，发现可共享控制的原子结构。

**跨软件结构映射**：将一个已描述的结构映射到另一个软件，显式核验对象模型、约束和可用 API；不能把类比当作实现证明。

**可证伪的跃迁卡**：每种抽象都必须给出适用条件、反例、验收方法与回退路线。
