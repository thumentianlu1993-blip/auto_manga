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
系统 MUST 支持导入 ComfyUI API workflow JSON，配置必填映射，并声明该模板可接收的参考图、控制图和生成模式输入。

#### Scenario: txt2img 映射完整
- **当** workflow 类型为 `txt2img`
- **且** workflow 包含 `positive_prompt`、`negative_prompt`、`seed`、`width` 和 `height` 映射
- **则** 系统将该 workflow 标记为可用

#### Scenario: inpaint 映射完整
- **当** workflow 类型为 `inpaint`
- **且** workflow 包含 txt2img 必填映射和 `input_image`、`mask_image` 映射
- **则** 系统将该 workflow 标记为可用

#### Scenario: img2img 映射缺失
- **当** workflow 类型为 `img2img`
- **且** workflow 缺少 `input_image` 或 `denoise` 映射
- **则** 系统将该 workflow 标记为不可用
- **且** 系统返回缺失字段列表

#### Scenario: 映射缺失
- **当** workflow 缺少其类型所需的必填映射
- **则** 系统将该 workflow 标记为不可用
- **且** 系统返回缺失字段列表

#### Scenario: 登记参考图输入映射
- **WHEN** 用户为工作流模板登记 IP-Adapter、画风参考或场景参考输入映射
- **THEN** 系统保存参考图节点、图片输入槽位和权重参数映射
- **AND** 系统将该模板标记为支持参考图引导

#### Scenario: 登记控制图输入映射
- **WHEN** 用户为工作流模板登记 ControlNet、mask 或 img2img 输入映射
- **THEN** 系统保存控制图节点、图片输入槽位、控制类型和强度参数映射
- **AND** 系统将该模板标记为支持对应控制能力

#### Scenario: 工作流能力缺失
- **WHEN** 分镜格生成请求需要参考图或控制图能力
- **AND** 选定工作流模板未声明对应输入映射
- **THEN** 系统拒绝启动生成任务
- **AND** 系统返回缺失能力说明

### Requirement: 参考图资产管理
系统 MUST 支持在项目内管理用于图像生成引导的参考图资产。

#### Scenario: 上传角色参考图
- **WHEN** 用户为项目上传角色参考图
- **THEN** 系统保存参考图资产
- **AND** 系统记录资产类型、角色绑定、来源、缩略图和本地文件路径

#### Scenario: 从候选图保存参考图
- **WHEN** 用户将已生成候选图保存为参考图
- **THEN** 系统创建新的参考图资产
- **AND** 系统记录该资产来自候选图

#### Scenario: 锁定参考图
- **WHEN** 用户锁定角色、场景或画风参考图
- **THEN** 系统在后续自动建议中优先使用该参考图
- **AND** 系统仍允许用户在单个分镜格中覆盖该选择

### Requirement: 控制图资产管理
系统 MUST 支持在项目内管理用于构图、姿势、线稿、边缘、深度和遮罩控制的控制图资产。

#### Scenario: 生成控制图草稿
- **WHEN** 系统从页面布局或候选图生成控制图
- **THEN** 系统保存控制图资产
- **AND** 系统将控制图状态标记为草稿

#### Scenario: 接受控制图
- **WHEN** 用户接受控制图草稿
- **THEN** 系统将控制图状态标记为已接受
- **AND** 系统允许该控制图参与后续分镜格生成

#### Scenario: 替换控制图
- **WHEN** 用户上传或重新生成控制图替换已有控制图
- **THEN** 系统保留旧控制图记录
- **AND** 系统将分镜格绑定更新到新的控制图

### Requirement: 参考与控制资产路径保护
系统 MUST 对参考图和控制图的本地文件路径执行项目目录边界检查。

#### Scenario: 资产路径在项目目录内
- **WHEN** 参考图或控制图路径解析到当前项目目录内
- **THEN** 系统允许读取该资产

#### Scenario: 资产路径越界
- **WHEN** 参考图或控制图路径解析到当前项目目录之外
- **THEN** 系统拒绝读取该资产
- **AND** 系统返回包含资产标识的错误

### Requirement: ComfyUI 节点能力检查
系统 MUST 检查本地 ComfyUI 是否具备参考图和控制图 workflow 所需节点能力。

#### Scenario: 节点能力检查成功
- **WHEN** 用户运行 ComfyUI 检查
- **AND** 系统可以访问 `/object_info`
- **THEN** 系统保存可用节点能力摘要
- **AND** 系统允许 workflow 可用性校验使用该摘要

#### Scenario: 缺少参考图节点能力
- **WHEN** workflow 模板声明需要参考图引导能力
- **AND** 本地 ComfyUI 节点能力摘要缺少对应节点类型
- **THEN** 系统将该 workflow 标记为不可用
- **AND** 系统返回缺失节点能力说明

#### Scenario: 缺少控制图节点能力
- **WHEN** workflow 模板声明需要控制图引导能力
- **AND** 本地 ComfyUI 节点能力摘要缺少对应节点类型
- **THEN** 系统将该 workflow 标记为不可用
- **AND** 系统返回缺失节点能力说明
