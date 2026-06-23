## ADDED Requirements

### Requirement: 本地服务配置
系统 MUST 允许用户配置工作流所需的本地服务 端点，包括本地大模型 端点 和 ComfyUI 端点。

#### Scenario: 配置 ComfyUI 端点
- **当** 用户输入 ComfyUI 基础地址
- **则** 系统在本地保存该配置，并可以对 ComfyUI 服务执行连通性检查

#### Scenario: 服务健康检查失败
- **当** 某个已配置的本地服务没有响应
- **则** 系统报告失败服务，并阻止依赖该服务的生成动作启动

### Requirement: 模型预设管理
系统 MUST 支持模型预设，用于定义目标图像后端、base model family、默认生成参数、提示词风格和默认负面词。

#### Scenario: 选择 NoobAI-XL 预设
- **当** 用户为项目选择 NoobAI-XL 预设
- **则** 提示词 编译和生成默认值使用 NoobAI-XL 风格 标签 提示词 和参数范围

#### Scenario: 在项目中保留预设
- **当** 项目被保存
- **则** 选中的模型预设随项目设置一起持久化

### Requirement: LoRA 资产登记
系统 MUST 允许用户登记角色和画风 LoRA 资产，并填写触发词、model 权重、CLIP 权重、别名和备注。

#### Scenario: 登记角色 LoRA
- **当** 用户登记角色 LoRA 文件和触发词
- **则** 该资产可用于绑定项目中的角色

#### Scenario: 登记画风 LoRA
- **当** 用户登记画风 LoRA 文件和触发词
- **则** 该资产可作为项目级画风选项使用

### Requirement: 角色到 LoRA 的绑定
系统 MUST 允许每个角色可选绑定一个已登记 LoRA 资产，并设置该角色默认权重。

#### Scenario: 将 LoRA 绑定到角色
- **当** 用户将已登记 LoRA 分配给某个角色
- **则** 包含该角色的 分镜格 可以在 提示词 编译时包含该 LoRA 的触发词和权重

#### Scenario: 角色没有 LoRA
- **当** 分镜格 包含没有 LoRA 绑定的角色
- **则** 系统仍然根据该角色的文字视觉描述编译 提示词

### Requirement: ComfyUI 工作流模板和映射
系统 MUST 支持基础 ComfyUI API workflow 模板，以及用户导入的 工作流 API JSON，并要求显式参数映射。

#### Scenario: 使用基础 txt2img 工作流
- **当** 用户使用基础 txt2img 工作流 生成 分镜格 候选图
- **则** 系统按照 workflow mapping 注入 提示词、negative 提示词、随机种子、尺寸和相关 LoRA 设置

#### Scenario: 导入自定义 工作流
- **当** 用户导入自定义 ComfyUI API workflow JSON
- **则** 系统保存该 工作流，并要求为其声明的 workflow kind 配置所有必填字段映射后才能使用

#### Scenario: 缺少 workflow mapping
- **当** 某个 工作流 缺少其声明 kind 的必填映射
- **则** 系统将该 工作流 标记为无效，并禁止用它生成
