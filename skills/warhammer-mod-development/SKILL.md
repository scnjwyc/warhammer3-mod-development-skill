---
name: warhammer-mod-development
description: "开发和排查战锤3 MOD：DB/TSV、Lua、版本维护、离线回归、MCP 证据、内存与反汇编、法术、动作、外部模型与特效、角色创建、语音/Wwise、本地化和美术资源。TWUI 使用同包 warhammer-ui，WO4 整角色移植使用同包 warhammer-wo4-character-port。"
---

# 战锤3 MOD 开发

先读取目标项目的规则、当前源文件和 Pack 映射；按 [源文件与 Pack 工作流](references/pack-workflow.md) 完成交付。Agent 不启动游戏，游戏内验证由用户执行。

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
| 法术/战斗能力字段、目标与模板行差异 | [能力目标与精确比较](references/ability-targeting.md)、[法术 DB 专题](references/topics/战锤3法术相关DB字段说明.md)、[能力目标模板](references/character-creation/ability-targets.md) |
| 原版法术技能树 | [法术技能专题](references/topics/战锤3原版法术类角色技能整理.md) |
| 战役/战斗动作、坐骑挂点、飞行与移动射击 | [动作与挂点](references/animation-and-mounts.md)、[原版动作专题](references/topics/战锤3原版领主与英雄动作整理.md) |
| 外观缩放、战斗实体、共享引用与 LOD | [模型与战斗判定](references/model-and-collision.md) |
| 将外部模型、骨架、贴图和动作导入 Blender / Asset Editor | [外部模型与动画导入](references/external-model-animation-import.md) |
| 原作特效提取、材质/层级/时序、后台 AE 预览或多段近战 | [外部特效与接入](references/external-vfx-import.md) |
| 移植后颈部拉伸、受阻空跑、循环回跳、攻击不起手或击飞异常 | [外部角色运行判定](references/imported-character-runtime.md) |
| WO4 整角色移植、全部动作审核或皮肤目录 | [WO4 移植](../warhammer-wo4-character-port/SKILL.md) |
| 视频切音、独立角色语音、Wwise声库、无声、覆盖或大地图杂音 | [音频与角色语音](references/audio-voiceover.md) |
| 新建领主/英雄、无法入队、事务官行动 | [角色创建](references/character-creation/index.md) |
| XML 布局、Lua UIComponent、CCO、界面交互 | [UI](../warhammer-ui/SKILL.md) |
| LOC、术语、名称与效果描述 | [本地化](references/translation/index.md) |
| 图标、MOD 封面 | [美术](references/art/index.md) |
| 人物兵牌、横幅立绘、画风、换装头像 | [人物画像](references/character-portraits.md) |

## 实施

1. 确认用户指定的文件、日志和症状；新功能以设计和当前同类实现为基准。资料中的 `wyccc`、MOD 名和路径是实例，迁移规则见 [环境与项目结构](references/project_structure.md)。
2. 定位完整数据链，读取当前 schema 和同 key 的完整行。只改目标字段；增量覆盖不能把其余字段留空。数值 ID 核对字段类型范围与冲突。
3. 单位属性只引用当前原版 `unit_attributes` 的合法键；自定义属性组可组合原版键。战斗动画键、战役 `cam_*` 键和 RMV2 骨架分别验证，不按字符串猜配。
4. Lua 改动按实际生命周期初始化；运行 Lua 5.1 兼容语法检查，并按离线回归指南验证本次涉及的状态和边界。DB 核对列数、内部路径、引用和预期行数，模板复制用随包 `scripts/diff_row.py` 精确比较；LOC 核对转义与键；运行作用域化 `git diff --check`。
5. 把本次改动导入映射的源 Pack，保存前核对会话与条目集合。只有本次修改 DB 的目标 Pack 才运行 Error 诊断；仅改脚本、UI、LOC、图片或 DLL 时不额外调用 RPFM 回读、重开或扫描。报告静态检查、保存结果和留给用户的具体游戏复测步骤。

角色创建、本地化和美术已并入本技能的 `references/`，按表中对应入口读取，无需安装旧专项技能。修改玩家可见文本时，同时维护目标项目要求的中英文版本，保持键、占位符、标签和换行一致。

资料快照用于导航，当前游戏 schema、原版数据与用户明确设计决定最终取值。不要把案例数值、旧日志结论或编辑器预览当成当前游戏实测。

`scripts/` 路径相对本技能目录；工具可用绝对路径从任意目录运行。Python、Node.js 及可选分析库的要求见 [运行环境](references/project_structure.md)。
