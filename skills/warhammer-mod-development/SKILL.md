---
name: warhammer-mod-development
description: "开发和排查战锤3 MOD：DB/TSV、Lua、版本维护、离线回归、MCP 证据、内存与反汇编、法术、动作、外部模型与特效、Unity 资源与载具、角色创建、语音/Wwise、贴图和 RMV2。TWUI、光荣游戏整角色移植、Tripo／AI 人物模型导入、本地化、美术、文案和战役大地图分别使用同包对应独立技能。"
---

# 战锤3 MOD 开发

每次导入、替换或重新导出攻击动作，都必须在接入正式游戏资源后逐招验收。 执行[攻击动作导入后的逐招验收](references/imported-attack-acceptance.md)，并交付逐招结果。

先读取目标项目的规则、当前源文件和 Pack 映射；按 [源文件与 Pack 工作流](references/pack-workflow.md) 完成交付。Agent 不启动游戏，游戏内验证由用户执行。当前导出和 schema 优先于本包里的历史目录。

## 高发脚本错误：WH3 的 `string.find` 不是标准 Lua 实现

禁止在 WH3 脚本里用 `text:find(needle, 1, true)` 或四参数 `string.find`。CA 替换的 `string.find(subject, needle[, start])` 只接受 2～3 个参数，按字面量搜索；冒号调用会把 `text` 隐式算作第一个参数。需要第四参数 `plain` 或 Lua 模式时，使用原始接口：

```lua
local find_text = string.find_lua or string.find
local found = find_text(text, needle, 1, true) ~= nil
```

不要改写全局 `string.find`。标准 Lua 测试可能让错误调用通过。细节见 [CA 字符串接口](references/ca-string-api.md)。

## 高发脚本错误：WH3 的 `math.huge` 可能为 `nil`

战役 Lua 中已实测 `math.huge` 为 `nil`。求最近/最远或最小/最大值时，用首个有效值初始化极值，并在离线 Lua 5.1 测试中移除 `math.huge` 验证实际入口，详见 [Lua 离线测试](references/lua-offline-testing.md#模拟-wh3-缺失的标准库成员)。

## 按任务读取

| 任务 | 资料 |
|---|---|
| 修改共享判定、跨 Lua/DB/UI 行为，核对结论与未知项 | [改动影响与证据](references/development-workflow.md) |
| 游戏更新、模板过期、schema 或数据漂移 | [版本指纹与审计](references/version-maintenance.md) |
| 新增/修改 DLL、共享原生组件或游戏 EXE 更新 | [DLL 登记与兼容维护](references/dll-maintenance.md) |
| 编辑 DB、补丁行、字段类型、导入异常 | [TSV 格式](references/tsv_format.md)、[命名](references/naming_conventions.md) |
| 查表用途、引用关系、实现某项机制 | [DB 索引](references/db_index.md)，再进入对应领域文档 |
| unit set、真实容量、招募、旗帜与事件奖励 | [场景化 DB 配方](references/db-scenarios.md)、[效果链](references/effects_and_bundles.md) |
| Lua 监听、初始化、存档、API | [Lua 约定与示例](references/lua_api.md) |
| Lua 函数/回调重排、首次触发 nil、同名局部变量与闭包状态 | [Lua 作用域陷阱](references/lua-scope-pitfalls.md) |
| 状态、队列、事件/延迟、保存恢复与 UI/CCO 回归 | [Lua 离线测试](references/lua-offline-testing.md)；字符串搜索同时核对 [CA 契约](references/ca-string-api.md) |
| 脚本未生效、战斗目标/伤害异常 | [日志与战斗能力排查](references/debugging.md) |
| MCP 结果、游戏状态快照、运行时接口查询 | [Warhammer MCP 证据工作流](references/wh3-mcp-workflow.md) |
| 原生引擎、内存镜像、xref、调用链与字段写入研究 | [运行时内存与反汇编](references/runtime-memory-analysis.md) |
| 法术/战斗能力字段、目标与模板行差异 | [能力目标与精确比较](references/ability-targeting.md)、[能力目标模板](references/character-creation/ability-targets.md)。旧观察见 [能力坑](references/ability-pitfalls.md)，用前对照当前导出 |
| 原版法术名、动作名或表字段 | 查当前游戏导出和本地化。包内 `references/topics/` 只是历史目录，不能代替当前导出 |
| 战役/战斗动作、坐骑挂点、飞行与移动射击 | [动作与挂点](references/animation-and-mounts.md) |
| 新建/导入/重建自定义角色，或转向/追击/跳劈罚站 | [全槽完整性与待机占位](references/animation-slot-completeness.md)：逐实际槽与状态核对片段语义、生成器和容器 |
| 外观缩放、战斗实体、共享引用与 LOD | [模型与战斗判定](references/model-and-collision.md) |
| Unity / 断箭资源定位、跨文件引用、prefab 层级与网格/材质导出 | [Unity 资源提取](references/external-unity-asset-extraction.md) |
| 将外部模型、骨架、贴图和动作导入 Blender / Asset Editor | [外部模型与动画导入](references/external-model-animation-import.md) |
| 无可靠骨架的 Tripo／AI 人物模型从零绑骨刷权重、头身拼接、盔甲刚性与手袖形变检查、GLB 转 RMV2 与后台 AE 预览 | [Tripo 角色导入战锤3](../warhammer-tripo-character-import/SKILL.md) |
| 导入模型分区减面、透明发片保护与多级 LOD 预算验收 | [导入模型减面与 LOD 验收](references/model-lod-optimization.md) |
| 外部载具、多炮塔自主索敌、器械读条崩溃、履带车轮、选弹或实际车速异常 | [载具制作与排错](references/articulated-vehicles.md)；`scripts/audit_vehicle.py` |
| 战舰世界/WoWS 大和号、外部战舰、飞行战舰、多炮塔与原作音效的整合复盘 | [大和号移植坑位清单](references/yamato-port-lessons.md) |
| 原作特效提取、材质/层级/时序、后台 AE 预览或多段近战 | [外部特效与接入](references/external-vfx-import.md) |
| 原创/移植战斗特效制作、沙箱回读预览、实机缺失与环形落点排查 | [特效制作与验收](references/vfx-production/index.md)、[特效美术判断](references/vfx-art-direction.md) |
| 移植后颈部拉伸、受阻空跑、循环回跳、攻击不起手或击飞异常 | [外部角色运行判定](references/imported-character-runtime.md)、[角色移植故障复盘](references/character-port-failure-patterns.md) |
| 移植攻击起手资格、CORRIDOR 中点、真实命中与纯物理击飞 | [起手资格与真实命中](references/melee-contact-eligibility.md) |
| 外部角色钻地／下沉、攻击位移回跳、合成收招回原点；交付前预防检查 | [高度与落点验收](references/grounding-and-root-motion.md) |
| 光荣游戏整角色移植、全部动作审核或皮肤目录 | [光荣角色移植](../warhammer-koei-character-port/SKILL.md) |
| 视频切音、角色语音、车辆／炮击音效、Wwise事件登记、无声／覆盖或大地图杂音 | [音频与角色语音](references/audio-voiceover.md) |
| 新建领主/英雄、无法入队、事务官行动 | [角色创建](references/character-creation/index.md) |
| XML 布局、Lua UIComponent、CCO、界面交互 | [UI](../warhammer-ui/SKILL.md) |
| LOC、术语、名称与效果描述 | [本地化](../warhammer-mod-translation/SKILL.md)、[效果文本规范](../warhammer-mod-translation/references/effect-text.md) |
| 图标、普通兵牌、MOD 封面 | [美术](../warhammer-mod-art/SKILL.md)、[普通单位兵牌](../warhammer-mod-art/references/unit-cards.md) |
| 人物兵牌、横幅立绘、画风、换装头像 | [人物画像](references/character-portraits.md) |
| 事件、技能和装备背景文案 | [文案](../warhammer-mod-copywriting/SKILL.md) |
| 战役大地图、城址与行省、城郊构图、道路水系、寻路与开局编译 | [战役大地图](../warhammer-campaign-map/SKILL.md) |
| DDS 发灰、发白、BC6H 误用或贴图回滚 | [角色贴图](references/character-textures/index.md)；`scripts/textures/` |
| 手指扭曲、模型拉伸、RMV2 与真实动作不匹配，或保留原身体用原版动作驱动专属骨架 | [RMV2 骨架修复](references/rmv2-skeleton/index.md) |
| 战役组一对一、展示载荷不发奖、池资源或装备静默失败 | [DB 约束](references/db-constraints.md) |
| 五行罗盘冷却或立即改向 | [罗盘冷却旧调查](references/compass-cooldown.md)，用前重查 |

## 实施

1. 确认用户指定的文件、日志和症状；新功能以设计和当前同类实现为基准。资料中的 `wyccc`、MOD 名和路径是实例，迁移规则见 [环境与项目结构](references/project_structure.md)。
2. 定位完整数据链，读取当前 schema 和同 key 的完整行。只改目标字段；增量覆盖不能把其余字段留空。数值 ID 核对字段类型范围与冲突。
3. 单位属性只引用当前原版 `unit_attributes` 的合法键；自定义属性组可组合原版键。战斗动画键、战役 `cam_*` 键和 RMV2 骨架分别验证，不按字符串猜配。
4. Lua 改动按实际生命周期初始化；运行 Lua 5.1 兼容语法检查，并按离线回归指南验证本次涉及的状态和边界。DB 核对列数、内部路径、引用和预期行数，模板复制用随包 `scripts/diff_row.py` 精确比较；LOC 核对转义与键；运行作用域化 `git diff --check`。
5. 把本次改动导入映射的源 Pack，保存前核对会话与条目集合。只有本次修改 DB 的目标 Pack 才运行 Error 诊断；仅改脚本、UI、LOC、图片或 DLL 时不额外调用 RPFM 回读、重开或扫描。报告静态检查、保存结果和留给用户的具体游戏复测步骤。

角色创建、贴图批处理和 RMV2 修复已并入本技能的 `references/`，按表中对应入口读取；本地化、美术、文案、战役大地图、UI、光荣角色移植和 Tripo 角色导入均作为同包独立技能提供。修改玩家可见文本时，同时维护目标项目要求的中英文版本，保持键、占位符、标签和换行一致。

资料快照用于导航，当前游戏 schema、原版数据与用户明确设计决定最终取值。不要把案例数值、旧日志结论或编辑器预览当成当前游戏实测。

`scripts/` 路径相对本技能目录；工具可用绝对路径从任意目录运行。Python、Node.js 及可选分析库的要求见 [运行环境](references/project_structure.md)。
