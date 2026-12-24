## Variant Selector 兼容（使用此依赖的项目）

- **目标项目已使用 Variant Selector 或明确要求接入时，为所有新角色执行本节。** 它是玩家 MOD 的可选运行时依赖，不是阅读本技能的前提；未使用它的项目按当前设计决定是否接入。新角色完成 DB 链后，在该 MOD 的 `marthvs/mod/` 下添加或更新注册 Lua，使用 `return { [subtype_key] = { art_set_id, ... } }` 注册角色的主 `art_set`。
- 单套外观也必须登记；这样 Variant Selector 能在模型刷新、读档重建或手动重新套用时明确恢复该角色的外观。不能因为“没有可切换的第二套外观”而跳过注册。
- 多套外观必须把全部可用 `art_set` 按稳定顺序登记，并额外检查每套外观的 `variants`、`agent_uniforms`、`campaign_character_art_sets`、`campaign_character_arts` 和对应的 `portrait_settings` 条目；需要跨会话保留选择时，同时提供该角色的持久化切换脚本。
- 验收以“每个新角色 subtype 都能在注册表找到，且每个注册的 art-set 在 DB 与 portrait settings 中有对应链”为完成条件；修改 Lua 后运行语法检查，再把该文件导入映射的源 Pack 并保存。仅改 Lua/头像资源时不追加 Pack 回读、重开或诊断；本次同时修改 DB 的目标 Pack 才扫描 Error。

## 美术与模型资源清单

- 模型链：`variants_tables.variant_filename` → variantmeshdefinition → `.wsmodel` → `.rigid_model_v2` + materials + 贴图。模型制作不在本技能范围。
- 每角色 PNG（绘制与验收规范见 [美术资源](../../../warhammer-mod-art/SKILL.md)）：
  - `ui/units/icons/<key>.png` + `ui/portraits/units/no_culture/<key>.png`（60×130 兵牌，两处同步）
  - `ui/units/infopics/<key>.png`
  - `ui/portraits/portholes/no_culture/<key>.png`（尺寸量目标 MOD 同槽位参考图）+ portrait_settings 为**每个 art set** 登记映射
  - `ui/battle ui/ability_icons/`（主动 59×59 / 被动 38×38）与 `ui/campaign ui/skills/`（技能树图标）

## 本地化清单

每角色一个 loc 文件（三列 `key\ttext\ttooltip`）。常见键前缀：

- `land_units_onscreen_name_<key>`、`names_name_<id>`
- `agent_subtypes_onscreen_name_override_<key>`、`agent_subtypes_description_text_override_<key>`
- `unit_description_short_texts_text_<short_key>`
- 每技能：`character_skills_localised_name/description_<skill_key>` + `effects_description_<effect_key>`
- 每能力：`unit_abilities_onscreen_name/tooltip_text_<ability_key>` + `special_ability_phases_onscreen_name_<phase>`
- 装备：`ancillaries_onscreen_name/colour_text/explanation_text_<ancillary>`
- 坐骑：`units_custom_battle_mounts_mount_name_<base><mounted>`（两 key 无分隔拼接）+ `land_units_onscreen_name_<mount_unit>`
- **描述字段只写背景文本，禁止罗列机械数值**（见 [背景描述与机械效果](../../../warhammer-mod-translation/references/description-fields.md)）。

## 多外观跨会话与头像

扩展点是 `marthvs/mod/<mod>.lua` 返回的 Lua 表，不是新增 DB 注册表；该文件也不放到 `script/campaign/mod/`。Variant Selector 的入口加载主模块后合并此目录的表。注册表形状为 `{ [subtype] = { art_set_1, art_set_2 } }`；运行时可通过 `marthvs:get_subtype_variants(subtype)` 查询、`marthvs:set_subtype_variants(subtype, art_sets)` 设置。接入时核对使用者安装版本的接口，不覆盖其他 MOD 的整张注册表。

保持 art-set 顺序稳定，删外观时迁移已保存索引，不能让旧索引指向另一套外观。模型、art-set 与头像 PNG 分别核对：复用头像 PNG 不表示复用模型或 art-set。

model override 不进入存档；多外观角色需在自身 MOD 的战役脚本中保存选择并恢复。接入以下生命周期，不依赖作者的角色脚本：

1. 监听目标版本的选择事件。既有接口通过 `UITrigger` 发出 `marthvs_variant_index:N`；从事件及当前选择对象取得角色身份，将 `N` 核对为有效的注册表索引后，按稳定角色身份保存选择。
2. 保存/读档回调恢复选择表；每次会话首 tick 遍历相关角色，将保存索引解析为当前注册的 art-set，用 `cm:add_unit_model_overrides("character_cqi:" .. cqi, art_set_id)` 重新套用。角色不存在或索引失效时按明确的默认/迁移规则处理。
3. 在 `PendingBattle` 等会重建模型的实际入口，对相关角色重新套用选择。首 tick、选中事件和战前恢复保持幂等，不重复注册监听或修改其他角色。

上述事件名和调用是已有接线接口的参考；用户安装版本变更时重新核对。离线覆盖选中切换、保存恢复、无效索引与删除外观的迁移；用户在新会话和战前分别检查模型与头像是否一致。单 art-set 注册可提供手动模型刷新入口，但不能代替完整的多外观持久化流程。

对所有 art-set 同时核对 portholes 与 units 的 `portrait_settings*.bin`：entry id、variant filename 和 file_diffuse 指向真实模型/PNG；克隆相机设置需取同槽位可靠基准。修改二进制时也先生成并验证本地源候选，再导入映射 Pack。RPFM 仅用于解码/编码的临时转换不能变成“先改生产 Pack 再回写源”。

注册表、模型覆盖、portrait_settings 是三条独立链。缺少头像 entry 时可能回退到默认或错误画像；仅模型切换成功不能视为整套外观配置完成。本包提供以上接线步骤，不包含第三方 MOD 本体。
