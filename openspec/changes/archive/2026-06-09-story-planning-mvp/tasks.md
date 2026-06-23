## 1. 后端规划能力

- [x] 1.1 (backend) 定义项目、角色、页面、分镜格和规划快照 schema。
- [x] 1.2 (backend) 实现 SQLite 项目和规划快照持久化，包含项目 CRUD 和快照读取测试。
- [x] 1.3 (backend) 实现 OpenAI-compatible 本地大模型客户端配置和配置连通性测试。
- [x] 1.4 (backend) 实现两阶段 planner prompt：项目级大纲/角色/页面摘要，以及逐页分镜格补全。
- [x] 1.5 (backend) 实现结构化输出校验、修复尝试和失败保护，确保稳定 ID、15-30 页、每页至少一个分镜格。
- [x] 1.6 (backend) 实现规划启动、状态查询、接受结果、重新生成和快照读取接口。
- [x] 1.7 (backend) 增加规划成功、格式错误、大模型不可用、模型测试失败和快照保留测试。

## 2. 前端编辑流程

- [x] 2.1 (frontend) 实现新建项目输入页面，支持点子和长文本。
- [x] 2.2 (frontend) 实现规划状态和错误展示。
- [x] 2.3 (frontend) 实现角色、页面、分镜格、画面描述和对白草稿编辑视图。
- [x] 2.4 (frontend) 增加编辑保存和重新生成的 UI 测试。

## 3. 文档与验证

- [x] 3.1 (docs-spec) 文档说明本地大模型配置和故事规划限制。
- [x] 3.2 (docs-spec) 运行 `openspec validate story-planning-mvp` 并修正格式问题。
