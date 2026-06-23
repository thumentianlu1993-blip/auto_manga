# asset-workflow-management Specification

## Purpose
TBD - created by archiving change asset-workflow-management. Update Purpose after archive.
## Requirements
### Requirement: ComfyUI 端点配置
系统 MUST 允许用户配置并检查 ComfyUI 本地服务。

#### Scenario: 健康检查成功
- **当** 用户保存 ComfyUI 基础地址并运行检查
- **且** 系统可以访问 `/system_stats`
- **则** 系统保存可用状态、检查时间和设备摘要

#### Scenario: 健康检查失败
- **当** ComfyUI 服务不可访问
- **则** 系统保存失败状态和失败原因
- **且** 系统阻止依赖 ComfyUI 的后续动作

### Requirement: 模型预设管理
系统 MUST 提供可持久化的图像模型预设。

#### Scenario: 使用 NoobAI-XL 预设
- **当** 用户选择 NoobAI-XL 预设
- **则** 系统保存该项目的默认模型、tag prompt 风格、默认负面词、推荐采样器、步数范围、CFG 范围和尺寸预设

### Requirement: LoRA 资产登记
系统 MUST 支持登记角色和画风 LoRA 资产。

#### Scenario: 登记角色 LoRA
- **当** 用户填写角色 LoRA 文件、触发词和权重
- **则** 系统保存 scope 为 `character` 的资产并允许绑定到角色

#### Scenario: 登记画风 LoRA
- **当** 用户填写画风 LoRA 文件、触发词和权重
- **则** 系统保存 scope 为 `style` 的资产并允许绑定到项目

#### Scenario: LoRA 文件缺失
- **当** 用户登记的本地 LoRA 文件路径不存在
- **则** 系统允许保存资产
- **且** 系统将资产状态标记为 `missing`

#### Scenario: LoRA 路径重复
- **当** 用户登记已存在路径的 LoRA
- **则** 系统拒绝创建重复资产并返回冲突错误

### Requirement: 角色与项目 LoRA 绑定
系统 MUST 分开保存角色 LoRA 绑定和项目级画风 LoRA 绑定。

#### Scenario: 绑定角色 LoRA
- **当** 用户把角色绑定到一个角色 LoRA
- **则** 系统保存角色 ID、LoRA 资产 ID、触发词和权重快照

#### Scenario: 绑定画风 LoRA
- **当** 用户为项目选择一个或多个画风 LoRA
- **则** 系统保存项目级画风 LoRA 列表
- **且** 系统不会把画风 LoRA 写入角色绑定列表

### Requirement: 工作流导入与映射
系统 MUST 支持导入 ComfyUI API workflow JSON 并配置必填映射。

#### Scenario: txt2img 映射完整
- **当** workflow 类型为 `txt2img`
- **且** workflow 包含 `positive_prompt`、`negative_prompt`、`seed`、`width` 和 `height` 映射
- **则** 系统将该 workflow 标记为可用

#### Scenario: inpaint 映射完整
- **当** workflow 类型为 `inpaint`
- **且** workflow 包含 txt2img 必填映射和 `input_image`、`mask_image` 映射
- **则** 系统将该 workflow 标记为可用

#### Scenario: 映射缺失
- **当** workflow 缺少其类型所需的必填映射
- **则** 系统将该 workflow 标记为不可用
- **且** 系统返回缺失字段列表

