# 删掉列注释后仍须保留的 DB 约束

表名、列序、字段类型和引用目标以当前导出和 schema 为准。下面只保留容易写错、且不能从列名直接看出来的约束。

## 战役组

`campaign_group_member_criteria_factions_tables` 中，每个 `member` 只能绑定一个 `faction`。同一 member 写多行时，引擎只采用第一行，其余派系被忽略。要覆盖多个派系，就为每个派系建立独立 member，再注册到同一个 group。

## 事件与两难载荷

- 两难载荷必须绑定 `choice_key`，否则选项没有奖励。
- `TEXT_DISPLAY` / `text_display` 只在界面展示文字，不会发放装备、单位或资源。实际发放使用会执行的 payload，或由 Lua 在对应成功事件后发放。

## 池资源

- 新资源必须在 `pooled_resource_factor_junctions_tables` 中至少绑定一个 factor，否则无法增减。
- `cm:faction_add_pooled_resource` 使用的 factor 也必须已经绑到该资源，否则加值无效。
- `resource_cost_pooled_resource_junctions_tables.pooled_resource_factor` 引用 `pooled_resource_factor_junctions_tables.unique_id`，不是 `pooled_resource_factors.key`。同名值会掩盖这个错误。

## 装备

`cm:add_ancillary_to_faction` 要求 key 已在 `ancillaries_tables` 注册，否则静默失败。复制原版装备必须使用新 key，并完整登记主表。

## 建筑与能力挂载

- 建筑效果直接写 `building_effects_junction_tables`，不经过 `effect_bundles_to_effects_junctions_tables`。
- 单位直接挂能力的表名是 `land_units_to_unit_abilites_junctions_tables`。原版拼写是 `abilites`，不要改成正确拼写后找不到表。

## 自定义战斗权限（防重复兵牌）

`units_custom_battle_permissions_tables` 控制单位在自定义战斗选兵栏的可见性。战锤 3 自定义战斗按 `units_to_groupings_military_permissions_tables` 的军阵分组展示单位，**不是**按战役子派系分栏：

- **同一 `unit`（含每个独立坐骑变体）在同一自定义战斗军阵内只登记 1 行**，选取该阵营的一个代表派系即可。
- **禁止**把战役中所有可招募子派系列表直接复制到 `units_custom_battle_permissions_tables`；写多行会导致自定义战斗界面出现多张重复兵牌。
- 多子派系战役招募资格写在 `building_units_allowed_tables` / `faction_agent_permitted_subtypes_tables`；只有确需跨多个独立自定义战斗军阵开放时，才为每个目标军阵各写 1 个代表派系。
- 新增或修改单位 DB 后，导入 Pack 前必须按 `unit` 统计 `units_custom_battle_permissions_tables` 行数，确认无同军阵重复。

效果 junction 的列序和引用目标见 [效果系统职责](effects_and_bundles.md)。容量、禁用和旗帜链见 [场景配方](db-scenarios.md)。
