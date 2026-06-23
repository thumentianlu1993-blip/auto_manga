# UMA Manga

本仓库用于构建本地优先的半自动漫画工作流。当前阶段已经包含应用壳和故事规划 MVP，可从点子或小说生成可编辑的漫画脚本。

## 环境要求

- Node.js 20.19+，当前开发环境使用 npm。
- Python 3.11+ 作为后端目标版本。
- 本地开发使用项目内虚拟环境和 `pip`/`requirements.txt` 管理后端依赖。

## 后端命令

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r apps/api/requirements.txt
python -m uvicorn app.main:app --app-dir apps/api --reload --port 8000
```

后端测试：

```bash
source .venv/bin/activate
python -m pytest
```

后端冒烟检查：

```bash
curl http://127.0.0.1:8000/health
```

## 前端命令

```bash
npm install
npm run dev:web
npm run build:web
npm run test:web
```

## 根目录聚合命令

```bash
npm run dev:web
npm run build:web
npm run test:web
npm run test:api
npm test
```

`npm run test:api` 默认使用 `.venv/bin/python`，并通过 `pytest.ini` 指向后端测试目录。请先按“后端命令”创建虚拟环境并安装依赖。

## 本地项目数据

`projects/` 用于保存本地生成的漫画项目、图片、遮罩、PDF 和临时输出。该目录下的私有内容默认被 `.gitignore` 忽略，只保留 `projects/.gitkeep` 和 `projects/README.md`。

故事规划 MVP 会在 `projects/uma_manga.db` 中保存本地模型配置、漫画项目和规划快照。测试或临时运行可通过 `UMA_MANGA_DATA_DIR` 指向其他目录。

## 故事规划 MVP

使用说明见 [docs/story-planning.md](/Users/mentianlu/Code/uma_manga/docs/story-planning.md)。开发时可以用 `mock://local` 作为接口地址快速验证 UI；真实本地模型推荐先使用 Ollama + Qwen 的 OpenAI-compatible 接口。

## 资产与工作流管理

使用说明见 [docs/asset-workflow-management.md](/Users/mentianlu/Code/uma_manga/docs/asset-workflow-management.md)。开发时可以用 `mock://comfyui` 验证 ComfyUI 设置 UI；真实环境默认连接 `http://127.0.0.1:8188`。

## 分镜格候选图生成

使用说明见 [docs/panel-generation.md](/Users/mentianlu/Code/uma_manga/docs/panel-generation.md)。当前实现 txt2img 逐分镜格生成，支持 1-8 张候选图、PromptSnapshot 元数据和候选图选择。

## 分镜格局部重绘

使用说明见 [docs/panel-inpaint.md](/Users/mentianlu/Code/uma_manga/docs/panel-inpaint.md)。当前实现单个候选图上的 PNG mask 局部重绘，结果会作为同一 panel 的新候选图并记录父候选链。

## 页面合成编辑器

使用说明见 [docs/page-composition-editor.md](/Users/mentianlu/Code/uma_manga/docs/page-composition-editor.md)。当前实现按页读取/保存页面合成状态，支持 1-6 格固定模板、选中候选图槽位预览、裁切模式、对白气泡、心理气泡、旁白框、拟声字和竖排中文预览。

## 页面导出

使用说明见 [docs/page-export.md](/Users/mentianlu/Code/uma_manga/docs/page-export.md)。当前实现单页 PNG 导出和全本 PNG ZIP 导出，导出内容来自已保存或默认生成的页面合成状态。
