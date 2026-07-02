## 1. 样例指导资料与测试骨架

- [x] 1.1 (backend) 新增 `apps/api/app/sample_guidance.py`，沉淀页级规则、格级作用、镜头类型、复杂度预算和 few-shot 文本片段
- [x] 1.2 (backend) 新增后端小型文本测试 fixture，覆盖样例小说片段、复杂分镜格、门铃特写和走廊背影场景，不提交完整样例漫画图片
- [x] 1.3 (backend) 为故事规划、分镜细化和 prompt 编译补充失败测试，确认新增叙事元数据、复杂度建议和 prompt 策略尚未实现
- [x] 1.4 (docs-spec) 记录 `/samples` 是本地参考资料，实施代码只依赖抽取后的 guidance pack 和测试 fixture

## 2. 数据模型与持久化

- [x] 2.1 (backend) 为 Project schema 增加可选漫画风格策略字段，并确保旧项目读取时默认彩色插画
- [x] 2.2 (backend) 为 Page schema 增加可选页级叙事元数据字段，并确保旧项目读取时提供默认值
- [x] 2.3 (backend) 为 Panel schema 增加可选格级叙事元数据字段，包括格级作用、视觉焦点、镜头、必须出现内容、避免出现内容、复杂度、风格备注和可选风格策略覆盖
- [x] 2.4 (frontend) 更新前端项目、页面、分镜、prompt 快照类型，避免与后端 Pydantic schema 漂移
- [x] 2.5 (backend) 更新项目保存、规划快照、refinement 草稿和候选图相关序列化测试，确认新增字段可往返保存

## 3. 故事规划生成

- [x] 3.1 (backend) 更新故事规划 outline prompt，抽取角色口吻、关键台词、关键事件、情绪因果、视觉母题和关键道具
- [x] 3.2 (backend) 更新页面规划 prompt，要求输出页级功能、情绪状态、关键事件、页尾钩子和页面风格备注
- [x] 3.3 (backend) 更新分镜格生成 prompt，要求输出格级作用、视觉焦点、镜头、必须出现内容、避免出现内容和复杂度建议
- [x] 3.4 (backend) 更新规划响应解析和 mock planner，使真实 LLM 与 mock 输出都包含新增元数据
- [x] 3.5 (backend) 增加 malformed LLM JSON、缺失新增字段和未知枚举值的容错测试，确认系统回退默认值且不覆盖现有草稿

## 4. 分镜细化

- [x] 4.1 (backend) 更新 refinement prompt，使页面细化和单格细化使用样例 guidance pack 的漫画节奏规则
- [x] 4.2 (backend) 更新 refinement 建议器，生成非阻塞复杂度、拆分、停顿格、空景和视觉任务简化建议
- [x] 4.3 (backend) 更新 refinement 接受逻辑，把候选分镜叙事元数据一并写回项目
- [x] 4.4 (backend) 更新 refinement mock 与测试，覆盖对白拆分、动作拆分、心理转视觉链和避免细节堆叠
- [x] 4.5 (backend) 增加 refinement LLM 输出缺失新增字段或未知枚举值时的默认值测试

## 5. Prompt 编译与候选图快照

- [x] 5.1 (ai-workflow) 更新 `apps/api/app/prompt_compiler.py`，按项目风格、分镜格风格覆盖、角色 LoRA、必须出现内容、视觉焦点、镜头、画面描述和避免内容的优先级编译提示词
- [x] 5.2 (ai-workflow) 增加复杂度预算策略，使简单格压缩背景和装饰，特写格抑制全身和多人构图
- [x] 5.3 (ai-workflow) 增加黑白漫画与彩色插画两种漫画风格策略，并保持中文文字交给合成层处理
- [x] 5.4 (backend) 扩展 PromptSnapshot，保存格级作用、视觉焦点、必须出现内容、避免出现内容、镜头、复杂度和风格策略摘要
- [x] 5.5 (backend) 更新候选图详情与生成任务测试，确认新增 prompt 快照字段可复现和查看

## 6. 前端编辑与审阅

- [x] 6.1 (frontend) 在项目设置或脚本编辑界面展示并允许编辑项目漫画风格策略
- [x] 6.2 (frontend) 在脚本编辑界面展示并允许编辑页面功能、情绪状态、页尾钩子和页面风格备注
- [x] 6.3 (frontend) 在分镜格编辑区展示并允许编辑格级作用、视觉焦点、镜头、必须出现内容、避免出现内容、复杂度和分镜格风格覆盖
- [x] 6.4 (frontend) 在 refinement 审阅界面展示新增叙事元数据和非阻塞建议，并在接受前允许编辑
- [x] 6.5 (frontend) 在候选图或生成面板展示 prompt 编译依据摘要，帮助用户理解本次抽卡为什么这样生成

## 7. 验证与回归

- [x] 7.1 (backend) 运行故事规划、分镜细化、prompt 编译、候选图生成和项目持久化相关 API 测试
- [x] 7.2 (frontend) 运行 Web 单元测试，覆盖新增编辑控件和 refinement 审阅展示
- [x] 7.3 (frontend) 启动本地 API 和 Web，使用浏览器验证旧项目可打开、新增字段可编辑、候选图生成仍可启动
- [x] 7.4 (docs-spec) 运行 `openspec validate sample-guided-storyboard-style`、`npm test` 和 `npm run build:web`
