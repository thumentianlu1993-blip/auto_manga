# panel-inpaint Specification

## Purpose
TBD - created by archiving change panel-inpaint. Update Purpose after archive.
## Requirements
### Requirement: 单分镜格遮罩绘制
系统 MUST 允许用户在选中的分镜格候选图上绘制遮罩。

#### Scenario: 没有选中候选图
- **当** 用户对没有选中候选图的分镜格请求局部重绘
- **则** 系统阻止请求并提示先选择候选图

#### Scenario: 空白遮罩
- **当** 用户提交空白遮罩
- **则** 系统拒绝提交并提示补充遮罩

#### Scenario: 保存遮罩元数据
- **当** 用户提交有效遮罩
- **则** 系统保存 PNG mask 文件
- **且** 系统记录源图尺寸、遮罩尺寸、画笔大小和 mask 路径

### Requirement: Inpaint Workflow 映射注入
系统 MUST 使用有效 inpaint workflow mapping 注入源图、遮罩和生成参数。

#### Scenario: 可用 inpaint workflow
- **当** workflow 类型为 `inpaint`
- **且** workflow 包含 `positive_prompt`、`negative_prompt`、`seed`、`width`、`height`、`input_image` 和 `mask_image` 映射
- **则** 系统允许提交 inpaint 任务

#### Scenario: 缺少可用 workflow
- **当** 项目没有可用的 inpaint workflow
- **则** 系统拒绝启动 inpaint 并返回明确错误

### Requirement: Inpaint 提交
系统 MUST 使用源图、遮罩和修改指令调用 ComfyUI inpaint workflow。

#### Scenario: 遮罩缺失
- **当** 用户没有提供遮罩就提交 inpaint
- **则** 系统拒绝提交并提示补充遮罩

#### Scenario: 真实 ComfyUI 上传
- **当** 使用真实 ComfyUI 服务
- **则** 系统通过 `/upload/image` 上传源图和 mask
- **且** 系统把返回的文件名注入 workflow 映射字段

### Requirement: Inpaint 结果候选图
系统 MUST 将 inpaint 输出保存为同一分镜格的新候选图。

#### Scenario: 保存新候选图
- **当** inpaint 任务成功完成
- **则** 系统保存新候选图，并记录父候选图、遮罩引用、修改指令和生成元数据

#### Scenario: 自动选中新候选图
- **当** inpaint 任务成功完成
- **则** 系统默认将新候选图设为当前选中候选图
- **且** 系统保留父候选图和历史候选图

#### Scenario: 失败保护
- **当** inpaint 任务失败
- **则** 系统记录失败状态和错误信息
- **且** 系统不清空已有候选图或当前选中候选图

### Requirement: 页面文字不参与重绘
系统 MUST 保持页面气泡和文字由排版层渲染，不将其作为 inpaint 目标。

#### Scenario: 分镜格已用于页面
- **当** 用户对已用于页面的分镜格候选图执行 inpaint
- **则** 系统只生成新的分镜格候选图，不直接修改页面气泡和文字对象

