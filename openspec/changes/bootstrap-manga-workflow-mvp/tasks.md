## 1. 仓库脚手架与命令

- [ ] 1.1 (docs-spec) 决定并记录第一版脚手架使用的包管理器和依赖管理方式。
- [ ] 1.2 (backend) 创建 `apps/api/`，包含 FastAPI 应用入口、本地配置模块和健康检查接口。
- [ ] 1.3 (frontend) 创建 `apps/web/`，包含 React + TypeScript + Vite 应用壳。
- [ ] 1.4 (ai-workflow) 创建 `packages/prompt-compiler/`、`workflows/comfyui/`、`assets/fonts/` 和 `assets/bubble-presets/` 占位结构。
- [ ] 1.5 (docs-spec) 在项目文档中补充根目录级别的构建、运行、测试和 冒烟检查 标准命令。
- [ ] 1.6 (backend) 增加后端单元测试配置，并为健康检查接口增加 冒烟测试。
- [ ] 1.7 (frontend) 增加前端单元测试配置，并为应用壳渲染增加 冒烟测试。

## 2. 共享项目模型与持久化

- [ ] 2.1 (backend) 定义 Project、Character、Page、Panel、候选图、Bubble、LoRA asset、模型预设、workflow template 和 workflow mapping 的后端 模式。
- [ ] 2.2 (frontend) 为共享项目模型定义匹配的 TypeScript 类型或生成式 API 类型。
- [ ] 2.3 (backend) 实现基于 SQLite 的项目元数据持久化，并用文件系统保存图像和 工作流资产路径。
- [ ] 2.4 (backend) 实现项目创建、读取、更新和列表接口。
- [ ] 2.5 (backend) 实现故事规划快照持久化，覆盖生成和重新生成的计划。
- [ ] 2.6 (backend) 增加持久化测试，覆盖嵌套页面、分镜格、候选图、气泡以及角色/LoRA 引用。

## 3. 本地服务与资产管理

- [ ] 3.1 (backend) 实现本地大模型服务配置，包括 OpenAI-compatible 基础地址、模型名和可选 API key。
- [ ] 3.2 (backend) 实现 ComfyUI 端点配置和连通性检查。
- [ ] 3.3 (backend) 实现模型预设存储，并提供默认 NoobAI-XL 预设。
- [ ] 3.4 (backend) 实现角色 LoRA 和画风 LoRA 资产登记，包含触发词、model 权重和 CLIP 权重。
- [ ] 3.5 (backend) 实现角色到 LoRA 的绑定，以及项目级画风 LoRA 选择。
- [ ] 3.6 (ai-workflow) 增加 NoobAI-XL 提示词风格、质量标签、负面词默认值和推荐参数范围的基础元数据文件。
- [ ] 3.7 (frontend) 构建本地服务、模型预设、LoRA 资产登记和角色/画风绑定的设置页面。
- [ ] 3.8 (backend) 增加服务健康检查、无效 端点、LoRA 登记和预设持久化测试。

## 4. 故事规划流程

- [ ] 4.1 (backend) 实现故事规划使用的 OpenAI-compatible 本地大模型客户端封装。
- [ ] 4.2 (backend) 实现 planner 提示词 和结构化输出校验，覆盖点子到项目、小说到项目两种流程。
- [ ] 4.3 (backend) 实现 planner 输出格式错误时的修复流程或可恢复错误处理。
- [ ] 4.4 (backend) 实现启动规划、查看规划状态、接受生成计划、重新生成并保留快照的接口。
- [ ] 4.5 (frontend) 构建新建项目输入流程，支持短点子和长文本。
- [ ] 4.6 (frontend) 构建可编辑的大纲、角色列表、页面脚本、分镜格节拍、画面描述和对白草稿视图。
- [ ] 4.7 (backend) 增加有效规划输出、格式错误处理、端点失败和快照保留测试。
- [ ] 4.8 (frontend) 增加 UI 测试，确认编辑故事规划中间产物不会触发图像生成。

## 5. 提示词编译器与工作流映射

- [ ] 5.1 (ai-workflow) 实现 prompt compiler，将 分镜格 画面描述、角色、模型预设和 LoRA 绑定转换为 NoobAI-XL 正向/负向提示词 payload。
- [ ] 5.2 (ai-workflow) 将自然语言 `visual_brief` 与编译后的 prompt snapshot 分开保存。
- [ ] 5.3 (ai-workflow) 增加 prompt compiler 测试，覆盖角色触发词、画风 LoRA 触发词、质量标签、负面词和无 LoRA 分镜格。
- [ ] 5.4 (backend) 实现 baseline 和用户导入的 ComfyUI API workflow JSON 存储。
- [ ] 5.5 (backend) 实现 txt2img 与 inpaint workflow kind 的 workflow mapping 校验。
- [ ] 5.6 (frontend) 构建 工作流模板导入和映射编辑器，至少能配置必填映射。
- [ ] 5.7 (backend) 增加测试，确认无效 工作流不能用于生成。

## 6. 分镜格候选图生成

- [ ] 6.1 (backend) 实现向 ComfyUI `/prompt` 提交 工作流，并记录返回的 任务 ID。
- [ ] 6.2 (backend) 实现 ComfyUI 任务轮询或 WebSocket 状态跟踪，并收集输出图像。
- [ ] 6.3 (backend) 实现按用户选择数量生成 分镜格 候选图的请求流程。
- [ ] 6.4 (backend) 保存候选图元数据，包括 随机种子、工作流、模型预设、prompt snapshot、生成类型、创建时间和可选父候选图。
- [ ] 6.5 (backend) 实现候选图选择接口，并保留历史候选图。
- [ ] 6.6 (frontend) 构建 分镜格 候选图生成控件和候选图网格选择 UI。
- [ ] 6.7 (frontend) 展示候选图可复现元数据详情。
- [ ] 6.8 (backend) 增加候选图创建成功、ComfyUI 失败、元数据持久化和替换选择测试。

## 7. 单分镜格局部重绘

- [ ] 7.1 (frontend) 为选中的 分镜格 候选图增加 遮罩绘制工具。
- [ ] 7.2 (backend) 实现 ComfyUI inpaint 工作流 所需的源图和 遮罩上传/准备逻辑。
- [ ] 7.3 (ai-workflow) 增加 baseline inpaint 工作流模板和映射要求。
- [ ] 7.4 (backend) 实现 inpaint 请求处理，将结果保存为同一 分镜格 的新候选图，并关联父候选图。
- [ ] 7.5 (frontend) 构建 inpaint 指令 UI，并在现有候选图网格中展示重新生成结果。
- [ ] 7.6 (backend) 增加无选中候选图、缺少 遮罩、成功创建候选图和失败保护测试。

## 8. 页面合成与导出

- [ ] 8.1 (frontend) 实现 1 到 6 个 分镜格 槽位的固定页面模板，并保证确定性的阅读顺序。
- [ ] 8.2 (frontend) 实现选中候选图放置、裁切、空槽位占位和模板切换。
- [ ] 8.3 (frontend) 实现可编辑的对白气泡、心理气泡、旁白框和拟声字对象，包含位置、尺寸、样式和可选尾巴目标。
- [ ] 8.4 (frontend) 实现页面文字对象的竖排和横排中文渲染模式。
- [ ] 8.5 (backend) 实现页面合成状态的保存/读取接口，包含版式模板、气泡对象和文字方向。
- [ ] 8.6 (frontend) 实现从页面合成状态导出页面图片。
- [ ] 8.7 (backend) 实现项目导出，包含脚本、元数据、资产引用、选中候选图、页面状态和生成输出引用。
- [ ] 8.8 (backend) 实现所选页面 PDF 导出，并在缺失资产时返回明确错误。
- [ ] 8.9 (frontend) 增加模板切换、文字编辑、竖排模式和缺失候选图占位 UI 测试。
- [ ] 8.10 (backend) 增加项目导出、页面渲染失败处理和 PDF 顺序生成测试。

## 9. 端到端验证与文档

- [ ] 9.1 (docs-spec) 更新 `docs/proposal.md`，或新增实施指南，记录最终脚手架、命令和最小可用版本边界。
- [ ] 9.2 (backend) 增加 API 冒烟测试，覆盖本地服务配置、项目创建和健康检查。
- [ ] 9.3 (frontend) 增加浏览器 冒烟测试，覆盖创建草稿项目、编辑 分镜格 画面描述、选择占位候选图和合成页面。
- [ ] 9.4 (ai-workflow) 增加基于 fixture 的 提示词 编译和 workflow mapping 测试，不要求真实 ComfyUI 实例。
- [ ] 9.5 (docs-spec) 编写如何配置本地 ComfyUI、本地大模型、NoobAI-XL 模型预设和 LoRA 资产的文档。
- [ ] 9.6 (docs-spec) 运行 `openspec validate bootstrap-manga-workflow-mvp`，并修正所有 spec 格式问题。
- [ ] 9.7 (backend) 运行后端测试命令，并在实施总结中记录结果。
- [ ] 9.8 (frontend) 运行前端测试命令，并在实施总结中记录结果。
- [ ] 9.9 (docs-spec) 确认所有任务完成，并在实现验证后准备归档该 change。
