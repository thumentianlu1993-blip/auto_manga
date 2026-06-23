# 分镜格局部重绘说明

日期：2026-06-17

## 能力范围

当前版本实现单个分镜格候选图的局部重绘：

- 在选中的候选图上绘制 PNG mask。
- 输入自然语言修改指令。
- 使用可用的 ComfyUI `inpaint` workflow 生成新候选图。
- 保存 mask 文件、mask 元数据、父候选图和 inpaint 指令。
- inpaint 成功后默认选中新候选图，父候选图仍保留。

## Mask 目录

mask 保存到：

```text
projects/<project_id>/panels/<panel_id>/masks/
```

mask 元数据包含：

- `mask_path`
- `source_width`
- `source_height`
- `mask_width`
- `mask_height`
- `brush_size`

遮罩画布尺寸来自当前选中候选图的 `prompt_snapshot.width` 和 `prompt_snapshot.height`，inpaint 输出尺寸默认沿用同一组尺寸。

## Workflow 映射

inpaint workflow 必须包含：

- `positive_prompt`
- `negative_prompt`
- `seed`
- `width`
- `height`
- `input_image`
- `mask_image`

真实 ComfyUI 模式会通过 `/upload/image` 上传源图和 mask，再把返回文件名注入 `input_image` 和 `mask_image`。

## 开发调试

开发时可使用：

```text
mock://comfyui
```

mock 模式会写入 SVG 占位候选，不访问真实 ComfyUI。

## 当前限制

- 只支持单分镜格 inpaint。
- 不支持整页 inpaint。
- 不做自动分割遮罩。
- 不处理气泡和文字；页面文字仍由后续排版层渲染。
