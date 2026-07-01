# Design: 参考引导的分镜图生成

## Context

当前系统已经可以从剧本生成 panel、为每个 panel 抽取候选图、选择候选图、局部重绘并导出页面。真实内容试跑后，主要瓶颈不在“能否出图”，而在“画面是否像指定角色、是否保持同一场景结构、是否听懂分镜动作”。纯文本 prompt 对这些目标的控制力有限，尤其是在多角色、多 panel、固定场景和具体镜头要求下。

本设计引入两类可审阅的图像引导资产：

- 参考图：用于稳定角色、服装、画风、场景观感，主要对应 IP-Adapter、参考图编码、img2img 起图等能力。
- 控制图：用于稳定构图、姿势、线稿、边缘、深度、遮罩，主要对应 ControlNet、inpaint mask、layout sketch 等能力。

产品边界仍然保持半自动：系统负责生成建议、组织资产、注入工作流和保存快照；用户负责最终选择参考图、确认控制图、逐格选择候选图和决定是否局部重绘。

## Goals / Non-Goals

**Goals:**

- 支持为角色、服装、场景、画风登记本地参考图，并绑定到 panel 生成。
- 支持为 panel 生成、导入、预览和替换控制图。
- 支持 ComfyUI workflow 声明 IP-Adapter、ControlNet、img2img、inpaint 输入槽位和参数映射。
- 让每次生成任务保存完整引导快照，便于复现、对比和排查。
- 在 UI 中提供生成前审阅入口，使用户能看到“这格会用哪些参考图和控制图”。
- 默认导出无嵌字页面，保留文字对象数据但不强制渲染到图片上。

**Non-Goals:**

- 不在本 change 内实现自动 LoRA 训练。
- 不保证一次生成完全命中角色和分镜，仍以多候选和人工选择作为质量闭环。
- 不把具体 GPL 许可风险不明的 ComfyUI 自定义节点设为硬依赖。
- 不在扩散模型内生成中文对白文字。
- 不实现复杂多角色区域绑定的最终形态；本期只为后续 regional prompt 和区域 ControlNet 留出数据结构。

## Decisions

### Decision 1: 将参考图和控制图建模为一等资产

系统新增 `ReferenceAsset` 与 `ControlAsset` 两类项目内资产，而不是把它们藏在候选图或 prompt 字段里。

`ReferenceAsset` 建议字段：

- `id`
- `project_id`
- `scope`: `character`、`costume`、`scene`、`style`
- `character_id`
- `scene_key`
- `source`: `uploaded`、`generated`、`candidate`、`extracted`
- `image_path`
- `thumbnail_path`
- `label`
- `tags`
- `notes`
- `locked`
- `created_at`
- `updated_at`

`ControlAsset` 建议字段：

- `id`
- `project_id`
- `panel_id`
- `scene_key`
- `kind`: `layout`、`scribble`、`canny`、`lineart`、`depth`、`openpose`、`mask`
- `source`: `auto_layout`、`uploaded`、`scene_master`、`candidate_extract`、`manual_edit`
- `image_path`
- `source_image_path`
- `processor_settings`
- `default_strength`
- `status`: `draft`、`accepted`、`rejected`
- `created_at`
- `updated_at`

**Rationale:** 参考图和控制图会被反复复用、替换和审阅。独立建模可以支持角色参考库、场景母版、控制图历史和生成复现。

**Alternative considered:** 只把参考图路径写进 panel 生成请求。这个做法实现快，但无法稳定复用，也不利于用户审阅和后续 archive。

### Decision 2: 使用 PanelGuidance 保存 panel 级引导绑定

每个 panel 引入 `PanelGuidance` 或等价字段，保存当前生成策略：

- `panel_id`
- `reference_asset_ids`
- `control_asset_ids`
- `workflow_template_id`
- `generation_mode`: `txt2img`、`img2img`、`inpaint`
- `weights`: IP-Adapter、ControlNet、denoise、LoRA 等强度覆盖
- `prompt_override`
- `negative_prompt_override`
- `notes`

生成任务创建时，将当前绑定复制为不可变 `guidance_snapshot`，候选图记录也保存该快照摘要。

**Rationale:** 用户之后会多次改参考图、改控制图、重跑候选。如果只保存当前绑定，就无法知道旧候选图是用什么生成的。

**Alternative considered:** 每次只读取最新 panel 配置，不保存快照。这个方案简洁，但会让结果复现和调参对比变得困难。

### Decision 3: ComfyUI workflow 通过声明式映射接入

扩展现有 workflow 模板配置，使模板可以声明：

- 支持的生成模式：`txt2img`、`img2img`、`inpaint`
- 支持的参考能力：`ip_adapter`、`style_reference`、`scene_reference`
- 支持的控制能力：`controlnet_canny`、`controlnet_lineart`、`controlnet_depth`、`controlnet_openpose`、`mask`
- 节点输入映射：prompt、negative prompt、seed、steps、cfg、sampler、checkpoint、LoRA、参考图、控制图、强度、denoise、尺寸、输出节点

后端根据 panel 的引导绑定选择可用 workflow，并把资产复制或上传到 ComfyUI input 目录后注入节点。

**Rationale:** 用户可能使用 ComfyUI Desktop，也可能使用不同自定义节点组合。声明式映射能降低绑定到单一 workflow json 的风险。

**Alternative considered:** 内置唯一官方 IP-Adapter + ControlNet workflow。这个方案最省实现成本，但容易和用户本地节点、模型、显存条件冲突。

### Decision 4: 控制图先做“系统建议 + 用户确认”

系统可逐步从三个来源生成控制图，本期优先实现前两类中的低依赖竖切：

- 从分镜布局和镜头描述生成简单 layout/scribble。
- 从已接受的场景母版或候选图提取 edge/lineart 类控制图。
- 从用户上传图或手动画图生成控制图资产。

控制图生成后进入 `draft` 状态，用户确认后变为 `accepted`。系统可以默认使用最近一次 accepted 控制图，但必须允许用户替换、删除或回退到无控制图。

**Rationale:** 控制图错误时会强力误导生成，尤其会把“不重要的细节”也锁死。让用户确认比完全自动更稳。

**Alternative considered:** 每格自动生成并直接使用控制图。这个方案自动化程度高，但用户很难判断为什么画面偏离分镜。

### Decision 5: 首版控制图生成采用可落地竖切

本期内置控制图处理器先覆盖两条低依赖路径：

- 从 panel/layout 数据生成简单 layout/scribble 控制图。
- 从已存在图片提取 edge/lineart 类控制图，用于近似 canny/lineart 场景。

`depth`、`openpose` 和更复杂的预处理器先作为可登记、可上传、可绑定的控制图类型；如果本地 workflow 或处理器不支持，系统返回明确未支持状态，而不是伪造控制图。

**Rationale:** ControlNet 能力和本地 ComfyUI 节点强相关。先做一个能闭环的最小竖切，可以验证 UI、资产、workflow 注入和候选生成链路，同时避免把所有预处理器一次性做成硬依赖。

**Alternative considered:** 一次性支持 canny、lineart、depth、openpose 全部自动预处理。这个方案功能完整，但依赖更重，也更容易和用户本地 ComfyUI Desktop 节点不匹配。

### Decision 6: ComfyUI 节点能力检查独立于 workflow 映射检查

workflow 映射只能说明“系统知道该把值写到哪里”，不能证明用户本地 ComfyUI 已安装对应节点。系统需要在 ComfyUI 健康检查或 workflow 可用性检查时读取 `/object_info`，记录 IP-Adapter、ControlNet、LoadImage、Mask 等节点能力摘要。

**Rationale:** 用户使用 ComfyUI Desktop 时，自定义节点缺失是高频失败点。提前暴露缺失能力比等到 `/prompt` 失败更容易排查。

**Alternative considered:** 只在提交任务失败后显示 ComfyUI 错误。这个方案实现简单，但错误通常离用户动作太远，且 ComfyUI 报错不一定能直接定位缺失节点。

### Decision 7: 暂停默认自动嵌字，导出默认无文字层

页面导出保留文字对象和对白数据，但默认导出不绘制文字对象。用户需要时可以显式开启文字层预览或导出。

**Rationale:** 当前嵌字质量不稳定，会干扰判断图像本身是否合格。先把图像生成和文字嵌入解耦，更符合“先选图、后嵌字”的工作流。

**Alternative considered:** 继续默认渲染文字层。这个方案保持原有能力，但会让候选图审阅和最终导出混在一起。

## Generation Strategy

系统在生成 panel 时按以下策略组织建议，但这些建议不作为硬性校验：

- 出现已登记角色时，优先建议角色 LoRA + 角色参考图。
- 同一固定场景重复出现时，优先建议场景母版参考图，并在处理器支持时从母版提取 edge/lineart 控制图。
- 分镜强调姿势或动作时，优先建议 scribble 或 layout 控制图；openpose 先作为可上传/可绑定类型保留。
- 分镜强调镜头构图或物体位置时，优先建议 layout、canny 或 lineart 控制图。
- 画面偏离分镜但角色可用时，优先建议 img2img 或 inpaint，而不是完全重抽。
- 多角色 panel 默认先支持整图参考组合；区域级绑定作为后续 change。

## Risks / Trade-offs

- [Risk] IP-Adapter 与角色 LoRA 互相拉扯，导致角色不像或画风漂移。  
  Mitigation: 支持每个参考图/LoRA 的权重覆盖，并在候选元数据中显示权重。

- [Risk] ControlNet 锁死错误构图，让画面更难抽中。  
  Mitigation: 控制图必须可预览、可禁用、可调整强度，默认不把系统生成的 draft 控制图直接视为最终选择。

- [Risk] 用户本地 ComfyUI 节点差异大，workflow 导入容易失败。  
  Mitigation: workflow 模板提供能力声明和健康检查，缺少能力时给出可执行错误，而不是在生成时静默失败。

- [Risk] 多角色参考图在同一画面中混淆。  
  Mitigation: 本期保存 panel 级绑定和角色元数据，为后续区域 prompt、区域 IP-Adapter、遮罩绑定留数据结构。

- [Risk] 参考图和控制图增加项目文件体积。  
  Mitigation: 使用项目内资产目录、缩略图、路径安全检查和未使用资产清理入口。

## Migration Plan

1. 为现有项目建立默认空引导配置，旧 panel 仍可使用纯 txt2img 生成。
2. 为现有候选图补齐空 `guidance_snapshot`，不影响历史候选选择。
3. 已有 workflow 模板继续可用；未声明参考/控制能力的模板只参与普通 txt2img。
4. 页面导出新增文字层开关，默认值迁移为无文字层导出；已有文字对象数据保留。
5. 回滚时可禁用参考/控制引导入口，保留已有资产文件和数据库记录。

## Open Questions

- 首批内置 workflow 示例优先覆盖 Illustrious XL，还是同时保留 NoobAI-XL 命名兼容？
- IP-Adapter 节点组合在用户本地 ComfyUI Desktop 中最常见的是哪一套，需要实现前做一次本地节点探测。
- 控制图自动生成的首批处理器参数如何调优，尤其是 layout/scribble 简图和 edge/lineart 提取阈值。
- 是否需要为“角色正面设定图”“场景母版图”提供专门的生成向导，还是先走通用参考资产上传/生成入口？
