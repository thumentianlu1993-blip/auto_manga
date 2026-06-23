# 分镜格候选图生成说明

日期：2026-06-17

## 能力范围

当前版本实现 txt2img 分镜格候选图生成：

- 将 panel 的 `visual_brief` 编译为 NoobAI-XL tag prompt。
- 使用项目绑定的角色 LoRA、画风 LoRA 和模型 preset 生成 PromptSnapshot。
- 根据可用的 txt2img workflow mapping 注入 prompt、negative prompt、seed、width、height。
- 调用 ComfyUI `/prompt`，再通过 `/history/{prompt_id}` 收集输出图像。
- 为每个 panel 保存候选图和可复现元数据。
- 支持选择当前候选图。

## 候选图目录

候选图保存到：

```text
projects/<project_id>/panels/<panel_id>/candidates/
```

候选图记录包含：

- `image_path`
- `seed`
- `prompt_snapshot`
- `workflow_id`
- `comfy_prompt_id`
- `generation_type`

## 生成数量

单次请求数量限制为 1-8，默认 4。

如果 panel 尚未选择候选图，首次成功生成会自动选中第一张候选图。后续生成只追加候选图，不会覆盖已有选中项。

## 开发调试

开发时可使用：

```text
mock://comfyui
```

mock 模式会在本地候选目录写入 SVG 占位图，不访问真实 ComfyUI。真实环境需要先在资产管理里保存并检查可用的 ComfyUI 地址。

## 当前限制

- 本阶段只实现 txt2img。
- 不做 inpaint。
- 不做区域 LoRA 注入 UI。
- 不做页面合成和导出。
- 真实 ComfyUI workflow 需要用户提供完整 txt2img 映射。
