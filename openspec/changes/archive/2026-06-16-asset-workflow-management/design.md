## 上下文

该 change 假设已有应用壳和基础持久化。它不生成图像，只负责把后续生成需要的本地资产描述清楚、存起来、校验好。

## 目标与非目标

**目标：**

- 支持 ComfyUI 端点配置和健康检查。
- 提供 NoobAI-XL 默认模型预设。
- 支持角色/画风 LoRA 登记和绑定。
- 支持 ComfyUI API workflow 导入和参数映射校验。

**非目标：**

- 不提交 ComfyUI 生成任务。
- 不做自动 LoRA 训练。
- 不实现区域 LoRA 的复杂 UI。

## 技术决策

- LoRA 资产保存文件路径、显示名、触发词、model 权重、CLIP 权重和备注。
- LoRA 资产区分 `character` 和 `style` 两种 scope；项目绑定中分别保存角色 LoRA 绑定和画风 LoRA 绑定，避免后续生成阶段把两类资产混成一个列表。
- LoRA 文件路径只登记引用，不复制大文件。路径不存在时允许保存，但资产状态标记为 `missing`；重复路径返回冲突，避免同一 LoRA 被登记多次。
- ComfyUI 健康检查优先请求 `/system_stats`，保存 `reachable`、`last_checked_at`、设备摘要和错误信息；检查失败时不删除原配置。
- workflow 模板保存原始 API JSON 和映射配置；映射项使用 `field`、`node_id`、`input_name`、`required` 表示写入目标。缺少当前 workflow 类型的必填字段时标记为不可用。
- txt2img 必填映射：`positive_prompt`、`negative_prompt`、`seed`、`width`、`height`。
- inpaint 必填映射：txt2img 必填字段加 `input_image`、`mask_image`。
- NoobAI-XL 预设以数据文件形式维护，包含 `base_model`、`prompt_style`、`positive_prefix`、`negative_prompt`、`sampler_candidates`、`steps_range`、`cfg_range` 和 `size_presets`。

## 风险与取舍

- 风险：用户 workflow 节点结构差异大。缓解：先做映射 schema 和必填字段校验，不尝试智能理解全部节点。
- 风险：LoRA 权重冲突。缓解：在资产阶段区分角色 LoRA 和画风 LoRA，并记录默认权重范围；真正注入策略由后续生成 change 实现。
