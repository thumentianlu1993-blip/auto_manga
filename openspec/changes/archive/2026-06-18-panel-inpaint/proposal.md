## Why

逐分镜格生成和候选图选择稳定后，用户还需要对单个分镜格局部修改。这个 change 单独实现 inpaint，避免把遮罩编辑、源图上传和候选图版本链混进首轮生成。

## What Changes

- 在前端为选中候选图绘制 PNG mask，并阻止空 mask 提交。
- 保存 mask 文件和源图/遮罩尺寸元数据。
- 使用选中候选图、mask 和自然语言修改指令调用 ComfyUI inpaint workflow。
- 根据可用的 `kind=inpaint` workflow mapping 注入 `positive_prompt`、`negative_prompt`、`seed`、`width`、`height`、`input_image` 和 `mask_image`。
- 将 inpaint 结果保存为同一分镜格的新候选图，记录父候选图、mask 引用和修改指令，并默认选中新候选。

## Impact

- 影响 `apps/web/` 的遮罩绘制和 inpaint 指令 UI。
- 影响 `apps/api/` 的 ComfyUI inpaint 调用、图片/遮罩处理和候选图版本链。
- 影响 `workflows/comfyui/` 的 inpaint workflow 映射说明。
