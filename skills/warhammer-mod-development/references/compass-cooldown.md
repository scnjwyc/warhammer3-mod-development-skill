# 五行罗盘冷却旧调查

这是早期震旦罗盘调查，没有游戏版本锚点。下面只说明哪些做法当时没有清掉当前冷却。再改罗盘前，用当前源码和用户日志重查，不要把这些否定路径当成永久 API 契约。

- `wh3_main_effect_campaign_compass_coodown_mod` 当时只影响罗盘选择冷却修正值，不能用来立即清除 `WOM_COMPASS_SCRIPT_INTERFACE:get_compass_cooldown()` 或 UI `CompassCooldown`。
- 不要先用这个 effect 或临时自定义 effect bundle 当作“立即重置五行罗盘冷却”的方案。
- `cm:set_next_winds_of_magic_compass_selection_cooldown(faction, 0)` 当时可以设置派系下一次选择冷却，但没有证明能清掉当前 `CompassCooldown`。要用 `cm:model():world():winds_of_magic_compass():get_faction_cooldown(faction_key)`、`get_compass_cooldown()` 和最新日志分开核对。
- 立即切换方向时，先查 UI/CCO 的 `CanChangeDirection`、`ChooseCompassDirection` 和 `skip_cooldown_confirmation_holder`，不要先猜 DB effect。
- 截至当时的本地源码，没有 Lua setter 能直接把当前全局 `CompassCooldown` 写成 0。当时能走通的是原版“跳过当前冷却”机制。
- 原版 `skip_cooldown_confirmation_holder` 的 `button_tick` 当时只播放动画或关闭确认框，不会执行 `ChooseCompassDirection`。只在 `button_tick` 中调用 `ChooseCompassDirection(StoredContext("CcoCampaignWomCompassDirection"))` 仍可能无效，因为弹窗确认时保存的方向上下文不可靠。
- 若要验证 UI 绕过路径，优先改方向按钮自身的 `ContextCommandLeftClick`。该回调当时已有 `CcoCampaignFactionWomCompass fac, CcoCampaignWomCompassDirection dir`，可测试 `fac.ChooseCompassDirection(dir)`，并用 `WoMCompassUserDirectionSelectedEvent` 确认是否进入模型层。
- 若目标是跳过当前冷却且不消耗方向能量，当时的做法是把 `campaign_variables_tables` 的 `winds_of_magic_compass_selection_cost_per_turn_on_cd` 覆盖为 `0.0000`，再配合 `cm:set_next_winds_of_magic_compass_selection_cooldown(faction, 0)` 清派系层 `FactionCooldown`。这不证明当前全局冷却已被清掉。
