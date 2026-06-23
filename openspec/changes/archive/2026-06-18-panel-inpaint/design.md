## 上下文

该 change 依赖分镜格候选图生成能力和 workflow 管理能力。inpaint 的输入必须是某个已选候选图、用户绘制的遮罩和修改指令。

## 目标与非目标

**目标：**

- 为选中候选图绘制遮罩。
- 调用 ComfyUI inpaint workflow。
- 将结果作为新候选图保存。
- 保存父候选图、提示词快照、遮罩引用和生成元数据。

**非目标：**

- 不支持整页 inpaint。
- 不实现自动分割遮罩。
- 不训练 LoRA。

## 技术决策

- inpaint 必须以单分镜格为粒度。
- 没有选中候选图或没有遮罩时禁止提交。
- 前端提交 PNG mask data URL；后端保存到 `projects/<project_id>/panels/<panel_id>/masks/`。
- 前端遮罩画布使用选中候选图的 `prompt_snapshot.width` 和 `prompt_snapshot.height`，并把同一尺寸作为 inpaint 输出尺寸提交。
- mask 元数据保存 `source_width`、`source_height`、`mask_width`、`mask_height`、`brush_size` 和 `mask_path`。
- 后端拒绝空白 mask，避免把“没有局部修改”的请求提交给 ComfyUI。
- 新候选图保留父候选图引用、mask 引用和 inpaint 修改指令，方便版本回溯。
- inpaint 成功后默认选中新候选图；父候选仍保留在候选图列表里。
- inpaint 使用原 panel `visual_brief` + 用户 `inpaint_instruction` 编译新的 PromptSnapshot，并保留角色、画风和 LoRA 上下文。
- ComfyUI 真实模式使用 `/upload/image` 上传源图和 mask，再根据 `WorkflowMapping` 注入 `input_image` 和 `mask_image`。
- 文本和气泡不参与 inpaint，页面文字仍由排版层渲染。

## 风险与取舍

- 风险：遮罩坐标和实际图像尺寸不一致。缓解：保存遮罩时同时保存源图尺寸和坐标映射。
- 风险：inpaint 破坏角色一致性。缓解：复用原分镜格角色、LoRA 和提示词上下文。
- 风险：用户误以为会重绘整页。缓解：UI 明确只对当前分镜格候选图生效。
