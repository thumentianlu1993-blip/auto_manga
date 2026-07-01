# panel-generation Specification

## Purpose
TBD - created by archiving change panel-generation-mvp. Update Purpose after archive.
## Requirements
### Requirement: 提示词编译
系统 MUST 将分镜格画面描述、角色、LoRA 和模型预设编译为 NoobAI-XL 风格生成请求。

#### Scenario: 编译分镜格提示词
- **当** 用户请求生成分镜格候选图
- **则** 系统生成正向提示词、负面提示词、尺寸、随机种子策略和 LoRA 绑定快照
- **且** 系统保存自然语言 `visual_brief` 与编译后提示词快照的分离结构

#### Scenario: 无 LoRA 分镜格
- **当** 分镜格没有绑定角色 LoRA 或画风 LoRA
- **则** 系统仍能使用模型预设和画面描述生成提示词

### Requirement: Workflow 映射注入
系统 MUST 根据有效 workflow mapping 注入生成参数、参考图输入、控制图输入和生成强度参数。

#### Scenario: 注入 txt2img workflow
- **当** workflow 包含 `positive_prompt`、`negative_prompt`、`seed`、`width` 和 `height` 映射
- **则** 系统将对应值写入 workflow JSON 的指定节点输入

#### Scenario: 注入参考图 workflow
- **WHEN** workflow 包含参考图输入映射
- **AND** 分镜格生成任务包含参考图绑定
- **THEN** 系统将参考图路径和参考图强度写入 workflow JSON 的指定节点输入

#### Scenario: 注入控制图 workflow
- **WHEN** workflow 包含控制图输入映射
- **AND** 分镜格生成任务包含已接受的控制图绑定
- **THEN** 系统将控制图路径、控制类型和控制强度写入 workflow JSON 的指定节点输入

#### Scenario: 缺少可用 workflow
- **当** 项目没有可用的 workflow
- **则** 系统拒绝启动生成任务并返回明确错误

### Requirement: ComfyUI txt2img 提交与收集
系统 MUST 使用有效 workflow 映射向 ComfyUI 提交 txt2img 任务并收集输出。

#### Scenario: 提交生成任务
- **当** workflow 映射有效且 ComfyUI 可用
- **则** 系统提交 `/prompt` 生成任务并记录 ComfyUI prompt_id

#### Scenario: 收集输出图像
- **当** `/history/{prompt_id}` 返回输出图像
- **则** 系统将图像保存到本地项目候选目录
- **且** 系统创建候选图记录

### Requirement: 生成任务状态
系统 MUST 跟踪分镜格生成任务状态和失败原因。

#### Scenario: 任务进入队列
- **当** 系统成功提交 ComfyUI 任务
- **则** 系统将任务状态更新为 `queued`

#### Scenario: 任务失败
- **当** ComfyUI 任务失败
- **则** 系统记录失败状态和错误信息
- **且** 系统保留已有候选图和选中状态

#### Scenario: 部分候选失败
- **当** 用户请求 N 张候选图且部分收集失败
- **则** 系统记录 succeeded_count、failed_count 和已成功的 candidate_ids

### Requirement: 多候选图保存
系统 MUST 为单个分镜格保存用户请求数量的候选图、可复现元数据和引导快照摘要。

#### Scenario: 生成多张候选图
- **当** 用户请求生成 N 张候选图
- **且** N 在 1-8 范围内
- **则** 系统保存 N 个候选图记录或明确记录失败项

#### Scenario: 追加候选图
- **当** 分镜格已有候选图和选中候选图
- **则** 系统追加新候选图
- **且** 系统不自动替换已有选中候选图

#### Scenario: 首次生成候选图
- **当** 分镜格尚无选中候选图
- **且** 本次生成至少一张成功候选图
- **则** 系统自动选择第一张成功候选图

#### Scenario: 保存候选图引导摘要
- **WHEN** 系统保存候选图记录
- **THEN** 系统同时保存该候选图使用的参考图、控制图、LoRA、工作流模板和 seed 摘要

### Requirement: 候选图选择
系统 MUST 允许用户为分镜格选择当前候选图。

#### Scenario: 替换选中候选图
- **当** 用户选择另一张候选图
- **则** 系统更新分镜格选中候选图
- **且** 系统保留历史候选图

### Requirement: 分镜格引导绑定
系统 MUST 支持为单个分镜格绑定参考图、控制图、工作流模板和生成参数覆盖。

#### Scenario: 绑定角色参考图
- **WHEN** 用户为分镜格绑定角色参考图
- **THEN** 系统保存分镜格与参考图的绑定关系
- **AND** 系统在后续生成该分镜格时加载该参考图

#### Scenario: 绑定控制图
- **WHEN** 用户为分镜格绑定控制图
- **THEN** 系统保存分镜格与控制图的绑定关系
- **AND** 系统在生成前根据控制图状态和用户开关决定是否加载该控制图

#### Scenario: 覆盖引导强度
- **WHEN** 用户为分镜格设置 IP-Adapter、ControlNet、denoise 或 LoRA 强度覆盖
- **THEN** 系统保存该分镜格的参数覆盖
- **AND** 系统在生成时优先使用分镜格覆盖值

### Requirement: 控制图草稿生成
系统 MUST 支持为分镜格生成可审阅的控制图草稿。

#### Scenario: 从分镜布局生成 layout 控制图
- **WHEN** 用户请求为分镜格生成 layout 控制图草稿
- **THEN** 系统基于分镜格尺寸、画面主体和镜头描述生成控制图资产
- **AND** 系统将控制图状态标记为草稿

#### Scenario: 从候选图提取 edge 控制图
- **WHEN** 用户请求从已有候选图提取 edge 或 lineart 控制图草稿
- **THEN** 系统基于候选图生成控制图资产
- **AND** 系统记录该控制图的源候选图

#### Scenario: 控制图处理器暂未支持
- **WHEN** 用户请求生成当前本地处理器不支持的控制图类型
- **THEN** 系统拒绝生成草稿
- **AND** 系统提示用户上传控制图或选择已支持类型

### Requirement: 参考引导生成
系统 MUST 在工作流支持时使用已绑定参考图引导分镜格候选图生成。

#### Scenario: 使用角色参考图生成
- **WHEN** 分镜格绑定角色参考图
- **AND** 选定工作流支持参考图输入
- **THEN** 系统将角色参考图注入工作流
- **AND** 系统启动参考引导生成任务

#### Scenario: 使用场景参考图生成
- **WHEN** 分镜格绑定场景参考图
- **AND** 选定工作流支持参考图输入
- **THEN** 系统将场景参考图注入工作流
- **AND** 系统保留分镜格文本 prompt 对动作和镜头的描述

#### Scenario: 参考图能力不可用
- **WHEN** 分镜格绑定参考图
- **AND** 选定工作流不支持参考图输入
- **THEN** 系统拒绝启动该生成任务
- **AND** 系统返回缺失参考图能力的错误

### Requirement: 控制图引导生成
系统 MUST 在工作流支持时使用已接受的控制图引导分镜格候选图生成。

#### Scenario: 使用构图控制图生成
- **WHEN** 分镜格绑定已接受的 layout、scribble、canny、lineart、depth 或 openpose 控制图
- **AND** 选定工作流支持对应控制类型
- **THEN** 系统将控制图和控制强度注入工作流
- **AND** 系统启动控制图引导生成任务

#### Scenario: 草稿控制图不自动参与生成
- **WHEN** 分镜格仅绑定草稿状态控制图
- **THEN** 系统不自动使用该控制图启动生成任务
- **AND** 系统提示用户先接受、替换或关闭该控制图

#### Scenario: 禁用控制图
- **WHEN** 用户在分镜格生成设置中禁用控制图
- **THEN** 系统使用文本 prompt、LoRA 和参考图继续生成
- **AND** 系统不读取该分镜格控制图输入

### Requirement: 引导建议与用户审阅
系统 MUST 在生成前展示当前分镜格的参考图、控制图和建议策略，并允许用户修改后再启动生成。

#### Scenario: 展示生成前引导摘要
- **WHEN** 用户打开分镜格生成面板
- **THEN** 系统展示该分镜格将使用的角色参考、场景参考、画风参考、控制图、LoRA 和工作流模板

#### Scenario: 用户替换建议参考图
- **WHEN** 用户替换系统建议的参考图
- **THEN** 系统保存用户选择
- **AND** 系统后续生成使用用户选择的参考图

#### Scenario: 用户跳过系统建议
- **WHEN** 用户关闭系统建议的参考图或控制图
- **THEN** 系统允许继续生成
- **AND** 系统保存该分镜格的关闭选择

### Requirement: 引导快照复现
系统 MUST 为每次分镜格生成保存不可变的引导快照。

#### Scenario: 创建生成任务快照
- **WHEN** 系统创建分镜格生成任务
- **THEN** 系统保存 prompt、seed、模型预设、LoRA、参考图、控制图、工作流模板和关键强度参数快照

#### Scenario: 查看候选图来源
- **WHEN** 用户查看候选图详情
- **THEN** 系统展示候选图对应的 prompt、seed、参考图、控制图、LoRA 和工作流摘要

#### Scenario: 基于旧候选图重跑
- **WHEN** 用户从旧候选图发起重跑
- **THEN** 系统使用该候选图的引导快照作为初始配置
- **AND** 系统允许用户在启动前修改配置
