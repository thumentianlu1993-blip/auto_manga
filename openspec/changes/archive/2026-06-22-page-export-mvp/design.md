## Context

`page-composition-editor` 已经定义并实现了每页 `PageCompositionState`。导出层读取该状态，将页面槽位中的选中候选图和文字对象渲染成静态图片。导出不解释故事脚本、不改写状态、不重新生成图片。

本项目目前后端已经依赖 Pillow，用它实现 MVP 图片导出可以避免引入浏览器服务、PDF 工具链或前端截图流程。批量导出使用 Python 标准库 `zipfile`。

## Goals

- 提供单页 PNG 导出接口。
- 提供全项目页面 PNG ZIP 导出接口。
- 后端导出结果与页面合成状态保持确定性。
- 缺少候选图、图片文件或非法引用时阻止导出，并报告页面/分镜格定位信息。
- 前端让普通用户能在当前工作台直接下载页面或全本图片包。

## Non-Goals

- 不实现 PDF、CBZ 或完整项目状态包导出。
- 不做浏览器 DOM 截图导出。
- 不做高精度印刷排版、色彩管理、出血线或网点效果。
- 不做自由字体选择和字体上传。
- 不改变页面合成编辑器的数据模型。

## Rendering Strategy

后端新增 `exporter.py`，以 `PageCompositionState` 为唯一渲染输入。FastAPI route 只负责查项目、调用服务和返回 `FileResponse` / `StreamingResponse`，候选图解析、路径校验、渲染和 ZIP 生成都留在导出服务层。

1. 创建 `RGBA` 页面画布，尺寸使用 `page_width` x `page_height`。
2. 按 `slot.order` 渲染槽位：
   - 查找槽位绑定的 `panel_id`。
   - 查找该分镜格的 `selected_candidate_id`。
   - 查找候选图记录和本地图片文件。
   - 根据 `crop_mode` 执行 `cover` 或 `contain` 缩放。
   - 绘制黑色分镜边框。
3. 按 `z_index` 渲染文字对象：
   - `dialogue`：白色椭圆气泡，黑色描边。
   - `thought`：虚线或浅描边椭圆气泡。
   - `narration`：浅色矩形旁白框。
   - `sfx`：透明背景粗体文字，使用白色描边或阴影增强可读性。
4. 输出 PNG bytes，并写入项目导出目录。

坐标仍使用 0 到 1 的页面归一化坐标，导出时映射到实际像素。空槽位导出为浅色占位框；绑定了分镜格但没有选中候选图时视为导出错误。

## File Ownership And Paths

导出文件归属于项目目录，建议路径为：

```text
projects/<project_id>/exports/pages/page-001.png
projects/<project_id>/exports/pages.zip
```

后端必须复用 `settings.data_dir` 和 `project_dir(project_id)` 的路径约束。解析候选图 `image_path` 时必须使用 `(project_dir / image_path).resolve()`，并确认解析结果仍位于当前项目目录内，防止被篡改的候选图路径访问项目外文件。

单页导出可以覆盖同名缓存文件；ZIP 导出应先写入临时文件，全部页面成功后再原子替换最终 `pages.zip`。批量导出不应把所有 PNG 长期保存在内存列表中；可以逐页渲染并直接写入 `zipfile.ZipFile`，或复用单页缓存文件后写入 ZIP。

## Text And Fonts

MVP 使用系统字体回退，不新增字体上传：

- macOS 优先尝试常见中文字体，例如 `PingFang.ttc`、`STHeiti Light.ttc`。
- Windows 后续可尝试 `msyh.ttc`、`simsun.ttc`。
- 找不到中文字体时使用 Pillow 默认字体，并在测试中不依赖具体字体形状。

横排文本使用 Pillow 的多行文本绘制。竖排中文按字符逐个从上到下绘制，列宽由字号决定；超过框高时换到左侧下一列，符合日漫竖排阅读习惯。MVP 不处理复杂标点旋转和禁则处理。

## API

新增下载接口：

- `GET /projects/{project_id}/pages/{page_id}/export.png`
  - 返回 `image/png`。
  - `Content-Disposition` 使用 `attachment; filename="page-001.png"`。

- `GET /projects/{project_id}/exports/pages.zip`
  - 返回 `application/zip`。
  - `Content-Disposition` 使用 `attachment; filename="pages.zip"`。
  - ZIP 内文件按页面 index 命名：`page-001.png`、`page-002.png`。

导出接口读取保存的页面合成状态；如果页面还没有保存状态，则使用默认合成状态。默认状态包含槽位，但只有对应分镜格存在选中候选图时才能成功导出完整页面。

## Error Handling

后端新增 `PageExportError`，错误信息需要包含可行动定位：

- 项目不存在：404。
- 页面不存在：404。
- 槽位引用不存在的 `panel_id`：400。
- 分镜格没有选中候选图：400，包含页面 index 和分镜格 index。
- 候选图记录不存在：400。
- 图片文件缺失或无法打开：400，包含图片相对路径。
- 图片路径解析到项目目录外：400，包含候选图 ID。

批量导出采用先全量校验、后生成 ZIP 的策略，避免生成半成品压缩包。

## Frontend

在“页面合成”区域增加：

- “导出当前页 PNG”按钮。
- “导出全本 PNG”按钮。
- 导出中状态提示。
- 导出失败时显示后端返回的可读错误。

浏览器下载使用 `Blob` 和临时 `objectURL`，不在前端重新渲染页面。

## Testing

后端测试：

- 单页 PNG 导出返回 `image/png`，尺寸符合页面状态。
- `cover` / `contain` 至少各有一个渲染路径测试。
- 横排和竖排文字对象不会导致导出失败。
- 未选择候选图时返回 400。
- 图片文件缺失时返回 400。
- 候选图路径解析到项目目录外时返回 400。
- ZIP 导出按页面顺序包含稳定文件名。
- PNG 和 ZIP 响应包含正确 media type 与下载文件名。

前端测试：

- 导出按钮调用正确 endpoint。
- 下载失败展示错误提示。
- 下载成功路径 mock `Blob`、`URL.createObjectURL`、临时链接点击和 `URL.revokeObjectURL`。

浏览器冒烟：

- 使用 mock 项目生成候选图或准备 mock 候选资产。
- 打开页面合成，保存状态。
- 点击导出当前页 PNG，确认触发下载路径或成功状态。
- 点击导出全本 PNG，确认成功状态或在缺少候选图时显示明确错误。
