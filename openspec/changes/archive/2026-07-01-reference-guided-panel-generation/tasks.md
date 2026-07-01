## 1. 数据模型与资产存储

- [x] 1.1 (backend) 为参考图资产和控制图资产新增后端模型、序列化结构和项目内存储路径约定。
- [x] 1.2 (backend) 为分镜格新增引导绑定结构，支持参考图、控制图、工作流模板和强度覆盖。
- [x] 1.3 (backend) 为生成任务和候选图记录新增不可变引导快照字段。
- [x] 1.4 (backend) 实现参考图和控制图路径边界检查，拒绝读取项目目录外文件。
- [x] 1.5 (backend) 增加资产缩略图生成或缩略图路径占位逻辑，保证前端可稳定展示资产列表。
- [x] 1.6 (frontend) 更新前端 API 类型，确保参考图、控制图、引导绑定和引导快照字段与后端响应保持一致。

## 2. 参考图与控制图 API

- [x] 2.1 (backend) 新增参考图资产列表、创建、更新、删除、锁定和从候选图保存为参考图的 API。
- [x] 2.2 (backend) 新增控制图资产列表、创建、删除、接受、拒绝和替换的 API。
- [x] 2.3 (backend) 新增分镜格引导绑定读取和保存 API，支持用户覆盖系统建议。
- [x] 2.4 (backend) 为参考图、控制图和引导绑定 API 增加单元测试，覆盖正常路径、路径越界和缺失资产。

## 3. ComfyUI Workflow 映射扩展

- [x] 3.1 (ai-workflow) 扩展 workflow 模板 schema，声明生成模式、参考图能力、控制图能力和节点输入映射。
- [x] 3.2 (backend) 扩展 workflow 导入校验，识别 txt2img、img2img、inpaint、IP-Adapter、ControlNet 和 mask 映射完整性。
- [x] 3.3 (backend) 扩展 ComfyUI 检查，读取 `/object_info` 并保存参考图、控制图和基础图片节点能力摘要。
- [x] 3.4 (backend) 扩展 workflow 可用性校验，缺少声明映射或本地节点能力时标记不可用并返回缺失说明。
- [x] 3.5 (backend) 扩展 workflow 注入逻辑，将参考图路径、控制图路径、控制类型、强度、denoise 和 seed 写入目标节点。
- [x] 3.6 (ai-workflow) 增加至少一个参考图/控制图 workflow 示例或 fixture，优先覆盖 Illustrious XL 的本地使用场景。
- [x] 3.7 (backend) 为 workflow 能力缺失、节点能力缺失、映射注入和 mock ComfyUI 提交增加测试。

## 4. 控制图生成竖切

- [x] 4.1 (backend) 实现从分镜格尺寸、主体位置和镜头描述生成 layout 或 scribble 控制图草稿的服务。
- [x] 4.2 (backend) 实现从已有候选图提取 edge 或 lineart 控制图草稿的服务，并记录源候选图。
- [x] 4.3 (backend) 对暂未支持的 depth、openpose 等控制图生成请求返回明确未支持错误。
- [x] 4.4 (backend) 新增控制图草稿生成 API，并复用控制图资产保存、预览和接受流程。
- [x] 4.5 (backend) 为 layout 生成、候选图 edge 提取、未支持类型和路径保护增加测试。

## 5. 分镜格生成流程

- [x] 5.1 (backend) 在创建生成任务时加载分镜格引导绑定，并生成不可变引导快照。
- [x] 5.2 (backend) 实现参考图引导生成，工作流不支持时返回明确缺失能力错误。
- [x] 5.3 (backend) 实现控制图引导生成，仅允许已接受控制图默认参与生成。
- [x] 5.4 (backend) 支持禁用控制图后继续使用文本 prompt、LoRA 和参考图生成。
- [x] 5.5 (backend) 在候选图详情中返回 prompt、seed、LoRA、参考图、控制图和 workflow 摘要。
- [ ] 5.6 (backend) 支持基于旧候选图引导快照发起重跑，并允许启动前修改配置。
- [x] 5.7 (backend) 增加一个端到端 mock 生成测试，覆盖参考图绑定、已接受控制图、workflow 注入和候选图快照。

## 6. 前端审阅与操作界面

- [ ] 6.1 (frontend) 在项目资产区新增参考图列表，支持上传、预览、锁定、删除和从候选图保存。
- [ ] 6.2 (frontend) 在项目资产区新增控制图列表，支持预览、接受、拒绝、替换和删除。
- [ ] 6.3 (frontend) 在分镜格生成面板展示当前参考图、控制图、LoRA、工作流和关键强度参数。
- [ ] 6.4 (frontend) 支持用户在分镜格生成前替换参考图、关闭控制图、调整强度并保存引导绑定。
- [x] 6.5 (frontend) 在分镜格生成面板提供生成 layout/edge 控制图草稿的入口，并显示未支持类型错误。
- [x] 6.6 (frontend) 在候选图详情中展示该候选图的引导快照摘要。
- [x] 6.7 (frontend) 为参考图/控制图审阅流程增加组件测试。

## 7. 页面导出文字层开关

- [x] 7.1 (backend) 为单页 PNG 和 ZIP 导出增加文字层开关，默认不渲染文字对象。
- [x] 7.2 (backend) 保留显式开启文字层导出时的横排、竖排和样式渲染能力。
- [x] 7.3 (frontend) 在导出入口提供文字层开关，并将默认值设置为关闭。
- [x] 7.4 (backend) 为默认无文字层导出和显式开启文字层导出增加回归测试。

## 8. 验证与文档

- [x] 8.1 (docs-spec) 更新本地工作流使用说明，解释参考图、控制图、LoRA 和用户审阅边界。
- [x] 8.2 (docs-spec) 记录 ComfyUI Desktop 接入注意事项、节点能力缺失排查和 workflow 映射示例。
- [x] 8.3 (backend) 运行后端测试并修复失败项。
- [x] 8.4 (frontend) 运行前端测试并修复失败项。
- [x] 8.5 (frontend) 启动本地 WebUI，使用浏览器完成参考图绑定、控制图审阅、候选生成和无文字层导出的冒烟测试。
- [x] 8.6 (docs-spec) 运行 `openspec validate reference-guided-panel-generation` 并修复校验问题。
