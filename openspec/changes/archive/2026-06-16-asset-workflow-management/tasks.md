## 1. 后端资产与配置

- [x] 1.1 (backend) 实现 ComfyUI 端点配置、`/system_stats` 健康检查和检查状态持久化。
- [x] 1.2 (backend) 实现模型预设 schema 和默认 NoobAI-XL 预设字段。
- [x] 1.3 (backend) 实现 LoRA 资产登记、读取、更新和删除接口，包含 scope、路径缺失状态和重复路径保护。
- [x] 1.4 (backend) 实现角色到角色 LoRA 的绑定和项目级画风 LoRA 选择，确保两类绑定分开保存。
- [x] 1.5 (backend) 实现 ComfyUI API workflow JSON 存储、节点映射 schema、txt2img/inpaint 必填映射校验和缺失字段报告。
- [x] 1.6 (backend) 增加端点检查成功/失败、LoRA 资产、重复路径、模型预设、绑定分离和 workflow 映射测试。

## 2. 前端设置界面

- [x] 2.1 (frontend) 实现 ComfyUI 端点设置和健康检查 UI。
- [x] 2.2 (frontend) 实现模型预设选择 UI。
- [x] 2.3 (frontend) 实现 LoRA 资产登记和角色/画风绑定 UI。
- [x] 2.4 (frontend) 实现 workflow JSON 导入和必填映射编辑 UI。

## 3. AI 工作流元数据

- [x] 3.1 (ai-workflow) 增加 NoobAI-XL 预设元数据、默认负面词和推荐参数范围。
- [x] 3.2 (ai-workflow) 增加 txt2img 和 inpaint workflow 映射字段说明。
- [x] 3.3 (docs-spec) 运行 `openspec validate asset-workflow-management` 并修正格式问题。
