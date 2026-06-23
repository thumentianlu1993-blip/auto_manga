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
