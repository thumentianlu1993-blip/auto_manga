## 背景

在开始写产品代码之前，本项目需要先形成一份明确的最小可用版本契约。目标工作流横跨本地大模型拆解剧情、ComfyUI 图像生成、LoRA 资产管理、逐格候选选择、单格局部重绘、页面排版和中文嵌字；如果不先写清楚，很容易滑向不可控的一键黑盒生成器。

这次变更用 OpenSpec 固化第一版产品边界：本地优先、过程可编辑、逐分镜格 生成、程序化排版和中文文字渲染。

## 变更内容

- 确立本地网页界面 的最小可用版本范围：从故事点子或小说创建可编辑的多页漫画项目。
- 定义故事规划流程：从用户输入生成结构化角色、页面、分镜、画面描述和对白草稿。
- 定义本地资产与工作流管理：角色 LoRA、画风 LoRA、模型预设、ComfyUI 连接配置、工作流模板和参数映射。
- 定义逐分镜格 图像生成：基于 ComfyUI + NoobAI-XL 生成每格多张候选图，保存可复现元数据，支持候选选择和单格 inpaint。
- 定义页面合成：基于模板排布多格页面，叠加日漫风格气泡、旁白框、竖排中文，并支持图片、PDF 和项目导出。
- 建立第一版实施路径和任务分域，但本 提案 本身不实现产品功能。

## 能力范围

### 新增能力

- `story-planning`：从故事点子或小说创建并编辑结构化漫画项目，包括项目元数据、角色列表、页面脚本、分镜格节拍、画面描述和对白草稿。
- `asset-and-workflow-management`：管理本地模型预设、角色/画风 LoRA、触发词、权重、ComfyUI 连接、工作流模板和工作流参数映射。
- `panel-generation`：将 分镜格 画面描述编译为后端提示词，生成每格 N 张候选图，保存可复现候选元数据，选择候选，并通过 inpaint 重新生成单格局部区域。
- `page-composition`：基于模板排版页面，放置选中的 分镜格 图，添加和编辑漫画气泡与旁白框，渲染竖排中文，并导出页面和项目。

### 修改能力

无。当前 `openspec/specs/` 为空，因此本次最小可用版本行为全部作为新增能力引入。

## 影响

- 后续会影响的代码区域：
  - `apps/api/`：FastAPI 本地后端、项目持久化、任务编排、ComfyUI 适配器、本地大模型客户端、导出接口。
  - `apps/web/`：React/Vite 网页界面、脚本编辑、资产管理、候选图选择、页面编辑器、遮罩编辑器。
  - `packages/schema/`：共享项目 模式和 API 契约。
  - `packages/prompt-compiler/`：提示词编译规则和模型预设逻辑。
  - `workflows/comfyui/`：内置 ComfyUI API workflow 模板，包括 txt2img 和 inpaint。
  - `assets/fonts/` 与 `assets/bubble-presets/`：本地渲染资产。
  - `projects/`：本地用户项目数据；默认不应提交私人生成内容。
- 预期依赖：
  - 后端：Python 3.11+、FastAPI、Pydantic、SQLite、HTTP/WebSocket 客户端、图片和 PDF 渲染工具。
  - 前端：React、TypeScript、Vite、TanStack Query、Zustand、React Konva/Konva。
  - 外部本地服务：ComfyUI、OpenAI-compatible 本地大模型服务。
- 当前没有产品代码，因此不存在破坏性变更。
