## 1. 数据模型与持久化

- [x] 1.1 (backend) 在 `apps/api/app/schemas.py` 新增 refinement 请求、建议、候选分镜、草稿状态和响应模型。
- [x] 1.2 (backend) 在 SQLite 存储层新增 refinement 草稿保存、读取、列表、接受和放弃所需的数据表与函数。
- [x] 1.3 (backend) 为 refinement 草稿记录来源项目、来源页面、可选来源分镜格、候选 panels、建议列表和状态。
- [x] 1.4 (backend) 实现接受整页 refinement 时替换页面 panels，并按候选顺序重建 panel index。
- [x] 1.5 (backend) 实现接受单格 refinement 时仅替换来源 panel，并保持页面其他 panels 的相对顺序。
- [x] 1.6 (backend) 实现接受 refinement 后的新 panels 不继承旧候选图选择，并保留旧候选图资产和记录。
- [x] 1.7 (backend) 实现接受 refinement 后重置受影响页面的合成状态，避免槽位引用不存在的旧 panel。

## 2. 分镜细化与软建议服务

- [x] 2.1 (backend) 新增 `storyboard_refinement.py` 服务模块，封装页面/单格 refinement 的主流程。
- [x] 2.2 (backend) 构建 LLM system/user prompt，明确输出 JSON schema、中文内容、细颗粒度分镜偏好和软建议语气。
- [x] 2.3 (backend) 实现 mock LLM refinement，用于本地测试和无真实模型时的可预测行为。
- [x] 2.4 (backend) 实现 LLM 输出规范化，确保候选 panels 有稳定 ID、合法 index、角色引用、`beat`、`visual_brief` 和 `dialogue_draft`。
- [x] 2.5 (backend) 实现内置漫画节奏范式选择，覆盖场景进入、对白来回、情绪变化和悬疑升级。
- [x] 2.6 (backend) 实现软建议生成，输出 `can_keep`、`can_split`、`visual_risk`、`dialogue_density`、`pacing`、`simplification` 等标签。
- [x] 2.7 (backend) 确保建议器不阻塞保存、接受 refinement 或后续候选图生成。

## 3. API 集成

- [x] 3.1 (backend) 新增读取项目 refinement 列表的 API。
- [x] 3.2 (backend) 新增对页面请求 refinement 的 API。
- [x] 3.3 (backend) 新增对单个分镜格请求 refinement 的 API。
- [x] 3.4 (backend) 新增读取单个 refinement 草稿的 API。
- [x] 3.5 (backend) 新增更新 refinement 候选 panels 的 API，允许接受前保存人工修改。
- [x] 3.6 (backend) 新增接受 refinement 的 API，并返回更新后的项目或 refinement 状态。
- [x] 3.7 (backend) 新增放弃 refinement 的 API，确保不修改来源项目。
- [x] 3.8 (backend) 处理 LLM 不可用、LLM 输出畸形、项目不存在、页面不存在、分镜格不存在和已处理 refinement 的错误响应。

## 4. 前端审阅体验

- [x] 4.1 (frontend) 在项目页面/分镜编辑区域增加“细化页面”和“细化分镜”入口。
- [x] 4.2 (frontend) 新增 refinement 审阅组件，展示原内容、候选分镜列表、建议标签和状态。
- [x] 4.3 (frontend) 在审阅组件中展示软建议为非阻塞提示，文案避免强制性措辞。
- [x] 4.4 (frontend) 支持用户在接受前编辑候选分镜的节拍、画面描述和对白草稿，并保存到 refinement 草稿。
- [x] 4.5 (frontend) 支持用户接受 refinement，并刷新项目页面/分镜内容。
- [x] 4.6 (frontend) 支持用户放弃 refinement，并保留原项目内容不变。
- [x] 4.7 (frontend) 对 LLM 失败和空候选结果展示可恢复错误。
- [x] 4.8 (frontend) 定义与后端 refinement schema 对齐的 TypeScript 类型或 API 映射，避免前后端字段漂移。

## 5. 验证

- [x] 5.1 (backend) 增加 schema 和存储测试，覆盖保存、读取、接受整页、接受单格和放弃 refinement。
- [x] 5.2 (backend) 增加接受 refinement 对候选图选择和页面合成状态影响的测试。
- [x] 5.3 (backend) 增加 refinement 服务测试，覆盖双人对白拆分、动作拆分、无对白反应格、画面简化和软建议输出。
- [x] 5.4 (backend) 增加 API 测试，覆盖页面 refinement、单格 refinement、候选编辑、接受、放弃、LLM 输出畸形和错误路径。
- [x] 5.5 (frontend) 增加前端测试，覆盖入口展示、审阅候选、编辑候选、建议标签、接受和放弃操作。
- [x] 5.6 (frontend) 增加前后端 refinement 字段映射测试或类型检查。
- [x] 5.7 (docs-spec) 运行 `openspec validate storyboard-refinement` 并修正所有规格问题。
- [x] 5.8 (backend/frontend) 运行 `npm test`，确保后端和前端测试通过。
