# 漫画半自动工作流探索记录

日期：2026-06-09

## 项目目标

本项目要做一个本地优先的半自动漫画生产工作流。用户输入小说或点子后，系统先生成可编辑的漫画脚本，再按页拆成多个 panel，针对每个 panel 生成多张候选图，由用户逐格选择，最后排版成带中文对白气泡的漫画页。

第一期目标是做到“点子/小说 -> 可编辑分镜 -> 每格多候选生成 -> 用户选择 -> 单格局部重绘 -> 页面导出”。角色一致性增强和自动 LoRA 训练先预留接口，不作为第一期强交付。

## 本地工作区现状

- 当前目录：`/Users/mentianlu/Code/uma_manga`
- 目录为空。
- 当前目录还不是 git 仓库。
- `node` 可用：v26.0.0。
- `npm` 可用：11.12.1。
- `python` 命令不可用，但 `python3` 可用：Python 3.9.6。

## 用户约束

- 面向普通用户，未来可能分发。
- 第一版质量优先，其次是可控性、自动化、可扩展性，部署简单性排在后面。
- 本地 Windows + RTX 4070 Ti 是核心运行环境。
- 图像主路线是 ComfyUI + NoobAI-XL。
- 需要支持角色 LoRA、画风 LoRA、用户手动填写 trigger words 和推荐权重。
- 每页使用多个 panel，AI 选择模板，用户可切换模板。
- 每个 panel 生成 N 张候选，用户逐格选。
- 局部重绘粒度为单个 panel。
- 需要日漫风格气泡、旁白框、竖排中文。

## 关键外部调研结论

### ComfyUI 接入

ComfyUI 本身适合作为第一期图像后端。官方文档列出了本地服务 API，包括：

- `POST /prompt`：提交 workflow 到执行队列，返回 `prompt_id`。
- `GET /history/{prompt_id}`：查询结果。
- `POST /upload/image`：上传输入图。
- `POST /upload/mask`：上传 mask。
- `GET /object_info`：获取节点类型信息。
- `GET /models/{folder}`：获取模型列表。
- `GET /system_stats`：获取设备、VRAM 等信息。

来源：[ComfyUI Server API Routes](https://docs.comfy.org/development/comfyui-server/comms_routes)

这说明项目可以不嵌入 ComfyUI，而是做一个“编排层”：

1. 管理项目、脚本、角色资产、候选图。
2. 根据模板填充 ComfyUI API workflow。
3. 调用 ComfyUI 队列。
4. 收集生成结果并绑定到 panel。

### LoRA 与多 LoRA

ComfyUI 的 `LoraLoader` 支持从 LoRA 目录加载模型，可以链式加载多个 LoRA，并分别设置 `strength_model` 和 `strength_clip`。这适合第一期做“项目资产 -> workflow 参数注入”。

来源：[ComfyUI LoraLoader 文档](https://docs.comfy.org/built-in-nodes/LoraLoader)

多角色同框时，单纯把所有角色 LoRA 全局叠加容易互相污染。ComfyUI 目前已经支持 LoRA / model weights 的 masking 和 scheduling；可以通过 hooks、conditioning mask、condition combine 把 LoRA 影响限制在区域内。

来源：[ComfyUI Blog: Masking and Scheduling LoRA and Model Weights](https://blog.comfy.org/p/masking-and-scheduling-lora-and-model-weights)

第一期建议：

- 单角色 panel：普通链式 LoRA。
- 多角色 panel：先支持简单区域 prompt 配置和左/中/右区域 mask。
- 高级区域 LoRA：作为高级 workflow 模板能力，不在第一版 UI 里做复杂自由编辑。

可选扩展：

- `comfyui-prompt-control` 提供 prompt scheduling、LoRA scheduling、regional prompting 等能力，但它是第三方节点，且许可证是 GPL-3.0，需要谨慎决定是否作为默认依赖。
- 来源：[asagi4/comfyui-prompt-control](https://github.com/asagi4/comfyui-prompt-control)

### Inpaint

ComfyUI 官方 inpainting workflow 依赖输入图和 mask，适合实现单 panel 局部重绘。对本项目来说，应在 WebUI 中用画笔生成 panel mask，上传给 ComfyUI，调用 inpaint workflow，生成新的候选版本。

来源：[ComfyUI Inpainting Workflow](https://docs.comfy.org/tutorials/basic/inpaint)

### NoobAI-XL / NAI-XL

NoobAI-XL 是 SDXL 架构的二次元图像模型，偏 Danbooru/tag prompt 工作流。SeaArt 文档建议使用质量 tag、审美 tag、角色名/作品名、artist tag 和通用 tag，并给出常见参数：

- Sampler：Euler / Euler a。
- Steps：28-40。
- CFG：3.5-5.5。
- 常见分辨率包括 1024x1024、832x1216、1216x832 等。
- prompt 建议用短语和逗号分隔。

来源：[SeaArt NOOBAI XL Guide](https://docs.seaart.ai/guide-1/6-permanent-events/high-quality-models-recommendation/noobai-xl)

因此第一期不应强依赖自然语言直出。更稳的路线是：

1. LLM 产出自然语言 panel 描述。
2. Prompt compiler 把自然语言编译为 NoobAI-XL tag prompt。
3. 用户可以看到并编辑自然语言，也可以展开高级 tag prompt。

### Z-Image Turbo

Z-Image 值得作为后续模型后端，但不建议第一期替代 NoobAI-XL：

- Hugging Face Diffusers 已有 Z-Image pipeline，支持 text-to-image、image-to-image、inpaint 参数形态。
- 文档中 `negative_prompt` 在 guidance 不启用时会被忽略。
- 社区反馈显示 Z-Image Turbo 的 LoRA 支持和 workflow 匹配仍有坑，尤其是训练/推理一致性、loader、采样参数。

来源：

- [Hugging Face Diffusers Z-Image 文档](https://huggingface.co/docs/diffusers/api/pipelines/z_image)
- [Hugging Face Forum: About training LoRA for Z Image Turbo](https://discuss.huggingface.co/t/about-traning-lora-for-z-image-turbo/173911)

建议把 Z-Image Turbo 放入“模型后端适配层”设计里，但第一期默认后端仍为 ComfyUI + NoobAI-XL。

### 中文竖排与气泡

扩散模型生成中文文字不稳定，尤其不适合漫画对白。中文应由排版层叠加。

浏览器端可以用 CSS `writing-mode: vertical-rl` 实现 CJK 竖排文字。MDN 文档说明 `writing-mode` 控制文本水平/垂直排布，`vertical-rl` 可以实现竖排、列从右向左推进。

来源：[MDN writing-mode](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/writing-mode)

气泡和页面编辑建议使用浏览器 canvas/SVG 编辑器：

- Konva 提供可拖拽、变形、分层、序列化的 2D canvas 对象模型，并有 React 集成。
- Comical-JS 可显示和编辑漫画气泡，但文本内容由宿主应用负责，适合作为气泡形状参考或可选组件。

来源：

- [Konva Getting Started](https://konvajs.org/docs/index.html)
- [BloomBooks/comical-js](https://github.com/BloomBooks/comical-js)

第一期建议用 React + Konva 自己实现有限的气泡/旁白/竖排文字对象，而不是直接绑定复杂第三方漫画编辑器。

## 主要技术判断

### 逐 panel 生成，而不是整页一次生成

采用“逐 panel 生成图像 + 程序排版 + 程序加字”。

理由：

- 中文对白由排版层保证质量。
- 多格漫画的一次性生成容易出现格子边界和叙事顺序混乱。
- 每格候选选择更符合用户要求。
- 单格 inpaint 更稳定。
- 后续仍能增加“整页实验生成”高级模式。

### Prompt compiler 是核心模块

系统内部要保存两层提示信息：

- `visual_brief`：自然语言画面描述，用户主要编辑它。
- `compiled_prompt`：面向具体图像后端的 tags / prompt / negative prompt / LoRA 注入结果。

同一个 panel 可以根据不同后端编译成不同形式：

- NoobAI-XL：Danbooru/tag prompt。
- Z-Image：自然语言 prompt。
- 未来其他模型：独立 adapter。

### Workflow adapter 不直接绑定固定 ComfyUI 图

ComfyUI 接入要支持两种模式：

- 内置默认 workflow 模板：txt2img、inpaint、区域 prompt。
- 用户导入 workflow API JSON：系统通过参数映射把 prompt、seed、width、height、LoRA、输入图、mask 注入指定节点。

这样能兼容用户已有 ComfyUI 习惯。

## 第一版不做的事

- 不自动训练角色 LoRA。
- 不保证跨全书角色一致性，只做资产/提示词层的基础约束。
- 不做自由拖拽 panel 切割，只做模板选择。
- 不做整页扩散生成。
- 不把中文文字交给图像模型生成。
- 不默认依赖第三方 GPL 节点。

## 风险

1. 多角色 LoRA 互相污染：第一期通过 panel 角色列表、LoRA 权重、区域模板缓解，但不能完全解决。
2. NoobAI-XL prompt 编译质量：需要建立 tag 字典、负面词模板、模型 preset，并允许用户编辑。
3. ComfyUI workflow 差异：必须把参数映射做成 UI 可配置，不能写死节点编号。
4. 竖排文字细节：标点挤压、禁则处理、字体选择会影响观感，第一期先做到可读和可编辑。
5. 普通用户部署：训练 LoRA、ComfyUI、模型文件都很重，第一期应先面向懂基础 AI 绘图的用户，后续再做一键安装器。

