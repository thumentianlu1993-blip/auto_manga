## Context

现有 `story-planning` 能从点子或小说生成项目、页面和分镜格，`panel-generation` 能对单个分镜格抽取候选图。真实跑通后暴露出两个中间层问题：

- 初版分镜更像“剧情摘要”，经常一格包含多个动作、双人对白和过多环境物件。
- 出图阶段需要更简单、更明确的画面主体；否则模型会把角色、动作和背景混在一起。

本 change 在故事规划和出图之间增加“分镜细化”阶段。它不是强制 gate，而是一个可选的导演/审稿助手：给出更细的分镜候选、软建议和画面简化候选，由用户决定是否接受。

## Goals / Non-Goals

**Goals:**

- 支持对整页或单个分镜格请求 LLM 细化。
- 把粗分镜拆成更细的动作、反应、沉默、对白和视觉节奏分镜。
- 保存 refinement 草稿，让用户可以预览、编辑候选文本、接受或放弃。
- 提供非阻塞建议器，提示对白密度、画面复杂度、主体过多、出图风险等问题。
- 把分镜规则作为软偏好：系统可以建议拆分或简化，但不因违反偏好而拒绝用户继续生成。
- 保持中文剧本编辑体验；出图提示词优化仍由后续 prompt 编译或生成阶段处理。

**Non-Goals:**

- 不做文本模型微调。
- 不引入外部 RAG 服务或向量数据库。
- 不要求所有分镜必须一格一个动作或一个说话人。
- 不自动覆盖用户已有分镜；接受 refinement 必须是显式操作。
- 不在本 change 中重做图像 prompt 编译、LoRA 自动训练或页面排版算法。

## Decisions

### Decision: 分镜细化作为可选中间阶段

在 `Project -> Page -> Panel` 现有结构之外新增 refinement 草稿模型，而不是直接改写项目。

- 用户请求细化后，系统生成 `StoryboardRefinement` 记录。
- 记录包含来源项目、页面、可选来源分镜、建议列表和候选 panels。
- 用户接受后才把候选 panels 写回项目页面。

Alternatives considered:

- 直接覆盖原页面 panels：实现简单，但容易丢失用户已编辑内容。
- 把 refinement 做成 planning snapshot：可以复用规划快照概念，但 refinement 更像局部编辑草稿，接受/放弃语义不同。

### Decision: 软建议器而不是强校验器

建议器只输出标签、风险说明和可选改写，不阻止保存、生成或导出。

建议类型初期使用固定枚举：

- `can_keep`: 当前分镜可保留。
- `can_split`: 可以拆得更细。
- `visual_risk`: 出图主体或环境过复杂。
- `dialogue_density`: 单格对白偏多。
- `pacing`: 节奏偏快或偏慢。
- `simplification`: 可以使用更简单画面描述。

Alternatives considered:

- 做成 validator 并阻塞流程：会牺牲漫画创作里的有意复杂构图和长格节奏。
- 完全交给 LLM 自由评论：缺少稳定 UI 标签和测试边界。

### Decision: Prompt engineering + 范式库优先

本期不做微调。使用结构化 LLM prompt 和内置漫画节奏范式，让模型先根据场景类型选择拆解策略，再输出 JSON。

初期范式以代码内常量或轻量模块保存：

- 场景进入：建立场景 -> 手部动作 -> 角色反应。
- 对白来回：A 发言 -> B 沉默反应 -> B 回答。
- 情绪变化：正常表情 -> 小动作异常 -> 眼神特写。
- 悬疑升级：日常物件 -> 不协调细节 -> 角色未察觉。

Alternatives considered:

- RAG/向量检索：当前范式数量少，简单规则检索足够。
- 微调：需要大量人工修订样本，当前阶段收益不如 schema 和 prompt 约束。

### Decision: 接受 refinement 时保留排序和稳定 ID 语义

候选 panels 在 refinement 草稿中先拥有自己的临时稳定 ID。接受时：

- 如果是整页细化，则替换该页面 panels，并按候选顺序重新设置 panel index。
- 如果是单格细化，则用候选 panels 替换来源 panel，其他 panels 保持相对顺序。
- 接受操作保存项目，并保留 refinement 记录状态为 `accepted`。
- 新写回的 panels 不继承旧 panel 的候选图或选中候选图；旧候选图资产和历史记录保留在本地，但不再自动关联到新 panels。
- 如果页面已有合成状态且其槽位引用被替换的旧 panel，接受 refinement 后系统重置该页合成状态，让默认模板基于新 panels 重新生成，避免导出阶段引用不存在的 panel。

Alternatives considered:

- 接受时复用旧 panel ID：对单格替换不直观，且多个新 panel 无法共享旧 ID。
- 接受后删除 refinement：不利于回溯和调试 LLM 输出。
- 自动迁移旧候选图和页面槽位：看似保留工作量，但旧图通常不再匹配拆细后的分镜语义，容易造成错误导出和误选。

### Decision: 支持接受前编辑候选文本

refinement 草稿中的候选 panels 是可编辑草稿，而不是只读 LLM 输出。

- 后端提供更新 refinement 候选 panels 的接口，保存用户对 `beat`、`visual_brief`、`dialogue_draft` 和角色引用的修改。
- 前端 MVP 至少支持在审阅界面对候选 panels 的文本字段进行编辑并保存。
- 接受 refinement 时使用最新保存的候选 panels。

Alternatives considered:

- 只允许接受后再编辑项目 panels：实现更少，但用户无法在替换旧 panels 前确认最终内容。
- 支持复杂 diff/merge：更强但超出本期，文本字段编辑足够覆盖主要人工干预。

### Decision: MVP 前端以审阅工作台为主

前端先提供轻量审阅流：

- 页面/分镜旁展示“细化”入口。
- 弹出或侧栏显示原分镜、候选细化 panels、建议标签。
- 用户可编辑候选分镜文本、接受或放弃。

复杂拖拽、版本 diff、高级合并可以后续再做。

## Risks / Trade-offs

- [Risk] LLM 输出 JSON 不稳定 → 使用严格 schema、规范化和 mock 测试；失败时不保存项目，只保存可恢复错误。
- [Risk] 分镜越拆越碎导致页数/格数失控 → 默认给出目标格数范围和软提示，但允许用户保留例外。
- [Risk] 建议器让用户感觉被“审稿”打断 → UI 用低压标签和可选操作呈现，不阻塞主流程。
- [Risk] 接受整页细化可能影响已有候选图或页面合成 → 接受前提示会替换 panels；接受后不自动删除历史候选资产，但新 panels 不继承旧候选图。
- [Risk] 页面合成状态引用被替换的旧 panel → 接受 refinement 时重置受影响页面的合成状态，并通过测试覆盖导出前不会引用不存在的 panel。
- [Risk] 范式库太少导致风格单一 → 范式以可扩展结构保存，后续可加入用户示例或项目级偏好。

## Migration Plan

- 新增数据表或存储结构，不需要迁移现有项目。
- 已有项目可以在任意页面上请求 refinement。
- 若 refinement 接受后用户不满意，可通过已有规划快照/项目编辑能力手动恢复；本 change 不要求自动回滚。

## Open Questions

- 内置范式是否需要暴露给用户编辑，还是作为后端固定策略。
- 是否需要为不同题材提供不同偏好 preset，例如日常、悬疑、动作、恋爱喜剧。
