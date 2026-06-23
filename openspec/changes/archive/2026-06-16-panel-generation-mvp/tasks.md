## 1. 提示词编译

- [x] 1.1 (ai-workflow) 实现 NoobAI-XL 提示词编译器。
- [x] 1.2 (ai-workflow) 定义并保存 PromptSnapshot，包含 visual_brief、positive/negative prompt、preset、角色触发词、画风触发词、LoRA 绑定、尺寸和 seed。
- [x] 1.3 (ai-workflow) 增加角色触发词、画风 LoRA、负面词、无 LoRA 分镜格和 workflow mapping 注入 fixture 测试。

## 2. 后端生成任务

- [x] 2.1 (backend) 实现 ComfyUI `/prompt` 提交、`/history/{prompt_id}` 轮询和输出图像收集逻辑。
- [x] 2.2 (backend) 实现生成任务状态记录，包含 pending、queued、running、succeeded、failed、succeeded_count、failed_count、candidate_ids 和失败原因。
- [x] 2.3 (backend) 实现候选图模型、落盘目录 `projects/<project_id>/panels/<panel_id>/candidates/` 和元数据持久化。
- [x] 2.4 (backend) 实现分镜格候选图列表、任务状态查询和候选图选择接口。
- [x] 2.5 (backend) 增加生成成功、生成失败、部分失败、元数据保存、追加候选和替换选择测试。

## 3. 前端候选图 UI

- [x] 3.1 (frontend) 实现单分镜格生成数量选择和启动生成控件。
- [x] 3.2 (frontend) 实现任务状态和错误展示。
- [x] 3.3 (frontend) 实现候选图网格、缩略图/占位图、选中态、prompt/seed 详情和选择交互。
- [x] 3.4 (docs-spec) 运行 `openspec validate panel-generation-mvp` 并修正格式问题。
