## Why

故事规划和资产配置完成后，用户需要为每个分镜格生成多张候选图并选择最合适的一张。这个 change 实现 txt2img 逐分镜格生成闭环，不包含 inpaint 和页面排版。

## What Changes

- 实现 NoobAI-XL 风格提示词编译，保存自然语言描述和编译快照。
- 根据已导入的 txt2img workflow mapping 注入正向提示词、负面提示词、种子和尺寸。
- 调用 ComfyUI `/prompt` 提交任务，通过 `/history/{prompt_id}` 收集输出图像。
- 保存生成任务状态、失败原因、候选图文件路径和可复现元数据。
- 支持每个分镜格生成 1-8 张候选图并选择当前候选图。

## Impact

- 影响 `packages/prompt-compiler/` 的提示词编译。
- 影响 `apps/api/` 的 ComfyUI 队列适配、任务状态、候选图持久化和项目 panel 选中状态。
- 影响 `apps/web/` 的候选图生成、轮询和选择 UI。
- 不实现 inpaint，不实现页面排版和导出。
