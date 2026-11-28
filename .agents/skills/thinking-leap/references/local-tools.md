# 按需使用离线工具

这份 Skill 可独立使用。只有确认当前工作目录含 `thinking_leap/` 与 `pyproject.toml` 时才运行下列命令；复制 Skill 到其他项目不会同时安装 Python 工具。无需为了普通任务建立 JSON。

要求 Python 3.10+。在仓库根目录执行：

```powershell
python -m thinking_leap think examples/workflows/director-review.json
python -m thinking_leap think examples/workflows/simple-task.json
python -m thinking_leap reframe examples/reframing/shot-style-granularity.json
python -m thinking_leap research examples/research/bounded-research.json
python -m thinking_leap context examples/context/director-brief.json
python -m thinking_leap match examples/tasks/blender-consistency.json
python -m thinking_leap compare examples/experiments/synthetic-pair.json
python -m unittest discover -s tests -v
```

`think` 是统一入口：目标预检 → 升维触发与假设检查 → 按缺口研究 → 保护上下文 → 给出下一步。其余命令用于局部检查。所有记录默认由调用方提供，工具不验证现实中的批准、来源内容或项目结果。

默认零第三方运行依赖，不联网。可选 Token 计量：

```powershell
python -m pip install -e ".[tokens]"
python -m thinking_leap context examples/context/director-brief.json --encoding o200k_base --allow-tokenizer-download
```

最后一个选项明确允许读取或下载编码词表；没有模型调用。`o200k_base` 是指定的示例编码，不代表所有 Codex、Gemini 或其他模型。未提供下载选项时仅使用本进程已经预载的编码器，否则返回未计量。

JSON 结果的 `source_archive` 和 `source_index` 用于外部归档；后续提示仅取 `selected_text`。恢复函数：`thinking_leap.context.restore_context(result, block_id=None)`。
