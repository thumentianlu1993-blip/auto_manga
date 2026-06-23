## 1. 页面状态与模板

- [x] 1.1 (backend) 增加 `PageCompositionState`、`PanelSlot`、`TextObject` schema。
- [x] 1.2 (backend) 实现 6 个固定模板、默认模板映射和默认页面状态生成。
- [x] 1.3 (backend) 实现页面合成状态保存和读取接口，并校验归一化坐标、尺寸、字体大小和层级范围。
- [x] 1.4 (backend) 增加项目不存在、页面不存在、非法 panel 引用和默认状态测试。

## 2. 前端页面合成编辑器

- [x] 2.1 (frontend) 增加页面合成编辑入口，允许选择当前项目页面。
- [x] 2.2 (frontend) 实现模板选择，并按模板槽位显示页面分镜格。
- [x] 2.3 (frontend) 在槽位中展示选中候选图，未选候选图时显示占位。
- [x] 2.4 (frontend) 实现 `cover` / `contain` 裁切模式切换。

## 3. 气泡与文字对象

- [x] 3.1 (frontend) 实现对白气泡、心理气泡、旁白框和拟声字对象创建。
- [x] 3.2 (frontend) 实现文字对象文本、位置、尺寸、字体大小、层级和样式 preset 编辑。
- [x] 3.3 (frontend) 实现横排中文和竖排中文预览。
- [x] 3.4 (frontend) 实现删除文字对象和保存页面合成状态。

## 4. 验证

- [x] 4.1 (frontend) 增加模板切换、选中候选图槽位、未选占位和竖排中文测试。
- [x] 4.2 (backend) 增加页面合成状态保存/读取和校验测试。
- [x] 4.3 (browser) 使用 mock 项目做浏览器冒烟：打开页面合成编辑器、切换模板、添加竖排对白并保存。
- [x] 4.4 (docs-spec) 运行 `openspec validate page-composition-editor-mvp --strict` 和 `openspec validate --all --strict`。
