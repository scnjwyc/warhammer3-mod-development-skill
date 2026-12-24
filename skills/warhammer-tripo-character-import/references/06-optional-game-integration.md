# 用户要求时：游戏接入、角色身份与 Pack

本分支描述接入要求，桔梗案例没有完成此分支，也没有游戏实测。用户以 AE 为终点时跳过。新增角色、替换已有外观、制作独立覆盖补丁是不同目标，从用户指令决定；不借建模任务扩写技能、数值、兵牌和发布。

## 最小接线

自定义或替换动作表时，执行[全槽完整性检查](08-animation-slot-completeness.md)：攻击、转向、移动与反应状态按实际片段用途核对，追当前和旧待机来源；同步生成器、BIN/ANIMPACK及完整预览。只检查普攻或AE摆姿不能作为全动作通过。

先对照同类成功角色，从实际 schema 追踪，而非复制一套角色改名字：

```text
战斗单位/人物 → variant → variantmeshdefinition → wsmodel → RMV2 + material → DDS
战役角色 → agent_uniform/art-set/art → campaign variant/模型与骨架
动画身份 → 正确战斗/战役 fragment → slot → anim + meta + sound
```

战斗、战役、步行、坐骑分别检查。战役用同名武器不代表可以复用战斗动作链；活动模型骨架、角色动作集和道具挂点一起对照。只修改 DB 某个 skeleton/weapon 字段不足以证明兼容。

保留原武器挂点的语义；按实际 VMD slot/attach_point 和 metadata 验证。不要把“加隐形 head 槽”或 `auto_generate=false` 当所有角色的通用修复。检查角色实际生成方式：普通事务官、unique agent、领主与脚本抽取有不同构造要求，必须与现有创建机制一致。新单位写入 `units_custom_battle_permissions_tables` 时，同一 `unit` 在同军阵只留 1 个代表派系行，禁止枚举战役子派系以免自定义战斗出现重复兵牌。

多外观需要 Variant Selector 注册、model override 持久化，以及每个 art set 对应的 portrait settings/图片；即使单外观，目标项目要求注册也应遵守。撤销旧坐骑/身份时保留存档引用兼容数据。此分支可继续读取同包内的 [角色创建](../../warhammer-mod-development/references/character-creation/index.md)。

## 本地源文件与映射 Pack

在采用本工作区规范的项目中，本地源文件是唯一修改入口；先读当前内容、改源文件，再同步 Pack。解析 项目的 Pack 映射表，只写映射到当前 MOD 的目标；缺映射时先登记目标并解决真实路径，不能猜路径写入。

RPFM MCP 可用时优先使用。需要写 Pack 且本机服务未监听时，可按项目规则后台启动本机 RPFM server。保持目标 Pack 和原版只读诊断依赖分离；导入前后检查真实 pack_key 和路径，不将依赖资源全量塞入补丁。

导入本次修改的资产/脚本/图片走 add_packed_files，DB/Loc TSV 走 import_tsv，保存前核对 list_open_packs/open_pack_info。只修改资产、脚本、Loc 或图片时，不运行 DB 诊断，也不为了额外验收重开扫描 Pack；本次修改 DB 的目标 Pack 才在保存后做 Error 诊断。逐目标判断，别把一份 Pack 的 DB 变更扩大到所有 Pack。

新增玩家可见文案时，按项目规则同步英文合集与键、占位符、优先级。若用户只改发色，不顺手引入文本或 DB。AE 预览 hook/转换器属于开发工具，不是游戏运行时 DLL，不应嵌入 MOD；以后真正增加运行时 DLL 时，另按项目登记与适配流程处理。

## 最终证据

资产回读、AE 预览、Pack 保存收据和用户游戏实测分开。用户自行打开游戏测试；Agent 分析其实际日志与反馈。只报告当前能证明的状态，不把静态接线成功写成角色能正常招募、入队或战斗。

发布工坊/上传新版本需要本次明确授权。旧版本曾允许上传，不表示本轮本地修复也已获发布授权。
