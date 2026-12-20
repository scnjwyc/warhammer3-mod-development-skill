# 关节车、独立炮塔、多武器与履带

用于外部载具导入、炮塔错位/不转、多武器漏枪、轮带运动和实际车速异常。资源提取从 [Unity 资源定位](external-unity-asset-extraction.md) 开始；模型、材质与逆绑定使用 [外部模型与动画导入](external-model-animation-import.md)。本页提炼 BMPT/T-14/T-15 案例的方法，骨号、数量、挂点坐标和数值均按目标车型重新解析。涉及 WoWS 大和号的材质、船体漏洞、飞行/波浪、音效、兵牌和整轮故障复盘，先读[大和号移植坑位清单](yamato-port-lessons.md)。

## 分清车体与射手

从当前原版同类载具复制语义匹配的完整行，追踪实际引用；表头、枚举和可空字段以当前 schema 为准：

| 部分 | 引用链与检查点 |
|---|---|
| 车体 | `main_units.land_unit → land_units.engine → battlefield_engines`，再查 model/tech_folder/destroyed_model 与 `warscape_animated`、LOD 资源 |
| 自主炮塔/副射手 | `land_units_to_battle_personalities_junctions` 的 land_unit、attach、riders_attachment_point → `battle_personalities` |
| 各射手外观与动作 | personality 的 variant、battle_entity、man_animations_table → variant/VMD、实体、动画表和骨架/fragment/meta |
| 各射手武器 | personality 的 battle_entity_stats → primary_missile_weapon → missile_weapons → projectiles；具体射手也可能继承单位武器 |
| 飞行与命中显示 | projectile display、拖尾 particle 和 explosion 分别核对；枪口 EFFECT 属于动作事件链 |

当前原版蒸汽坦克使用 `autonomous_rider`，炮和炮塔分别有 `ap_cannonposition_01`、`ap_turretposition_01`。它们是该骨架上的挂点例子，不是任意载具通用的 DB 键。按目标骨架或模型附着点记录核实名称、父子变换和朝向。

车体和炮塔可走两条独立模型链，主 unit variant 不一定承载可见车体。`num_men`、`num_engines` 与人数/器械/自主射手结构一起检查；BMPT 曾因射手容量不足缺一侧武器，但其数值不能作为所有单位的计算公式。只取目标需要的射手链，不复制参考 Pack 的全部单位和建筑。

先验证可见模型、转向与一种武器，再按需求增加独立功能。动作集合内部名称、DB 动画键、bin 路径和引用必须一致；保留独立 bin 与 animpack 双份时，两者同步。原案例双份一致后恢复转向/开火，不表示所有 MOD 都必须双份提供。

## 多炮塔自主索敌：大和号载体链与证据边界

2026-11-07 用户曾报告大和号炮塔能转动索敌；2026-11-08 用户更正：当时只观察前方，没有把舰船驶到敌人身后，可能误把固定世界朝向当成正常索敌。后续测试仍发现三座炮塔固定朝一个世界方向。因此**大和号没有已验证全方向索敌的成功基准**，不能再把地面器械候选或恢复 mount 称为已成功方案。地面与飞行都出现过故障，也不支持把飞行本身认定为根因。

遇到“车体为开炮转向、炮塔不动”时，检查完整结构，不只检查炮塔动画：

| 层 | 大和号采用过的结构 | 检查关系与边界 |
|---|---|---|
| 可见载体 | `land_units.engine` → 原生 Steam Tank 的 `battlefield_engines` 语义 | 本例为 `Generic_No_Crew_Rotate`、`all_riders_shooting`；自有 model、tech_folder、battle_entity、动画表 |
| 车体显示 | `warscape_animated` → `warscape_animated_lod` → wsmodel | 可见舰体由 engine 显示，原有 mount 改为原生 hidden mount 结构 |
| 关节载体 | `land_units.articulated_record` → `land_unit_articulated_vehicles` | 地面实验曾启用；启用时必须补齐节点子表。当前飞行方案不引用地面 articulation，不能为“完整”而盲目重新启用 |
| 自主炮塔 | 每塔一条 `autonomous_rider`，各自独立 AP | personality／entity 参照 `wh_main_emp_veh_steam_tank_turret`：`type=turret`，`autonomous_rider_hero=false` |
| 武器入口 | 主单位保留有效远程武器及有效近战武器键 | 主远程武器提供命令／射程入口；本例舰体无 `FIRE_POS`，实际发射由三个射手承担 |

本例 `num_engines=1`、`num_men=3` 对应一舰三塔，只作为本结构的已用值。表中结构能用于引用追踪，不能证明转向调度或显示矩阵正确。恢复 hidden mount、将 `min_turning_speed` 改回 2.5、补充 RMV2 附着记录后，用户仍报告固定朝向；这些改动均不能作为已证实根因。保留非零移动／转向速度；`turn_speed=0`、循环 `stop` 或清空必需武器键不能替代自主炮塔接线。大和号曾因清空近战武器触发崩溃。

### 关节节点子表：避免创建单位时崩溃

活动关节载体的 `articulation_nodes_in_land_articulated_vehicles_tables.land_unit_articulated_vehicle` 是反向关联的必需子集合。只创建 `land_unit_articulated_vehicles` 主记录可能通过一般引用检查，却在创建单位时因空数组崩溃。大和号两份现场均为 `std::out_of_range / invalid vector subscript`；补齐原生 Steam Tank 的三条节点后用户能够进入战斗。这个结果支持创建流程修正，不证明炮塔全方向索敌。

- `engine_articulation_node_index`、`draughts_articulation_node_index` 指向 **DB 节点数组**，不是骨骼索引。不要把技术骨架上的 `engine_steer` 序号填到这里作为推导依据。
- 从当前原版同一 articulation 主记录克隆完整子行，只替换所属主键。检查索引唯一、从 0 连续，两个主记录索引均在节点范围内。
- 本例原版节点为 0／1／2，engine 索引为 2、draught 索引为 0；这不是所有载具的固定节点数和数值。一般 RPFM 0 Error 不能替代这种反向集合检查。

### 三塔三发与炮管焊接

按用户选择的控制粒度设置射手：本例配置为**三名炮塔射手**，每塔独立 `battle_entity_stats → missile_weapons → projectiles`，由各射手原生状态处理装填；没有共享 Lua 开火／装填控制器。独立配置、实际装填时序、弹药库存是不同层，分开验证；不能声称单凭三条武器键就已证明三塔时序和库存隔离。

本例每塔三个同时间 `FIRE_POS`，分别配三个火光和三个烟雾事件；`projectile_number`、`shots_per_volley`、`burst_size` 均为 3，`base_reload_time` 为 30 秒。它们是本例配置，**不是已经实测的“三发乘三发”公式**；按实际动画事件、装填开始／完成和可见炮弹验收。需要连续三发而非齐射时，须另核对事件间隔与原生 burst 调度。

炮管固定方案中，炮塔壳体与三根炮管的所有有效权重统一落在原生 `steamtank01turret01` 的 `root`（本例索引 1），不再使用 `turret_0` 的俯仰／后坐权重。活动 BIN 保留原生 `wm_steam_tank_turret01` 图及槽位，将八个实际开火槽 `1556/1557/1558/1569/1571/2104/2105/2106` 指向同一平射片段；待命、瞄准和装填保留原生动作。不能只换 level 槽而漏掉 high／移动开火槽。索敌水平转向由原生实体完成，左右姿态样本不等于持续跟踪。

载体的 AP 放在技术骨架中；本例运行骨架和舰体移动片段不包含这些 AP。这只是当前资产结构，不证明舰体动画曾覆盖或已经不再覆盖射手 yaw。技术骨架、逆绑定、运行骨架与片段的职责分别检查，不能给所有骨架机械补齐同一套通道。

### 尾塔朝反方向：检查射手基准与原作展示姿态

大和号三塔模型、开火片段、炮口元数据字节相同，均以射手局部 +Z 为前方；尾塔 AP 却曾保留 WoWS 原作朝后的 180° 展示旋转。用户观察到前两塔看似对准目标、尾塔却反向开火；后续更正说明这并不证明前两塔能全方向索敌。离线检查发现尾塔局部前向经挂点后变成 −Z，前两塔为 +Z。

针对此结构的修正是保留尾塔枢轴位置，将挂点旋转统一到射手的 +Z 基准，同步重建技术骨架 inverse；模型和 `FIRE_POS` 本身无需再次旋转。**该修正的实机结果仍待确认**，不要据此无条件清空其它载具的挂点旋转，也不要把“没看到炮弹”直接认定为显示资源缺失。

检查实际活动资源的炮管轴、射手前向、AP 世界矩阵、`FIRE_POS` 与 EFFECT，覆盖舰体前后左右朝向及各炮塔的目标方向、全部 LOD。比较原作世界坐标时先剥离原作展示 yaw，再转换到目标射手空间；仅证明模型还原了原作待机姿态，不能证明原生索敌方向正确。

恢复飞行时分别核对 engine／mount／articulation／自主炮塔实际承担的职责，再检查属性组的 `always_flying`／`flying`、有关实体的飞行速度与 locomotion、舰体飞行动作槽及图。不要因为某条地面链能创建单位，就全部保留为飞行活动入口。大和号使用私有悬停配置与 `always_flying`，未恢复会驱动舰体跑到目标头顶的 `gunship`；飞行动作入口加在舰体上，炮塔保留原生图。飞行高度通过与炮塔全方向跟踪通过必须分别记录。

### 飞行属性与关节车地面写入冲突

2026-11-07 大和号的第一版飞行恢复出现“开局升空后马上落地、炮塔仍能瞄准但单位停火”。静态分析当前 `Warhammer3.exe` 9.0.5.0（SHA256 `d2a8a58288bf8bd86768f21ff6be036cebb1916f9c312999c60afc1abe13789f`）发现，关节车更新路径会遍历 `land_unit_articulated_vehicles` 的节点，读取地形高度采样，并将高度差写回实体位置；该路径没有飞行高度分支。大和号的证据在其 `validation/flight_articulation_native.json`，这是静态路径证据，不等于某场景已执行的运行时证明。

飞行单位沿用 Steam Tank 式 engine 并引用活动 `land_units.articulated_record` 时，应检查关节更新是否仍按地形控制高度。大和号解除活动地面 articulation、调整 `battle_skeletons.locomotion` 与飞行常驻效果后，用户确认该轮“落地/波浪消失/停火”问题解决；这不是全部炮塔功能的验收。`land_units.mount` 与 `articulated_record` 是不同入口：不能一律同时清空，也不能反过来断言 mount 必然控制炮塔 heading。私有关节主表和节点行可以留作回退与诊断，当前飞行单位不再引用活动关节记录。逐项保留并验证 `Generic_No_Crew_Rotate` engine、`always_flying`、飞行速度、`hovering_entity` 和舰体飞行动作槽，不用 `turn_speed=0`、循环 stop 或 Lua 锁位掩盖高度控制。

解除地面关节入口后，波浪等常驻效果必须同时绑定到原版的存活槽和飞行槽；大和号本轮是槽 2 `PERSISTENT_METADATA_ALIVE` 与槽 4 `PERSISTENT_METADATA_FLYING` 复用同一自有波浪元数据。只保留槽 2 会表现为地面有波浪、飞行时消失；复制粒子或用 Lua 定时生成会引入重复效果。

飞行回归应加入只读观察脚本，记录 `is_currently_flying()`、中心 `Y`、`bearing()`、`is_moving()` 和单位 `ammo_left()`，不写入飞行、位置或弹药。单位弹药池只能判断是否发生消耗，不能据此统计三个炮塔的实际出弹数；炮塔持续瞄准也不能证明开火动作和弹道已经生效。

## 炮塔悬浮与旋转中心

车体保留车辆原点，独立炮塔网格以自身 pivot 为局部原点，由车体挂点放回。缩放/镜像后，挂点、网格、骨架基姿态、inverse 和所有动作中的相应通道同步。

目标世界位置通过完整父矩阵求逆转成局部位置。仅修高度时保留原朝向；父骨可能旋转或交换轴，不能把“世界向下”直接写成“局部 Y 减少”。具体公式及逆矩阵列序见 [父子空间与逆绑定](external-model-animation-import.md#父子空间与逆绑定矩阵)。

检查 skeleton、tech、idle、persistent 和移动片段中的挂点；静态映射、动态映射和 `-1` 无通道分别处理，修改前确认通道是否被其他骨共享。炮管 pitch 只驱动武器部分，固定炮塔部分保持其绑定；不要为了消除错位反复移动顶点并叠加挂点位移。

自主炮塔水平转向成功不证明炮管会实时俯仰。high clip 离线抬炮只证明该曲线存在，仍需查引擎实际选槽与瞄准机制。原案例俯仰未完成，不用循环抬炮冒充目标瞄准，也不盲改可能承担车体关节职责的 articulation_node。

## 履带与车轮

履带运动可由真实网格蒙皮完成：依据原轮心与半径构造闭合路径，按累计弧长采样左右站点，将顶点投影到路径线段并赋予相邻两站权重，处理末站到首站的跨缝。字节权重量化后保持和为 255。凸包包络适合绷紧的履带，下垂需另建曲线，不能用凸包表达所有悬挂形状。

站点位置与切线先在一致的车辆/世界空间中计算，再转换到父局部；世界绕横轴的旋转通常不等于父局部同名轴旋转。用完整世界旋转相对 rest 的变化检查实际轴，四元数归一化并保持相邻样本符号连续。

轮子识别优先用原骨名和蒙皮；缺少原权重时，结合完整连通组件、轮心和圆形轮廓辨认轮胎/轮毂/轮辐。简单包围盒会把悬挂一起选入。用实际转换后的 half 位置与 UV 匹配 RMV2 各 LOD 顶点时，检查一对多匹配和遗漏。轮骨优先使用已确认无子骨且未驱动其他零件的空闲骨；新增骨则同步整个骨架与动作链。

轮子角位移为行程除以半径；若按整圈约束闭环，记录取整导致的轮缘与履带线速度误差。前进、倒车、左右原地转向分别按实际物理侧面核对两侧方向，镜像后不再凭 LR/RR 名称额外翻号。

persistent 不能把轮带每帧写回静止姿态。需要由移动槽控制的骨，在该层保留无通道映射并裁掉对应通道；确认没有其他功能依赖它们。使用自制轮动画时，检查原版 leftwheel_node/rightwheel_node 驱动是否仍在控制同一骨；只在确认重复驱动后移除相应配置。

同步 rest、tech、idle、前后左右动作和 inverse，并离线采样完整循环及全部 LOD：轮心不漂、径向距离不变、悬挂保持静止、履带横向范围稳定、首尾连续。静止 rest 与 inverse 互相抵消可能掩盖错误，必须看中间帧。案例中的站点数、骨总数、缩放和运动下移量不是默认修复值；视觉循环正确也不证明地面无滑差。

## 多武器、射速与切弹

`FIRE_POS` 使用射击实体的局部空间。按实际枢轴变换源游戏枪口，双枪口的事件时间与同次 EFFECT 对齐；层级含旋转/缩放时使用完整逆矩阵，不能只减世界坐标。

实际发射次数需同时核对动画事件、duration、shots_per_volley、burst_size、burst_shot_delay、装填及弹药池。DB 中的 burst/volley 值不保证能覆盖动画触发次数；目标死亡后是否继续射击仍需单独实测。

选择弹药时检查 `missile_weapons_to_projectiles`、projectile_shot_type_displays、图标、弹药池，以及主炮塔是继承单位武器还是由 battle_entity_stats 固定覆盖。T-14 原案例“按钮切了仍打原弹”在清空炮塔重复的 primary_missile_weapon、保留单位武器后恢复；这只是该继承链的修复，不应普遍清空所有射手武器。

高精鹰爪弩炮提供可核对的原生两弹结构：`missile_weapons.default_projectile` 是默认弹，`missile_weapons_to_projectiles` 将**同一武器**关联到备用弹；两者有不同的 shot type 和显示条目。大和号按此修正 AP 默认、HE 备用，三个固定武器的射手需各自接齐两弹。空 Buff 切换技能、把 HE junction 挂到未被使用的 replacement weapon，都不能替代这条结构。原版两弹链已核实，大和号 UI 的默认高亮和三塔实际换弹仍需用户观察；详见[弹药选择与库存边界](yamato-port-lessons.md#原生-ap--he-弹药选择以高精鹰爪弩炮为参照)。

同一射手的两种弹药可能共用开火动画，导致导弹按机炮频率发射。需要独立射速时，优先核对原版自主射手方案；隐藏模型也需保持合法骨架、材质和挂点。挂在车体的隐藏射手不会自动随炮塔转动。嵌套炮塔射手与自造弹药事件过滤字符串，在原案例没有成功证据。

## 面板变快而实际车速未变

沿四条链分别查 `battle_entities` 的 walk/run/charge speed、acceleration 与 locomotion 配置：

```text
land_units.man_entity → battle_entities
land_units.engine → battlefield_engines.battle_entity → battle_entities
land_units.mount → mounts.entity → battle_entities
land_units.articulated_record → land_unit_articulated_vehicles.articulated_entity → battle_entities
```

再按目标结构检查关节节点集合和各 personality 的实体。原案例遗漏关节实体后，面板虽变而实际速度未变；补齐专属关节记录后获用户确认。它支持检查完整链，不证明每个副射手都限速。先反查共享引用，只改目标单位时克隆自有记录，不直接改共享蒸汽坦克实体。

只读工具 [audit_vehicle.py](../scripts/audit_vehicle.py) 追踪上述四条链，接受 MOD 根目录或 db 目录、原版导出目录和明确的 main_units 键：

```text
python -X utf8 <技能目录>/scripts/audit_vehicle.py <MOD源目录> --vanilla <原版db目录> --unit <main_units键>
```

仅需 Python 3.10+ 标准库，可从任意目录运行。JSON 输出每个引用的文件/行号、原版与源覆盖、缺失/冲突和速度差异。原版是基准、源文件是显式覆盖；同一层存在不同内容的同键行时标为冲突并停止解析该键，不按文件名猜游戏加载优先级。退出码 0 为本次源链可解析，1 为缺失或冲突，2 为输入/格式错误；数值不同只提示排查。节点集合、副射手、Pack 和游戏最终加载顺序不在此工具的证明范围内。

先区分玩家要求的面板评分和实际物理速度。原案例面板约为 run_speed × 10，不代表面板单位为 km/h。实际测速需记录游戏时间倍率、距离、坡度、起步及转向，履带动画速度不能替代实体速度配置。

导入的车体、载具附件和乘员按[导入模型减面与 LOD 验收](model-lod-optimization.md)逐部件优化。保护轴心、履带轮廓与独立挂点，再简化平坦几何。动件和适用的损毁形态都用最终各档复核。

## 自主乘员与炮位扩容

按实际加载的 `land_units_to_battle_personalities_junctions` 统计 `attach=autonomous_rider`，按 `engine_articulation_index` 分组。读 `battle_personalities` 和实体、动作链，把人物、独立炮和独立特效部件分别计入各组件的挂载总数。一个普通射手、一门自主炮或一个自主烟囱各有一条挂载记录。属于船体网格或在其动作元数据上直接播放的部件按实际链检查。整队编制 `main_units.num_men`、挂载条数和游戏实际可见席位分别记录。

2026-11-21 玛丽恩堡陆行船用 27、28、29 条主组件挂载对照，用户观察到 28 比 27 多一名船员，29 与 28 同数。这是该单位、该配置下的可见生成平台，其他单位要做独立对照。随后验证一艘船可用主组件 25 人＋原炮及两个烟囱（共 28 条），副组件另挂 25 人，两个空中网格均由用户确认显示正常。测试配置为 `num_engines=1`、`num_men=53`，数字来自该用例。

1. 核对正式 Pack 中全部相关挂载表、唯一挂点和活动技术骨架。遇到人数平台，先给同一兵牌加一个可见副器械和一个已知能生成的原生乘员，确认副路接通后再扩到目标批量。
2. 为这艘载具建私有关节记录。`land_units.articulated_record` 引用 `land_unit_articulated_vehicles`，补齐连续的节点子表并保留原母体节点。副节点的 `secondary_entity_index`、`land_units_to_extra_engines.attach_articulation` 和这批乘员的 `engine_articulation_index` 使用相同索引（陆行船副组件用 `0`，主组件用 `-1`）。第二个器械的 `battlefield_engines` 接自己的技术骨架、逆绑定和有效模型链。咬合位置需要原生节点数据或实测标记校准。
3. 要保留单船外观时，先让副件的根节点在母体附近初始化，再按母体甲板、船体骨骼和副件父骨之间的完整变换换算各挂点的位置与朝向。陆行船试验保留原版 `is_train=true`，私有副节点使用 `max_angle=0`、同值 `offset` 与 `docking_offset`，让初始纵向偏移为零。零角度下的实际相对转向和坡面跟随仍须核对。用藏入船壳的小型有效网格保留技术骨架和各 LOD，清理副件的可见残骸、专用特效和声音，单独核对碰撞及受击。
4. 数人时把两批**全部**移到互不遮挡的空中网格，包括已知可见的原有船员。每批可用五排五列并错开高度，共用原有挂载索引，火炮与烟囱留在原处。同步技术骨架各帧和逆绑定。可见数量通过后再回甲板，分别观察起停、左右转向、过坡、开火与毁坏；站位生成、跟随和射击各有实测结果才记为对应通过。

飞行舰另按本页的「飞行属性与关节车地面写入冲突」核对高度控制。地面陆行船的副组件成功接线可以作为挂载结构参考，飞行单位的关节配置须独立验证。

## 验收与来源边界

模型/矩阵/全部 LOD、DB 引用、动作槽/事件和运行时行为分别记录。遵守目标项目的源 Pack 工作流，仅本次修改 DB 的目标 Pack 做 Error 诊断；仅修改资产不额外重开/解包/扫描 Pack。用户负责游戏内检查停止/起步、转向、坡面射击、枪口、弹药切换、近远 LOD 与死亡。炮塔跟踪至少覆盖舰首、左右侧、舰尾目标，以及母体转过 180° 或驶到敌人身后；只在前方打过一轮不能排除固定世界朝向。

方法来源为用户提供的断箭 BMPT/T-14/T-15 制作与修复记录，以及 2026-11-07 至 2026-11-08 大和号的源数据、崩溃转储和用户反馈。游戏确认有车型、版本和观察范围；大和号全方向索敌结论已撤销，尾塔挂点修正和原生两弹接入不能自动算通过。实时炮管俯仰、轮带精确无滑差等其它未验收项也保持未验证。本技能不依赖原工程路径、构建器或 `.pyc` 缓存。
