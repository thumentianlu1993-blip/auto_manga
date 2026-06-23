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
系统 MUST 根据有效 txt2img workflow mapping 注入生成参数。

#### Scenario: 注入 txt2img workflow
- **当** workflow 包含 `positive_prompt`、`negative_prompt`、`seed`、`width` 和 `height` 映射
- **则** 系统将对应值写入 workflow JSON 的指定节点输入

#### Scenario: 缺少可用 workflow
- **当** 项目没有可用的 txt2img workflow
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
系统 MUST 为单个分镜格保存用户请求数量的候选图和可复现元数据。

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

### Requirement: 候选图选择
系统 MUST 允许用户为分镜格选择当前候选图。

#### Scenario: 替换选中候选图
- **当** 用户选择另一张候选图
- **则** 系统更新分镜格选中候选图
- **且** 系统保留历史候选图

