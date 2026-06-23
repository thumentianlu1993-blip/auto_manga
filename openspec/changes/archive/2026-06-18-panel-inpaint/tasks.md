## 1. 前端遮罩与交互

- [x] 1.1 (frontend) 实现选中候选图上的遮罩绘制工具。
- [x] 1.2 (frontend) 实现 inpaint 修改指令输入和提交按钮。
- [x] 1.3 (frontend) 实现画笔大小、清空 mask、空 mask 检测，并在无选中候选图或无遮罩时阻止提交并展示提示。

## 2. 后端 Inpaint 流程

- [x] 2.1 (ai-workflow) 增加 inpaint workflow 必填映射说明，覆盖 input_image 和 mask_image。
- [x] 2.2 (backend) 扩展候选图 schema，支持 `generation_type: txt2img | inpaint`、`parent_candidate_id`、`mask_path` 和 `inpaint_instruction`。
- [x] 2.3 (backend) 实现 mask data URL 解析、空 mask 校验、mask 文件保存和 mask 元数据持久化。
- [x] 2.4 (backend) 实现源图、遮罩和修改指令的 inpaint 请求处理，真实模式使用 ComfyUI `/upload/image`，mock 模式生成占位候选。
- [x] 2.5 (backend) 保存 inpaint 结果为新候选图，记录父候选图、遮罩引用，并默认选中新候选图。
- [x] 2.6 (backend) 增加无选中候选图、缺少遮罩、空 mask、缺 workflow、成功生成、自动选中新候选和失败保护测试。

## 3. 验证

- [x] 3.1 (frontend) 增加遮罩绘制、提交保护和成功 inpaint UI 测试。
- [x] 3.2 (docs-spec) 运行 `openspec validate panel-inpaint` 并修正格式问题。
