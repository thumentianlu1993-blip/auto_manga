## Context

当前系统已经支持从小说或点子生成 15-30 页漫画项目、对页面或单格做分镜细化、逐格生成候选图并保存 prompt 快照。真实出图试跑表明，技术链路可用，但生成质量暴露出三个产品层问题：

- 分镜文本过于像单张插画说明，缺少漫画页的叙事功能、节奏和留白意识。
- 每格画面描述包含过多非必要装饰，导致扩散模型偏离主体动作和镜头意图。
- 逐格彩色插画 prompt 与用户样例中的黑白漫画页、网点、空景、窄格、气泡节奏不一致。

用户已在 `/samples` 提供一份总纲和三组“小说 -> 分镜脚本 -> 完整漫画”样例。样例共同强调：页级功能先行、每格一个主要功能、心理转视觉链、关键道具连续、空景与停顿格、页尾钩子、角色口吻和情绪因果优先于画面细节。

## Goals / Non-Goals

**Goals:**

- 将样例经验转化为本地可维护的 guidance pack，用于故事规划、分镜细化和 prompt 编译。
- 在项目 schema 中增加可选叙事元数据，让每页和每格知道“自己在漫画里承担什么功能”。
- 让 LLM 输出更像漫画分镜：先说明页级功能和格级作用，再给简洁画面任务。
- 让 prompt compiler 使用 `must_show`、`avoid_show`、镜头、主体、动作和复杂度预算，减少无关细节进入正向 prompt。
- 保持用户最终把关：所有规则都是建议和默认策略，用户可以编辑、保留例外或通过多次抽卡选择结果。

**Non-Goals:**

- 不训练或自动生成 LoRA。
- 不实现自动识别漫画图片版式或 OCR 样例漫画。
- 不要求用户样例图片进入版本控制。
- 不把整页交给扩散模型生成；仍保持逐 panel 生成再页面合成。
- 不强制所有分镜都符合单一风格，项目仍允许用户手动改写分镜和 prompt 覆盖。

## Decisions

### 1. 抽取 guidance pack，而不是运行时直接 RAG 图片样例

实现新增后端模块 `apps/api/app/sample_guidance.py`，把 `/samples/01_generation_guidelines.md` 和三组 storyboard 文本提炼为小型、可测试、可版本化的规则包。实现时只提交抽取后的文本规则、少量 few-shot 和测试 fixture，不提交完整样例漫画图片。规则包包含：

- 页级规划规则：本页功能、出场角色、关键事件、情绪状态、页尾钩子。
- 格级角色枚举：交代地点、推进动作、展示反应、制造悬念、情绪停顿、转场、误会触发、误会解除、关系确认、喜剧落点等。
- 视觉任务模板：远景、近景、特写、背影、空景、低机位、动态斜构图等。
- few-shot 片段：从小说心理到视觉链、从复杂动作到多个简单格、从爆点页到大格/留白页。

替代方案：运行时读取整个 `/samples` 目录做 RAG。暂不采用，因为图片体积大、OCR/视觉理解不稳定、也会让普通用户分发和安装变复杂。后续可以在有明确素材管理需求后扩展为用户自定义样例库。

### 2. 在 Page 和 Panel 上增加可选叙事元数据

新增可选字段，旧项目缺失时走默认值：

- Project：`manga_style_strategy`，默认 `color_illustration`，可选 `monochrome_manga`。
- Page：`page_role`、`emotional_state`、`key_event`、`page_turn_hook`、`style_notes`。
- Panel：`panel_role`、`visual_focus`、`must_show`、`avoid_show`、`camera`、`complexity`、`pacing`、`style_notes`、可选 `manga_style_strategy` override。

这些字段不替代现有 `summary`、`beat`、`visual_brief`、`dialogue_draft`，而是帮助 LLM 和 prompt compiler 决定哪些信息应被强化、哪些细节应弱化或排除。

替代方案：只修改 prompt，不改数据模型。暂不采用，因为用户需要在 WebUI 中审阅和编辑“这一格到底要干什么”，否则问题会继续隐藏在长段自然语言中。

### 3. 规划和细化分两层使用样例规则

故事规划阶段负责“大结构”：

- 从输入文本抽取角色口吻、关键台词、关键事件、情绪因果、视觉母题和关键道具。
- 生成页级规划，并为每页写出功能、情绪状态和页尾钩子。
- 生成格级初稿时填入格级作用和简洁视觉任务。

分镜细化阶段负责“局部导演”：

- 将一个复杂格拆成动作格、反应格、物件特写、空景或对白格。
- 给每个候选格分配复杂度预算。
- 生成非阻塞建议，例如“可以拆分”“可以改为空景停顿”“可以删除非必要装饰”。

替代方案：只在 refinement 阶段做所有改进。暂不采用，因为初次生成质量如果太偏插画描述，后续用户需要大量手工细化，工作流不够顺。

### 4. Prompt compiler 以“视觉任务”为核心，而不是原样拼接画面描述

prompt 编译时按优先级组织信息：

1. 项目或分镜格画风策略与模型预设。
2. 角色和 LoRA 触发词。
3. `must_show` 中的主体、动作、关键道具和镜头。
4. `visual_focus` 和 `camera`。
5. `visual_brief` 中未被标记为避免的必要背景。
6. `avoid_show` 和模型通用 negative prompt。

复杂度为 `simple` 的格会压缩背景词；复杂度为 `detail` 的格才允许更多环境信息。若项目选择黑白漫画策略，prompt 会偏向 monochrome manga、screen tone、clean lineart，并把中文文字继续留给合成层，而不是让扩散模型直接写字。

替代方案：继续让 LLM 输出完整英文 tags。暂不采用，因为 tags 缺少叙事结构，不利于解释和用户编辑。

## Risks / Trade-offs

- [Risk] 新增元数据会让编辑界面变复杂。  
  Mitigation：默认折叠高级字段，只展示格级作用、必须出现、避免出现和复杂度，其他字段在详情中编辑。

- [Risk] 规则过强会让作品节奏变模板化。  
  Mitigation：建议器只给“可以”而不是阻塞；用户可以保留复杂格、手动覆盖字段或继续抽卡。

- [Risk] 样例偏赛马娘同人，泛化到其他题材不足。  
  Mitigation：抽取的是媒介规则和镜头节奏，不固化角色设定、题材和具体台词；项目级 prompt 仍从用户输入生成。

- [Risk] 黑白漫画 prompt 与现有彩色 workflow 结果不一致。  
  Mitigation：作为项目/分镜可选风格策略，不改变现有彩色生成默认；先支持 prompt 层切换，再考虑专门的黑白漫画 workflow。

- [Risk] 真实出图精确性仍受模型和 ControlNet workflow 限制。  
  Mitigation：本 change 先减少文本歧义；ControlNet/IP Adapter 的精确构图仍通过已规划的参考引导能力逐步补强。

## Migration Plan

1. 为新增 Page/Panel 元数据提供默认值，读取旧项目时不要求迁移数据库结构之外的数据。
2. 为 Project 增加默认漫画风格策略，旧项目默认彩色插画策略。
3. 更新规划和 refinement LLM prompt，使新项目和新 refinement 自动生成元数据。
4. 更新前端编辑器展示新增字段，并允许旧项目用户手动补充。
5. 更新 prompt compiler 使用新增字段；缺失字段时继续使用现有 `beat` 和 `visual_brief`。
6. 用 `/samples` 提取的文本 fixture 增加测试，确认不会破坏旧项目生成。

Rollback 策略：如果新 prompt 质量不稳定，可以在配置中回退到旧 prompt 模板；新增元数据为可选字段，不影响旧候选图和页面合成读取。
