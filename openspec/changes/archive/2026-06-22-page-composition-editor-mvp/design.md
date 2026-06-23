## 上下文

该 change 依赖已归档的故事规划、分镜格候选图生成和分镜格局部重绘能力。页面合成编辑器读取项目中的 `Page`、`Panel` 和 `selected_candidate_id`，但不创建新候选图。

## 目标与非目标

**目标：**

- 为每个漫画页面保存一个可编辑的 `PageCompositionState`。
- 使用固定页面尺寸和归一化坐标描述模板槽位和文字对象。
- 支持 1 到 6 格常用模板，并固定每个模板的阅读顺序。
- 在槽位中展示当前分镜格的选中候选图；候选选择变化后预览自动反映新图。
- 支持气泡、旁白框和拟声字对象的增删改移。
- 支持横排中文和竖排中文的前端预览。

**非目标：**

- 不实现页面图片导出、PDF 导出或项目状态包导出。
- 不实现后端权威渲染。
- 不做复杂文字禁则、自动换行质量优化、自动气泡避让。
- 不做自由切分模板或任意多格布局。

## 数据模型

页面合成状态按项目和页面保存：

```ts
type PageCompositionState = {
  project_id: string;
  page_id: string;
  page_width: 1200;
  page_height: 1800;
  template_id: PageTemplateId;
  reading_direction: "rtl";
  slots: PanelSlot[];
  text_objects: TextObject[];
  updated_at: string;
};

type PanelSlot = {
  slot_id: string;
  panel_id: string | null;
  x: number;
  y: number;
  width: number;
  height: number;
  crop_mode: "cover" | "contain";
  order: number;
};

type TextObject = {
  id: string;
  kind: "dialogue" | "thought" | "narration" | "sfx";
  text: string;
  writing_mode: "horizontal" | "vertical";
  x: number;
  y: number;
  width: number;
  height: number;
  font_size: number;
  z_index: number;
  style_preset: string;
  tail_target?: { slot_id: string; x: number; y: number } | null;
};
```

坐标和尺寸使用 0 到 1 的页面归一化坐标，渲染时映射到 `page_width` x `page_height` 的预览画布。这样前端预览、后续图片导出和 PDF 导出可以复用同一状态。后端保存时必须校验 `x`、`y` 在 0 到 1 范围内，`width`、`height` 大于 0 且不超过 1，`font_size` 在 8 到 96 范围内，`z_index` 在 0 到 1000 范围内。

## 模板

MVP 固定提供 6 个模板：

- `single`：1 格整页。
- `two-vertical`：2 格上下分割。
- `three-top-wide`：上方大格，下方两格。
- `four-grid`：2 x 2 四格。
- `five-mixed`：上方两格，中间大格，下方两格。
- `six-grid`：2 x 3 六格。

阅读顺序固定为日漫右读优先：同一行从右到左，行之间从上到下。模板槽位的 `order` 保存该顺序。默认模板映射为：1 格使用 `single`，2 格使用 `two-vertical`，3 格使用 `three-top-wide`，4 格使用 `four-grid`，5 格使用 `five-mixed`，6 格及以上使用 `six-grid`。若页面分镜格数量少于模板槽位，多余槽位为空；若分镜格数量多于模板槽位，MVP 只自动放置前 6 个，剩余分镜格仍保留在项目数据中。

## 技术决策

- 后端提供页面合成状态的保存和读取接口：
  - `GET /projects/{project_id}/pages/{page_id}/composition`
  - `PUT /projects/{project_id}/pages/{page_id}/composition`
- 如果页面尚无合成状态，后端返回基于页面分镜格数量推导的默认状态。
- 后端保存时校验项目、页面和引用的 `panel_id` 均存在。
- 前端预览槽位使用现有候选图资产接口读取选中候选图。
- 文字对象第一版使用 CSS 渲染；竖排中文使用 `writing-mode: vertical-rl`。
- 气泡形状第一版使用 CSS preset，不依赖外部气泡资产。
- 保存页面状态只保存编辑数据，不复制图片、不导出渲染结果。

## 风险与取舍

- 风险：前端 CSS 竖排和未来后端导出字体度量不同。缓解：本 change 不做后端导出，先稳定共享状态。
- 风险：模板太少限制表达。缓解：先把模板数据结构做成可扩展常量，后续按需增加。
- 风险：用户期待自动排版。缓解：UI 只提供明确的手动模板和文字对象编辑。
