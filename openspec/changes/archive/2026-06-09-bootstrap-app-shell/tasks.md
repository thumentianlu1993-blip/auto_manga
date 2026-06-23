## 1. 工程决策与目录

- [x] 1.1 (docs-spec) 记录第一版使用 npm 和 Python 虚拟环境 + pip/requirements 的决策。
- [x] 1.2 (backend) 创建 `apps/api/` 后端目录和最小 FastAPI 应用入口。
- [x] 1.3 (frontend) 创建 `apps/web/` React + TypeScript + Vite 应用壳。
- [x] 1.4 (ai-workflow) 创建 `packages/schema/`、`packages/prompt-compiler/`、`workflows/comfyui/`、`assets/fonts/` 和 `assets/bubble-presets/` 占位结构。
- [x] 1.5 (docs-spec) 创建 `projects/` 本地项目数据目录说明，配置 `.gitignore` 忽略 `projects/*`，但保留 `projects/.gitkeep` 和 `projects/README.md`。

## 2. 命令与测试

- [x] 2.1 (backend) 增加后端依赖文件、启动命令和 `/health` 接口。
- [x] 2.2 (backend) 增加后端健康检查测试。
- [x] 2.3 (frontend) 增加前端启动、构建和测试命令。
- [x] 2.4 (frontend) 增加前端应用壳渲染测试。
- [x] 2.5 (docs-spec) 增加根目录 npm 聚合命令，并在文档中暂存后端、前端和根目录命令。

## 3. 验证

- [x] 3.1 (backend) 运行后端测试命令并记录结果。
- [x] 3.2 (frontend) 运行前端测试命令并记录结果。
- [x] 3.3 (docs-spec) 在测试通过后更新 `openspec/config.yaml` 中的真实构建、运行、测试和冒烟检查命令。
- [x] 3.4 (docs-spec) 运行 `openspec validate bootstrap-app-shell` 并修正格式问题。
