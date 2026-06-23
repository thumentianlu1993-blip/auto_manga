## 上下文

该 change 依赖故事规划和资产/工作流管理。输入是一个已有项目、分镜格画面描述、角色/LoRA 绑定、模型预设和有效 txt2img workflow 映射。

## 目标与非目标

**目标：**

- 将自然语言画面描述编译为 NoobAI-XL 风格提示词。
- 提交 ComfyUI txt2img 生成任务。
- 保存候选图、随机种子、提示词快照、workflow 和任务状态。
- 支持用户选择和替换当前候选图。

**非目标：**

- 不实现局部重绘。
- 不实现区域 LoRA UI。
- 不实现页面合成。

## 技术决策

- 后端维护生成任务状态，至少包括 pending、queued、running、succeeded、failed。
- 请求数量 `count` 限制为 1-8，默认 4，避免普通用户一次塞爆本地 ComfyUI 队列。
- 候选图保存 prompt 快照，保证之后可追踪生成来源。快照包含 `visual_brief`、`positive_prompt`、`negative_prompt`、`model_preset_id`、角色触发词、画风触发词、LoRA 绑定、尺寸和 seed。
- 候选图保存到 `projects/<project_id>/panels/<panel_id>/candidates/`，记录 `image_path` 和可选 `thumbnail_path`。
- ComfyUI 流程为 submit `/prompt` -> poll `/history/{prompt_id}` -> collect output images -> copy/save local asset -> create candidates。
- workflow 注入使用 asset-workflow-management 已定义的 `WorkflowMapping`，把 `positive_prompt`、`negative_prompt`、`seed`、`width`、`height` 写入 API JSON 的指定节点 input。
- 生成失败不清空已有候选图或选中状态；生成成功时追加候选图，不自动替换已有选中图。如果 panel 尚无选中候选，则自动选择本次第一张成功候选图。
- 前端以分镜格为单位展示候选图网格，不要求一次生成整页。

## 风险与取舍

- 风险：ComfyUI 任务耗时长。缓解：实现状态轮询，并保留失败信息。
- 风险：提示词编译质量不稳定。缓解：保留可编辑自然语言描述和编译快照，并加 fixture 测试。
- 风险：本地服务重启导致任务状态丢失。缓解：保存任务记录、ComfyUI prompt_id 和候选图元数据，后续可扩展恢复逻辑。
