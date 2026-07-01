# ComfyUI Workflows

ComfyUI API workflow 模板将在后续 change 中放在这里。

## 映射字段

workflow 模板通过映射字段把系统数据写入 ComfyUI API JSON 的指定节点输入。

映射项格式：

```json
{
  "field": "positive_prompt",
  "node_id": "1",
  "input_name": "text",
  "required": true
}
```

`txt2img` 必填字段：

- `positive_prompt`
- `negative_prompt`
- `seed`
- `width`
- `height`

`inpaint` 必填字段：

- `positive_prompt`
- `negative_prompt`
- `seed`
- `width`
- `height`
- `input_image`
- `mask_image`

inpaint 真实模式会先调用 ComfyUI `/upload/image` 上传源图和 mask，再把返回文件名写入 `input_image` 与 `mask_image` 对应节点输入。

## 参考图与控制图能力

workflow 可以通过 `capabilities` 声明额外能力：

- `ip_adapter`：允许使用角色、服装、场景或画风参考图。
- `controlnet_canny`、`controlnet_lineart`、`controlnet_depth`、`controlnet_openpose`：允许使用对应控制图。

声明 `ip_adapter` 时需要额外映射：

- `reference_image`
- `ip_adapter_weight`

声明 ControlNet 能力时需要额外映射：

- `control_image`
- `control_type`
- `controlnet_strength`
- `denoise`

导入 workflow 前建议先在设置里检查 ComfyUI。系统会读取 `/object_info`，记录 `LoadImage`、`IPAdapter`、`ControlNet` 等节点能力；如果还没有检查，带参考图或控制图能力的 workflow 会标记为不可用。

## ComfyUI Desktop 注意事项

ComfyUI Desktop 可以直接使用，只要本地 API 地址能访问，通常是 `http://127.0.0.1:8188`。如果检查失败，优先确认：

- Desktop 里 API 服务已经启动。
- IPAdapter、ControlNet、自定义节点已经安装并重启过 ComfyUI。
- workflow JSON 是 API 格式，不是普通 UI 保存格式。
- 图片输入节点的字段名和本项目映射字段一致。

当前实现会把参考图、控制图、权重和 denoise 写入 workflow 映射节点；用户仍需要在生成前审核参考图与控制图，草稿控制图默认不会参与生成，必须先接受。
