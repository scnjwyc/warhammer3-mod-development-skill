# 战锤3 RMV2 骨架匹配修复

## 适用边界

本技能处理已经落在角色 RMV2、游戏骨架 `.anim`、顶点位置、骨索引或顶点权重层的故障，例如：

- 手指、手腕、腰腹、髋、膝在运动时扭曲、折叠、撕裂或穿插。
- 模型换用动作后整体被拉伸，特定区域持续错位。
- 同一坐标的 UV/material seam 在动作时张开。
- 已确认模型在一个骨架家族下制作，却由另一个骨架家族播放动作。

先沿活动资源链取得证据。若问题仍属于下列层，应使用对应专项技能：

| 故障层 | 使用的技能或流程 |
|---|---|
| DB 的 `battle_animations_table`、战役 `cam_*` 键、坐骑动作键、骑手挂点 | [动作与挂点](../animation-and-mounts.md) |
| 移动射击姿态、动作槽、独立 bin 与 animpack 不一致 | [动作槽与容器](../animation-and-mounts.md#移动射击的分层排查) |
| 外观缩放、碰撞/质量、共享 entity、LOD/贴图路径 | [外观与战斗判定](../model-and-collision.md) |
| 新人物的完整单位/技能/坐骑/外观数据链 | [角色创建](../character-creation/index.md) |
| 立绘、兵牌、porthole、图标 | [人物画像](../character-portraits.md) 与 [美术](../art/index.md) |
| Loc/TSV 翻译与术语 | [本地化](../translation/index.md) |

不要把“动画键不存在”“挂点位置错误”“骑手坐不上坐骑”直接当作 RMV2 顶点修复任务。先完成对应 DB/挂点链的验证，只有模型层证据成立才进入本技能。

## 修复闭环

每次修复均按以下顺序完成。不要跳过中间诊断，也不要先覆盖源 RMV2 或 pack。

1. **锁定活动资产。**
   - 从当前角色的 `variants`、`agent_uniforms`、`campaign_character_art_sets`、`campaign_character_arts` 追到实际 `.variantmeshdefinition`。
   - 继续解析 `variantmeshdefinition -> .wsmodel -> .rigid_model_v2`，记录真正运行的模型路径，不能把同目录旧模型或参考模型当活动文件。
   - 读取 `pack_map.json`，确认 MOD 的映射源 pack；本地源文件始终是唯一修改入口。

2. **建立不可变基线。**
   - 读取待修 RMV2 的当前字节，记录 SHA-256、长度、版本、骨架名、每个 LOD 的网格/顶点/三角形数、材质 ID 和顶点格式。
   - 在 `tmp/<repair>/backups/` 保存带来源 SHA 的备份。候选只写入 `tmp`，不要覆盖源文件。
   - 为任何写入脚本设置输入 SHA allowlist；输入不在 allowlist 时中止。已是最终 SHA 时可以明确报告 no-op，不能重新叠加修复。

3. **取得真实游戏骨架和动作。**
   - 从 RMV2 的 skeleton name 取得对应标准 `animations/skeletons/<name>.anim`。RMV2 不保存 bind pose，骨架 rest/bind 信息来自该 `.anim`。
   - 从活动角色实际战斗/战役动作链选择攻击、施法、受击、移动、待机等真实 `.anim`。参考 pose 只能验证导入器兼容性，不能验收变形。
   - 在 Blender 中按顺序导入：标准骨架，再导入 RMV2 并绑定该 armature，最后把真实动作导入同一 armature。确认动作文件声明的骨架与 armature 一致。

4. **先分类，再动顶点。**
   - 在真实动作帧上用 Blender evaluated mesh 检查受影响区域。读取骨索引时先映射为**骨骼名称**，不能只按数字猜测。
   - 在“权重/索引错误”“局部过渡错误”“bind-pose 位置错误”三类中确定一类主因。判断规则见 [诊断与重定向](diagnosis-and-retarget.md)。
   - 结论必须说明：活动资产、骨架、动作帧、受影响 mesh/LOD/顶点区域，以及为什么选择权重或位置修复。

5. **生成独立候选。**
   - 所有候选输出独立 RMV2、JSON 审计报告、动作指标和 Blender 场景/渲染；基线保持不变。
   - 权重或骨索引问题：只修改已证明错误的非零 influence slot 或过渡带；保持每个顶点的整数权重和与最多四个 influence。
   - bind-pose 问题：用旧/新游戏 skeleton 的 world matrices 和原始权重推导理论 rest position。先修核心高误差顶点，再沿**三角面拓扑**连续衰减；不能在空间盒边界做硬切。
   - 同坐标 seam 必须作为逻辑簇同步处理。对权重平滑，只有同位置且原始权重签名相同的副本可合并；对顶点位置重定向，同位置副本应写成同一目标位置。详细约束见 [原始 RMV2 写入契约](raw-rmv2-patch-contract.md)。

6. **做字节级和动作级验收。**
   - 用 RMV2 解析器重新读取候选。文件长度、版本、skeleton name、LOD/model 结构、材质、attachment、顶点格式、三角形、法线、切线、副法线、UV、颜色和无关 mesh 必须保持不变。
   - 位置修复：未选中的顶点位置保持完全一致。权重修复：只允许审计表列出的 influence slots 改变。
   - 全文件 byte diff 必须等于预期的原始顶点块偏移集合。记录 source/output SHA、修改字节数、顶点数、slot 数和样本审计。
   - 在相同真实动作帧比较基线与候选的边长对数畸变、三角面积对数畸变、非相邻三角面重叠、相邻面二面角以及 duplicate seam 分离距离。渲染正后、斜后、前侧等能看清故障的近景，并保留全子网格渲染。
   - 使用候选的必要条件是：已定位区域改善、邻近关节没有回归、二进制约束通过、画面没有新的撕裂/尖刺/开口。数值指标和画面出现分歧时，先定位指标覆盖的实际顶点区域，再继续生成候选。

7. **写回源和 Pack。**
   - 仅在验收候选确定后，备份当前源 RMV2，再替换 `mod/<MOD>/.../*.rigid_model_v2`。
   - 用 RPFM MCP 打开 `pack_map.json` 映射的源 pack，只导入本次改动的 RMV2 内部路径并保存。不能另存新 pack，不能改第三方 pack，不能把模型修复和全量 pack 重建混在一起。
   - 读取 pack 内原始字节，计算 SHA 并确认与本地源逐字节一致。
   - 只改模型时按 [源 Pack 工作流](../pack-workflow.md) 导入并保存，不追加 Error 扫描；本次同时改了 DB 才诊断。Warning 需记录是否既有、是否与本次模型路径有关。
   - 最终在游戏内复测角色实际存在的待机、攻击、施法、受击、战役和坐骑状态。默认当前映射源 pack 已加载，排查直接聚焦模型、动作和游戏机制。

## 可复用工具

本包不附带作者的 Blender 修复脚本。使用当前环境里已核验的 RMV2 导入导出工具，先读它的参数，不凭案例记忆执行。

| 工具 | 用途 |
|---|---|
| `io_scene_rmv2/` | Blender RMV2/ANIM 解析、导入、导出、LOD/材质/attachment/骨架索引处理。 |
| `patch_rmv2_bone_indices_generic.py` | 经确认的 bone-index byte 修复模板；只改非零 influence。 |
| `rank_actual_animation_regions.py` | 从实际动画集中排序目标区域运动强度。 |
| `measure_actual_joint_regions.py` | 在全部帧量化区域边长、面积与非相邻面重叠。 |
| `render_actual_joint_regions.py` | 生成手、腰、膝等区域的固定近景和 `.blend`。 |
| `render_joint_boundary_closeups.py` | 检查两根骨之间的权重过渡环。 |
| `validate_deform_matrix_formula.py` | 将手动线性蒙皮与 Blender evaluated mesh 对照，验证导入/矩阵口径。 |
| `diagnose_a2_bind_retarget.py` | 资产专用实现，但可作为 true bind retarget 的矩阵/坐标转换范例。 |

`patch_a2_*`、`patch_daji_*`、`sweep_a2_*` 和大量 `render_a2_*` 是资产专用或实验脚本。它们的 mesh 名、顶点编号、骨索引、SHA、阈值、动作键和比例均不能复制为未来模型的默认参数。案例中已验证和已否决的经验见 [案例经验](validated-case-lessons.md)。

## 完成标准

在回复完成前，能够给出以下可复查信息：

- 活动 `variantmeshdefinition -> wsmodel -> RMV2` 链和 RMV2 skeleton name。
- 修复分类及对应真实动作证据。
- 源/备份/候选/最终 SHA-256、文件长度和已修改范围。
- 二进制验证、动作指标、近景/全模型渲染和 `.blend` 位置。
- 映射 source pack、内部路径、本地/pack SHA 一致性和 RPFM Error/Unknown 结果。
- 仍需用户在游戏内复测的确切状态。
