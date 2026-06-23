# 故事规划 MVP 使用说明

日期：2026-06-09

## 能力范围

当前版本实现“点子/小说 -> 可编辑漫画脚本”的本地工作流：

- 配置 OpenAI-compatible 本地大模型。
- 输入点子或小说正文。
- 生成 15-30 页漫画规划。
- 每页包含至少一个分镜格。
- 角色、概要、页面剧情、分镜剧情、画面描述和对白草稿都可编辑。
- 每次生成或重新生成都会保存规划快照。
- 项目数据保存到本地 SQLite：默认路径 `projects/uma_manga.db`。

## 本地模型配置

后端调用 OpenAI-compatible 接口，推荐先使用 Ollama 跑 Qwen。

示例：

```bash
ollama pull qwen3:8b
ollama serve
```

WebUI 中填写：

- 接口地址：`http://127.0.0.1:11434/v1`
- 模型名称：`qwen3:8b`
- API Key：本地 Ollama 通常留空

也可以接入 LM Studio、vLLM、llama.cpp server 等，只要它们提供 `/v1/chat/completions` 兼容接口。

## 开发调试模型

为了在没有真实本地模型时开发 UI 和后端流程，可以使用内置假模型：

- 接口地址：`mock://local`
- 模型名称：`qwen3:8b`

这个模式不会访问网络，会生成固定结构的 15-30 页漫画草案，只用于开发和测试。

## 启动

后端：

```bash
source .venv/bin/activate
python -m uvicorn app.main:app --app-dir apps/api --reload --port 8000
```

前端：

```bash
npm run dev:web
```

打开 `http://127.0.0.1:5173/`。

## 限制

- 本阶段只生成脚本规划，不生成图片。
- 本阶段不训练或绑定 LoRA。
- 真实本地模型可能输出不稳定 JSON，后端会做结构化校验；格式错误时不会覆盖或保存项目。
- 长小说输入目前采用“两阶段 prompt”策略，但还没有做分块摘要和上下文缓存，超长文本后续需要继续增强。
- 中文对白只是脚本草稿，最终气泡嵌字将在页面排版阶段实现。
