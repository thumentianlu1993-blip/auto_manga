## Why

图像生成前必须先管理模型、LoRA 和 ComfyUI 工作流。这个 change 建立本地资产与工作流配置能力，为后续分镜格生成提供稳定输入。

## What Changes

- 配置并检查 ComfyUI 端点，保存最近一次检查状态。
- 管理 NoobAI-XL 模型预设，包括 tag prompt 风格、默认负面词、推荐采样器、步数、CFG 和尺寸范围。
- 登记角色 LoRA 和画风 LoRA，包括本地文件路径、触发词、model 权重、CLIP 权重、缺失状态和备注。
- 支持角色绑定 LoRA、项目选择画风 LoRA，并把角色 LoRA 与画风 LoRA 分开保存。
- 支持导入 ComfyUI API workflow JSON，并使用明确的节点映射 schema 校验 txt2img 和 inpaint 必填字段。

## Impact

- 影响 `apps/api/` 的配置、资产持久化、ComfyUI 健康检查和 workflow 映射校验。
- 影响 `apps/web/` 的设置页面和资产管理页面。
- 影响 `packages/prompt-compiler/` 和 `workflows/comfyui/` 的预设/模板元数据。
