# Change: 参考引导的分镜图生成

## Why

前两页真实试跑暴露出纯文本生图的三个关键问题：角色与场景一致性不足、生成画面和分镜描述偏差较大、自动嵌字效果不稳定。继续只优化 prompt 会有收益，但难以稳定约束人物外观、门口结构、镜头角度和局部物件。

本 change 引入“参考图 + 控制图 + 用户审阅”的半自动生成链路：用 IP-Adapter 类参考图能力锁定角色/画风/场景观感，用 ControlNet 类控制图能力约束构图/姿势/线稿/深度/边缘，并把最终选择权保留给用户逐格抽卡、替换和重绘。

## What Changes

- 新增参考图资产管理：支持角色、服装、场景、画风参考图的上传、生成、选择、锁定和绑定。
- 新增控制图资产管理：支持 layout、scribble、canny、lineart、depth、openpose、mask 等控制图的导入、预览和绑定；首版自动生成聚焦 layout/scribble 与 edge/lineart 竖切。
- 扩展 ComfyUI workflow 映射：允许工作流声明 IP-Adapter、ControlNet、img2img、inpaint 相关输入槽位和强度参数。
- 扩展分镜生成：每个 panel 可绑定角色参考、场景参考、画风参考和一个或多个控制图，生成任务保存当次引导快照。
- 新增审阅流程：用户可在生成前检查参考图/控制图，在生成后查看候选图的 prompt、seed、LoRA、参考图、控制图和工作流信息。
- 暂停默认自动嵌字：页面导出需要支持无文字层导出，把对白和旁白数据保留给后续人工或专业嵌字流程。

## Capabilities

- `asset-workflow-management`
- `panel-generation`
- `page-export`

## Impact

- 影响能力：`asset-workflow-management`、`panel-generation`、`page-export`
- 影响后端：项目资产存储、工作流模板解析、生成任务入参、候选图元数据、导出参数
- 影响前端：资产库、panel 生成面板、候选图审阅、导出设置
- 影响测试：模型/存储/API 单元测试、ComfyUI mock workflow 测试、前端流程测试、导出回归测试
- 不包含：自动训练 LoRA、自动生成最终可商用嵌字、保证一次生成完全命中分镜、内置 GPL 限制不清的 ComfyUI 自定义节点
