# storyboard-refinement Specification

## Purpose
定义分镜细化能力：在已有漫画项目页面或单个分镜格基础上，通过本地大模型生成更细颗粒度、可审阅、可编辑、可接受或放弃的候选分镜，并把建议作为非阻塞辅助信息融入后续逐格出图流程。

## Requirements
### Requirement: 分镜细化请求
系统 MUST 支持用户对已有项目页面或单个分镜格请求分镜细化，并生成可审阅的 refinement 草稿。

#### Scenario: 细化整页分镜
- **WHEN** 用户对一个项目页面请求分镜细化
- **THEN** 系统生成 refinement 草稿，包含来源项目、来源页面、候选分镜格列表和建议列表

#### Scenario: 细化单个分镜格
- **WHEN** 用户对一个已有分镜格请求分镜细化
- **THEN** 系统生成 refinement 草稿，候选分镜格用于替换该来源分镜格

#### Scenario: 大模型不可用
- **WHEN** 用户请求分镜细化且已配置的大模型不可访问
- **THEN** 系统返回可恢复错误
- **AND** 系统不覆盖当前项目页面或分镜格

### Requirement: 细颗粒度分镜候选
系统 MUST 引导分镜细化结果优先拆分动作、反应、沉默和对白，使候选分镜更适合漫画拍版和逐格出图。

#### Scenario: 双人对白拆分建议
- **WHEN** 来源分镜格包含两名角色的连续对白
- **THEN** refinement 候选可以将其拆成多个分镜格，分别表达发言、反应和回应

#### Scenario: 动作过程拆分建议
- **WHEN** 来源分镜格描述一个连续动作过程
- **THEN** refinement 候选可以将动作拆成起手、细节、结果或反应分镜

#### Scenario: 无对白反应格
- **WHEN** 来源剧情存在情绪变化或悬疑铺垫
- **THEN** refinement 候选可以加入无对白反应格或物件特写格

### Requirement: 软建议器
系统 MUST 为 refinement 草稿提供非阻塞分镜建议，建议不得阻止用户保存、接受、生成候选图或继续编辑。

#### Scenario: 对白密度提示
- **WHEN** 一个分镜格包含较长对白或多名说话人
- **THEN** 系统提供对白密度建议和可选拆分说明
- **AND** 系统允许用户保留原分镜

#### Scenario: 画面复杂度提示
- **WHEN** 一个分镜格包含多个主体、复杂背景或多个动作
- **THEN** 系统提供出图风险或画面简化建议
- **AND** 系统允许用户继续使用该分镜生成候选图

#### Scenario: 例外保留
- **WHEN** 用户选择保留被建议器标记的复杂分镜
- **THEN** 系统保留该分镜内容
- **AND** 系统不得因建议未采纳而阻塞后续流程

### Requirement: 画面简化候选
系统 MUST 为细化候选分镜提供面向出图的简单画面描述候选。

#### Scenario: 简化动作画面
- **WHEN** refinement 候选分镜描述一个动作
- **THEN** 系统提供包含主要角色、主要动作、镜头和必要背景的简单画面描述

#### Scenario: 限制非必要装饰
- **WHEN** 来源画面包含多个非剧情必要装饰物
- **THEN** 系统的简单画面描述可以省略非必要装饰物
- **AND** 系统保留用户手动补回装饰物的能力

### Requirement: Refinement 草稿持久化
系统 MUST 将 refinement 草稿和用户处理状态持久化到本地存储。

#### Scenario: 读取 refinement 草稿
- **WHEN** 用户重新打开项目并查看分镜细化记录
- **THEN** 系统返回已保存的 refinement 草稿、候选分镜格、建议和状态

#### Scenario: 放弃 refinement 草稿
- **WHEN** 用户放弃一个 refinement 草稿
- **THEN** 系统将草稿标记为已放弃
- **AND** 系统不修改来源项目页面或分镜格

### Requirement: Refinement 候选编辑
系统 MUST 允许用户在接受 refinement 前编辑候选分镜文本。

#### Scenario: 编辑候选分镜
- **WHEN** 用户修改 refinement 候选分镜的节拍、画面描述、对白草稿或角色引用
- **THEN** 系统保存修改后的 refinement 草稿
- **AND** 系统不修改来源项目页面或分镜格

#### Scenario: 接受已编辑候选
- **WHEN** 用户接受一个已编辑的 refinement 草稿
- **THEN** 系统将最新保存的候选分镜写回项目

### Requirement: 接受 refinement 结果
系统 MUST 允许用户显式接受 refinement 候选，并将候选分镜写回项目。

#### Scenario: 接受整页细化
- **WHEN** 用户接受整页 refinement
- **THEN** 系统用 refinement 候选分镜替换该页面的分镜格列表
- **AND** 系统按候选顺序保存新的分镜格 index

#### Scenario: 接受单格细化
- **WHEN** 用户接受单个分镜格 refinement
- **THEN** 系统用 refinement 候选分镜替换来源分镜格
- **AND** 系统保持页面中其他分镜格的相对顺序

#### Scenario: 接受后状态记录
- **WHEN** refinement 被接受
- **THEN** 系统将 refinement 状态标记为已接受
- **AND** 系统保存更新后的项目

#### Scenario: 接受后候选图处理
- **WHEN** refinement 接受导致已有分镜格被替换
- **THEN** 新分镜格不继承被替换分镜格的选中候选图
- **AND** 系统保留旧候选图资产和记录用于历史回溯

#### Scenario: 接受后页面合成状态处理
- **WHEN** refinement 接受导致页面合成状态引用的分镜格不存在
- **THEN** 系统重置该页面的合成状态
- **AND** 后续读取页面合成状态时基于新的分镜格生成默认状态

### Requirement: 前端审阅入口
系统 MUST 在项目编辑界面提供分镜细化入口和 refinement 审阅操作。

#### Scenario: 页面细化入口
- **WHEN** 用户查看项目页面
- **THEN** 用户可以从该页面触发整页分镜细化

#### Scenario: 分镜格细化入口
- **WHEN** 用户查看单个分镜格
- **THEN** 用户可以从该分镜格触发局部细化

#### Scenario: 审阅 refinement
- **WHEN** refinement 草稿生成成功
- **THEN** 前端展示原内容、候选分镜、建议标签、候选编辑入口以及接受和放弃操作

### Requirement: 样例规则驱动的分镜细化
系统 MUST 在分镜细化时使用本地 guidance pack，为候选分镜提供漫画页节奏、格级作用和视觉任务建议。

#### Scenario: 页面细化使用样例规则
- **WHEN** 用户对整页请求分镜细化
- **THEN** 系统基于页面功能、情绪状态、页尾钩子和现有分镜生成候选分镜
- **AND** 候选分镜包含格级作用、视觉焦点、镜头、必须出现内容、避免出现内容和复杂度建议

#### Scenario: 单格细化使用样例规则
- **WHEN** 用户对单个复杂分镜格请求细化
- **THEN** 系统可以将其拆成动作、反应、沉默、物件特写、空景或对白分镜
- **AND** 系统保留用户接受或放弃该细化结果的能力

### Requirement: 非阻塞复杂度建议
系统 MUST 为分镜细化结果提供非阻塞复杂度建议，帮助用户判断哪些格可能影响出图精确性。

#### Scenario: 标记复杂画面
- **WHEN** 候选分镜包含多个主体、多个动作、复杂背景或多段对白
- **THEN** 系统提供复杂度建议和可选简化说明
- **AND** 系统允许用户继续保留该候选分镜

#### Scenario: 建议拆分而不强制拆分
- **WHEN** 来源分镜格包含连续动作或双人连续对白
- **THEN** 系统可以建议拆成多个分镜格
- **AND** 用户可以保留原分镜格并继续生成候选图

#### Scenario: 建议空景或停顿格
- **WHEN** 来源剧情需要表现时间流逝、情绪停顿或缺席感
- **THEN** 系统可以建议加入空景、背影、手机、道具或沉默格
- **AND** 用户可以删除或改写这些建议格

### Requirement: 视觉任务重写
系统 MUST 允许 refinement 草稿把分镜格画面描述重写为更简单、可出图的视觉任务。

#### Scenario: 提取必须出现内容
- **WHEN** refinement 候选分镜描述关键动作或关键道具
- **THEN** 系统将主体、动作、道具或视角写入必须出现内容
- **AND** 后续 prompt 编译可以优先使用这些内容

#### Scenario: 提取避免出现内容
- **WHEN** 来源画面包含会干扰主体动作的装饰、文字或额外角色
- **THEN** 系统可以把这些内容写入避免出现内容
- **AND** 用户可以编辑或清空避免出现内容

#### Scenario: 降低细枝末节
- **WHEN** 来源分镜格画面描述过长
- **THEN** refinement 候选可以生成更短的视觉焦点和简洁画面描述
- **AND** 系统保留原始文字供用户对照

### Requirement: Refinement 元数据编辑
系统 MUST 允许用户在接受 refinement 前编辑候选分镜的叙事元数据。

#### Scenario: 编辑格级作用
- **WHEN** 用户修改候选分镜的格级作用、视觉焦点、镜头、必须出现内容、避免出现内容或复杂度
- **THEN** 系统保存修改后的 refinement 草稿
- **AND** 系统不修改来源项目页面或分镜格

#### Scenario: 接受元数据
- **WHEN** 用户接受包含叙事元数据的 refinement 草稿
- **THEN** 系统将候选分镜文本和叙事元数据一并写回项目

### Requirement: 样例细化测试
系统 MUST 提供样例驱动分镜细化的测试用例。

#### Scenario: 对白拆成发言和反应
- **WHEN** 测试输入包含两名角色连续对白的复杂分镜格
- **THEN** refinement 候选可以拆成发言格、反应格和回应格
- **AND** 候选分镜包含非阻塞建议

#### Scenario: 心理活动转视觉链
- **WHEN** 测试输入包含角色想念、嫉妒或误会等心理活动
- **THEN** refinement 候选可以使用眼神、手部、脚步、手机、空景或沉默格表达
