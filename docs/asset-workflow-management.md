# 资产与工作流管理说明

日期：2026-06-09

## 能力范围

当前版本实现图像生成前的本地资产配置：

- ComfyUI 服务地址保存和 `/system_stats` 健康检查。
- NoobAI-XL 默认模型预设。
- 角色 LoRA 与画风 LoRA 登记。
- 项目级模型预设、角色 LoRA、画风 LoRA 绑定。
- ComfyUI API workflow JSON 导入和 txt2img/inpaint 必填映射校验。

## ComfyUI

默认地址建议填写：

```text
http://127.0.0.1:8188
```

开发调试可使用：

```text
mock://comfyui
```

健康检查会保存：

- `reachable`
- `last_checked_at`
- `device_summary`
- `error_message`

检查失败不会删除原配置。

## LoRA

LoRA 资产只保存文件路径引用，不复制模型文件。

scope 分为：

- `character`：绑定到单个角色。
- `style`：绑定到项目级画风。

文件路径不存在时仍允许保存，状态会标记为 `missing`。相同文件路径不能重复登记。

## Workflow 映射

每个 workflow 需要保存：

- `kind`：`txt2img` 或 `inpaint`
- `workflow_json`：ComfyUI API JSON
- `mappings`：系统字段到节点输入的映射

`txt2img` 必填映射：

- `positive_prompt`
- `negative_prompt`
- `seed`
- `width`
- `height`

`inpaint` 额外要求：

- `input_image`
- `mask_image`
