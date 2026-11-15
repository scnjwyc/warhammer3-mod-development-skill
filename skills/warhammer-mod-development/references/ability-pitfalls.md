# 能力旧观察

这些是旧字段说明里留下的现象，不是当前导出的替代品。使用前对照本次游戏版本的原版行和 schema；对不上就以当前导出为准。

- `unique_id` 冲突或不合法时，能力可能点了没反应。先查目标 MOD 和依赖里的占用，不要照抄旧号段。
- 只改 `unit_abilities`、不改对应的 `unit_special_abilities`，战斗侧没有实体。
- 把投射物法术交给没有施法动画的单位，可能瞬放并退还冷却或魔风。先配合同类单位的 personality 与动画，或改用该类单位实际使用的 vortex、轰炸或 phase。
- 群体单位挂投射物能力时，每个实体都可能施放。
- 军队技 `initial_recharge=0` 曾表现为异常；不要把 0 当成安全默认值，先抄同类原版行。
- `autoresolver_usage` 留空、`battle_vortexs.shape` 留空，旧 RPFM 说明里标过可能崩溃。先抄同类原版非空值，不要留空碰运气。
- 超载是另一条 ability。基础版的 `overpower_option` 指向超载 key，两套 special ability 及其 projectile 或 vortex 都要齐。
- phase DoT 不设 `max_damaged_entities` 时，AOE 可能按实体数放大。按同类原版行核对这个上限，不要留空后假定只打一个目标。
- 新能力从当前同类原版完整行复制再改。不要按旧字段说明从零填几十列。

目标语义和完整行比较见 [ability-targeting.md](ability-targeting.md)。隐藏执行技能和涡流数值见 [debugging.md](debugging.md)。
