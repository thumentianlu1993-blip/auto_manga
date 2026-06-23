## 1. 后端导出基础

- [x] 1.1 (backend) 新增页面导出渲染模块，读取 `PageCompositionState` 并输出 PNG bytes。
- [x] 1.2 (backend) 实现槽位图片查找、`cover` / `contain` 缩放裁切和分镜边框绘制。
- [x] 1.3 (backend) 实现对白气泡、心理气泡、旁白框、拟声字、横排中文和竖排中文绘制。
- [x] 1.4 (backend) 实现系统中文字体回退，不要求用户配置字体。
- [x] 1.5 (backend) 将导出文件写入 `projects/<project_id>/exports/`，并对候选图路径做项目目录内校验。

## 2. 后端接口与校验

- [x] 2.1 (backend) 新增 `GET /projects/{project_id}/pages/{page_id}/export.png`。
- [x] 2.2 (backend) 新增 `GET /projects/{project_id}/exports/pages.zip`。
- [x] 2.3 (backend) 导出前校验项目、页面、槽位 panel 引用、选中候选图、候选记录和图片文件。
- [x] 2.4 (backend) 批量导出采用先全量校验、后生成 ZIP，避免半成品。
- [x] 2.5 (backend) 下载响应设置正确的 media type 和 `Content-Disposition` 文件名。

## 3. 前端入口

- [x] 3.1 (frontend) API client 增加单页 PNG 和全本 PNG ZIP 下载方法。
- [x] 3.2 (frontend) 页面合成区域增加“导出当前页 PNG”和“导出全本 PNG”按钮。
- [x] 3.3 (frontend) 实现 Blob 下载、导出中状态和失败错误提示。
- [x] 3.4 (frontend) 测试环境 mock `URL.createObjectURL`、`URL.revokeObjectURL` 和临时下载链接点击。

## 4. 测试与文档

- [x] 4.1 (backend) 增加单页 PNG 尺寸、文字对象、裁切模式和错误路径测试。
- [x] 4.2 (backend) 增加 ZIP 文件名顺序、缺少资产阻止导出、项目外路径拒绝和响应头测试。
- [x] 4.3 (frontend) 增加导出按钮调用和失败提示测试。
- [x] 4.4 (browser) 使用 mock 项目验证导出当前页和全本导出的主要路径。
- [x] 4.5 (docs) 新增页面导出使用说明，并更新 README。
- [x] 4.6 (docs-spec) 运行 `openspec validate page-export-mvp --strict` 和 `openspec validate --all --strict`。
