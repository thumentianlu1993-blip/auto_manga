# 参考图与控制图引导生成

本功能用于把角色参考图、场景参考图和控制图纳入单格候选图生成流程，目标是减少角色漂移、场景结构变化和分镜不贴合。

## 使用边界

- 参考图用于约束角色、服装、场景或画风，需要 workflow 声明 `ip_adapter` 能力。
- 控制图用于约束构图、线稿、边缘或姿势，需要 workflow 声明对应 ControlNet 能力。
- 控制图草稿不会自动进入生成，用户需要先接受控制图。
- 用户可以关闭控制图，仅使用文本 prompt、LoRA 和参考图继续生成。
- 文字层导出默认关闭，适合先导出干净画面后手动嵌字；需要系统嵌字时再打开导出文字层。

## 推荐流程

1. 检查 ComfyUI，确认节点能力里有 `LoadImage`、`IPAdapter` 和 `ControlNet`。
2. 导入带 `capabilities` 和完整映射字段的 workflow。
3. 为项目登记角色 LoRA、画风 LoRA，并保存绑定。
4. 上传或从候选图保存参考图。
5. 为 panel 生成 layout 控制图，或从候选图提取 lineart 控制图。
6. 人工审核控制图，接受后再进入候选图生成。
7. 每个候选图会保存当时的参考图、控制图、强度和 workflow 快照，方便回看。

## 映射示例

示例文件：`workflows/comfyui/illustrious-xl-reference-control.example.json`

这个文件不是可直接运行的完整 ComfyUI 图，而是项目模板格式示例。真实使用时，把 `node_id` 和 `input_name` 改成你的 ComfyUI API workflow 中对应节点即可。
