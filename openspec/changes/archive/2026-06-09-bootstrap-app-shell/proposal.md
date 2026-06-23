## 背景

当前仓库还没有应用源码、依赖配置、运行入口或测试命令。后续故事规划、ComfyUI 生成和页面编辑都依赖一个稳定的本地应用骨架，因此第一步应该先建立最小可运行的前后端外壳和项目数据目录策略。

## 变更内容

- 创建后端 `apps/api/`，提供 FastAPI 应用入口、配置模块和健康检查接口。
- 创建前端 `apps/web/`，提供 React + TypeScript + Vite 应用壳。
- 创建共享目录结构：`packages/schema/`、`packages/prompt-compiler/`、`workflows/comfyui/`、`assets/`、`projects/`。
- 明确包管理器、Python 依赖管理方式、标准构建/运行/测试命令。
- 建立本地生成数据默认不提交的目录和忽略规则。

## 能力范围

### 新增能力

- `app-foundation`：本地漫画工作流应用的基础工程能力，包括前后端脚手架、健康检查、标准命令、测试入口、共享目录和本地数据隐私策略。

### 修改能力

无。

## 影响

- 影响 `apps/api/`、`apps/web/`、`packages/`、`workflows/`、`assets/`、`projects/`、根目录配置和文档。
- 不实现故事规划、图像生成、页面编辑或导出功能。
- 后续所有子 change 都应基于本 change 提供的命令和目录结构继续实现。
