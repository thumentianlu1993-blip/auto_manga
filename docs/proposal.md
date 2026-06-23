# 漫画半自动工作流项目 Proposal

日期：2026-06-09

## 一句话目标

构建一个本地优先的漫画生产 WebUI，把“小说/点子 -> 可编辑漫画脚本 -> 多 panel 图像候选 -> 用户选择 -> 气泡嵌字 -> 导出”串成稳定、可控、可扩展的半自动工作流。

## MVP 范围

第一期交付到 B，并补上必要的编辑闭环：

1. 输入小说或点子。
2. 本地 LLM 生成故事大纲、角色列表、页脚本、panel 分镜。
3. 用户可编辑大纲、剧情、分镜、人物列表、画面描述。
4. AI 为每页选择排版模板，用户可切换模板。
5. 每个 panel 生成 N 张候选图。
6. 用户逐 panel 选择最终图。
7. 用户可对单个 panel 画 mask 并 inpaint，结果作为新候选。
8. 页面编辑器叠加日漫风格气泡、旁白框、竖排中文。
9. 导出项目文件、图片目录、PDF。

## 推荐技术栈

### 后端

- Python 3.11+。
- FastAPI：本地 API 服务。
- SQLite：项目元数据、任务状态、资产索引。
- 文件系统：保存项目、候选图、最终页、workflow、mask。
- Pydantic：定义漫画脚本、panel、角色、LoRA、workflow 映射等 schema。
- Celery/RQ 可后置；MVP 可先用 FastAPI background task + 本地任务队列。

### 前端

- React + TypeScript + Vite。
- TanStack Query：任务和项目状态同步。
- Zustand：编辑器局部状态。
- React Konva / Konva：页面画布、panel、气泡、mask、拖拽编辑。
- CSS `writing-mode: vertical-rl` 或 canvas 自绘文本：实现中文竖排。

### 图像后端

- 默认：外部 ComfyUI 本地服务。
- 默认模型 preset：NoobAI-XL。
- 第一版 workflow：
  - txt2img panel generation。
  - inpaint panel regeneration。
  - 可选区域 prompt workflow。
- 支持导入 ComfyUI API workflow JSON，并配置参数映射。

### 文本模型后端

- 默认抽象为 OpenAI-compatible API。
- 本地推荐：Ollama 或 vLLM 跑 Qwen。
- MVP 优先支持：
  - base_url。
  - model。
  - api_key 可为空。
  - JSON schema / structured output 校验。

## 系统架构

```mermaid
flowchart LR
    U["用户输入小说/点子"] --> P["Story Planner"]
    P --> S["漫画项目结构"]
    S --> E["WebUI 编辑器"]
    E --> C["Prompt Compiler"]
    C --> W["Workflow Adapter"]
    W --> Q["ComfyUI Queue"]
    Q --> A["候选图资产库"]
    A --> E
    E --> R["Page Renderer"]
    R --> X["图片/PDF/项目导出"]
```

## 核心数据模型

### Project

- id
- title
- description
- base_model_preset
- style_loras
- characters
- pages
- settings

### Character

- id
- name
- aliases
- role
- natural_description
- visual_tags
- lora_asset_id
- trigger_words
- default_weight_model
- default_weight_clip
- notes

### Page

- id
- index
- summary
- layout_template_id
- panels
- bubbles
- render_settings
- selected_render_path

### Panel

- id
- page_id
- index
- beat
- characters
- location
- camera
- emotion
- action
- visual_brief
- generated_prompt
- negative_prompt
- lora_bindings
- region_bindings
- candidates
- selected_candidate_id

### Candidate

- id
- panel_id
- image_path
- seed
- workflow_id
- workflow_params
- prompt_snapshot
- created_at
- parent_candidate_id
- generation_type: `txt2img` | `inpaint`

### Bubble

- id
- page_id
- panel_id
- kind: `speech` | `thought` | `caption` | `sfx`
- text
- writing_mode: `vertical` | `horizontal`
- rect
- tail_target
- style
- z_index

### WorkflowTemplate

- id
- name
- kind: `txt2img` | `inpaint` | `regional`
- backend: `comfyui`
- workflow_json_path
- mappings

### WorkflowMapping

用于把系统字段映射到 ComfyUI API workflow 的节点输入：

- positive_prompt -> node/input
- negative_prompt -> node/input
- seed -> node/input
- width -> node/input
- height -> node/input
- lora list -> node chain 或 prompt-control 表达式
- input image -> LoadImage 节点
- mask -> LoadImage / mask 节点

## 推荐目录结构

```text
uma_manga/
  apps/
    web/
    api/
  packages/
    schema/
    prompt-compiler/
  docs/
  projects/
    .gitkeep
  workflows/
    comfyui/
      txt2img_noobai_xl.json
      inpaint_noobai_xl.json
  assets/
    fonts/
    bubble-presets/
```

## 主要模块

### 1. Story Planner

职责：

- 判断输入是点子还是小说。
- 点子扩写为短篇故事。
- 小说拆解为 15-30 页漫画。
- 生成结构化 JSON：
  - title
  - logline
  - characters
  - pages
  - panels
  - dialogue suggestions

实现重点：

- 每一步用 Pydantic schema 校验。
- 失败时让 LLM 修复 JSON。
- UI 中保存每次 planner 输出版本，允许回滚。

### 2. Prompt Compiler

职责：

- 把自然语言 panel 描述编译成模型后端 prompt。
- 对 NoobAI-XL 输出 tag prompt。
- 自动注入角色 trigger words、画风 trigger words、质量 tags、负面词模板。
- 生成 prompt snapshot，保证候选图可复现。

NoobAI-XL prompt 顺序建议：

```text
quality tags, aesthetic tags, character tags, style tags, scene tags,
camera/framing tags, expression/action tags, clothes/accessory tags,
lighting/background tags
```

### 3. Asset Manager

职责：

- 管理角色、画风、LoRA、字体、workflow。
- 扫描 ComfyUI 模型目录或由用户手动登记。
- 每个 LoRA 保存 trigger words 和推荐权重。

### 4. ComfyUI Adapter

职责：

- 检查 ComfyUI 连接。
- 获取模型列表、节点信息、系统状态。
- 上传图片和 mask。
- 提交 workflow。
- 监听/轮询任务状态。
- 下载或定位输出图片。

API 依据：[ComfyUI Server API Routes](https://docs.comfy.org/development/comfyui-server/comms_routes)

### 5. Panel Generator

职责：

- 对单个 panel 批量生成 N 张候选。
- 控制 seed 策略。
- 保存 prompt/workflow 快照。
- 将候选绑定回 panel。

### 6. Page Editor

职责：

- 显示页面模板。
- 每个 panel 放入 selected candidate。
- 支持模板切换。
- 支持气泡、旁白框、竖排中文编辑。
- 支持 mask 绘制并触发 panel inpaint。

第一期模板：

- 1 格：splash。
- 2 格：上下、左右。
- 3 格：上大下二、右大左二。
- 4 格：2x2。
- 5 格：上二下三、上大下四。
- 6 格：3x2、上三下三。

### 7. Renderer / Exporter

职责：

- 将页面编辑状态渲染为 PNG。
- 批量导出所有页面。
- 生成 PDF。
- 保存完整项目 JSON。

## 关键产品流程

### 新建项目

1. 用户输入点子/小说。
2. 选择页数范围、风格、目标模型 preset。
3. 选择或创建角色资产。
4. 点击生成脚本。
5. 进入脚本编辑视图。

### 生成 panel 候选

1. 用户进入某页。
2. 检查 panel 描述和角色列表。
3. 选择每个 panel 的候选数量。
4. 系统编译 prompt 并提交 ComfyUI。
5. 候选图以网格展示。
6. 用户选择每个 panel 的最终图。

### 局部重绘

1. 用户打开 panel。
2. 选择候选图。
3. 用画笔涂 mask。
4. 输入自然语言修改要求。
5. 系统编译 inpaint prompt。
6. ComfyUI 生成新候选。

### 页面排版和嵌字

1. 用户选择页面模板。
2. 系统填入 selected panel images。
3. 用户添加/调整气泡和旁白。
4. 文字默认竖排中文。
5. 导出页面。

## 分阶段路线

### Phase 0：项目骨架

- 建 monorepo。
- FastAPI + React + SQLite。
- 定义 Pydantic schema。
- 项目文件存储目录。
- ComfyUI 连接测试。

### Phase 1：脚本生成与编辑

- OpenAI-compatible LLM client。
- Qwen planner prompt。
- 小说/点子 -> 漫画结构 JSON。
- 大纲、角色、页面、panel 编辑 UI。

### Phase 2：ComfyUI 生成闭环

- ComfyUI workflow adapter。
- 内置 NoobAI-XL txt2img workflow。
- 每 panel N 候选生成。
- 候选选择。
- prompt snapshot 和 seed 管理。

### Phase 3：页面编辑和导出

- 模板排版。
- 竖排中文气泡、旁白框。
- PNG/PDF 导出。

### Phase 4：单 panel inpaint

- mask 画笔。
- 上传 image/mask。
- inpaint workflow。
- 新候选版本链。

### Phase 5：高级扩展

- 区域 prompt UI。
- 多角色区域 LoRA workflow。
- 自动 LoRA 训练任务模块。
- Z-Image backend。
- 一键安装器 / Windows 打包。

## 第一版验收标准

- 可以在本地创建一个项目。
- 可以输入一个点子并生成 15-30 页结构化漫画脚本。
- 用户可以编辑每页和每个 panel 的内容。
- 可以连接本地 ComfyUI。
- 可以对单个 panel 生成至少 4 张候选图。
- 可以逐 panel 选择候选图。
- 可以把选中 panel 图拼成漫画页。
- 可以添加竖排中文气泡和旁白框。
- 可以导出整本 PNG 和 PDF。
- 可以对单个 panel 进行 mask inpaint 并产生新候选。

## 当前推荐决策

1. 第一版采用 FastAPI + React，而不是 Gradio。原因是页面编辑器、候选图管理、mask 绘制和气泡编辑都需要真正的前端交互。
2. 图像生成默认走 ComfyUI + NoobAI-XL，不在第一版主线使用 Z-Image Turbo。
3. 页面采用逐 panel 生成，程序排版嵌字，不做整页一次生成。
4. LoRA 第一版由用户手动登记 trigger words 和权重，自动训练放 Phase 5。
5. 多角色 LoRA 第一版先做“按 panel 注入”，区域 LoRA 作为高级 workflow 模板逐步引入。

