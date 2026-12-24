# 战锤文案正反案例、中英双语模板与设计卡规范

整理自原版事件库与本项目实战经验（《真正的ET》《天朝总督》《无双英灵录》《爬塔模式》），用于指导新文案起草与旧稿润色。

---

## 一、五大人高频反模式（Anti-Patterns）与改写对照

### 反模式 1：舞台调度腔与网文式微表情（Stage-Direction & Melodrama）
- **病灶**：过度描写人物的眼神、叹气、握拳、拍案或「全场鸦雀无声」「只有一件事」「一言不发」等小说化镜头语言，导致弹窗读起来像网文剧本而非战略决议。
- **战锤原版准则**：原版事件聚焦于**「局势、利益冲突与决策后果」**。用客观事实或幕僚汇报交代谁在争什么、各自有什么筹码与隐患，把戏剧张力留给事实本身。

| 维度 | ❌ 反面写法（舞台调度/网文腔） | ✅ 原版风正例（政论/局势推进） |
|---|---|---|
| **议会争端** | 大厅里一片死寂。泰瑞昂猛地站起身，手按在日炎剑的剑柄上，冷冷地扫视着众人，一言不发。只有一件事是确定的——如果今天选不出统帅，奥苏安就完了！ | 洛瑟恩迟迟没有传出凤凰王的军令，各国王子对北境联军的统帅人选各执一词。伊泰恩主张立刻集中兵力决战，萨芙睿与阿瓦隆则担忧后方防线空虚。各省都在等待你的表态 |
| **选项标签** | `我绝不会向懦夫低头！`（第一人称口号，过长） | `支持伊泰恩的主张` / `优先巩固防线`（2~6 字短动宾） |

---

### 反模式 2：叙事正文与机制数值混写（Lore-Stat Bleeding）
- **病灶**：在事件叙事正文（`description`）、装备背景（`ancillaries_colour_text`）或技能描述（`character_skills_localised_description`）里直接塞入 `+10 近战攻击`、`持续 5 回合`、`消耗 1000 金币` 等系统规则字眼。
- **战锤原版准则**：**背景归背景，机制归机制**。
  - 原版事件中，资源增减与 Buff 效果由底部的 Payload UI 组件（`campaign_payload_ui_details` / `effect_bundles`）自动渲染；正文中只写「拨出军饷」「激起将士死战之心」，绝不写具体数字。
  - 在角色技能与专属装备中，`character_skills_localised_description` 和 `ancillaries_colour_text` 只写 1~2 句凝练的身世、誓言或器物来历，具体加成由 DB 的 `effect` 行自动展示。

| 载体 | ❌ 反面写法（混入机制数字） | ✅ 原版风正例（纯正背景叙事） |
|---|---|---|
| **技能描述** | 玛莉卡举起黄金大锤，使周围 30 米内的友军每秒恢复 0.5% 生命值，持续 30 秒，最多使用 3 次 | 黄金王庭的余晖未绝；每逢战锤举起，追随她的人便能感到旧日赐福仍在血脉中流淌 |
| **装备背景** | 这件圣袍能提供 10% 特殊保护和 +5 领导力，非常适合前排抗线 | 黄金王庭的礼铠并未随王冠一同破碎，沉默的纹章仍守在她身上 |

---

### 反模式 3：违背实际游戏状态的硬编码剧情（Unverified State Hallucination）
- **病灶**：不顾本局沙盒实际态势，在事件文本里硬写「某座城池已被彻底摧毁」「某位传奇领主已经阵亡/前来拜见」，结果玩家在地图上看到该城安然无恙，或该领主早已被灭派系/正与玩家交战。
- **战锤原版与项目准则**：
  - 凡涉及具体城市归属、人物生死、派系存亡的事件文本，必须区分状态变体（如：城池仍在己方手中 / 已易主 / 已成废墟；关键人物在场 / 不在场）。
  - 动态名称优先通过已核实的 `{{Cco...}}` 占位符或脚本实时注入；未满足前置条件时显示锁定原因，绝不播放与本局事实矛盾的成功/失败叙事。

---

### 反模式 4：派系语域串味（Voice Mismatch）
- **病灶**：给绿皮、食人魔写文绉绉的四字成语与宫廷辞令；给高等精灵、震旦天廷写现代职场黑话（如「赋能」「抓手」「对齐颗粒度」）；或给古墓王写卑微求饶的语气。
- **战锤原版准则**：严格对照 `faction-voice-matrix.md` 的种族词库与句长节奏。例如同样是「发现叛徒」：
  - **基斯里夫**：`我们在祖国母亲的心脏地带发现了一支混沌邪教。这些渎神者被立即处决…`
  - **混沌矮人**：`一位司令为了自己的私利征用了大量的苦工。这种行为就算不是反乱，也至少是在肆意妄为…`
  - **古墓王**：`古墓祭司本应只为侍奉吾王的不朽意志而存在。背叛本该是他们教团的大忌，然而其中一人竟敢与敌对古墓王暗中勾结…`

---

### 反模式 5：专有名词擅自意译或诗化改名（Term Invention）
- **病灶**：在撰写事件或装备文案时，凭印象把 `Iron Dragon` 写成「铸铁龙」（原版定译为 **`镔龙`**），把 `Heavenly Bowman` 诗化改名为「苍天弓神」（原版定译为 **`天穹射手`**），或把 `Gitsnik` 写成「碎颅者」（原版定译为 **`灭人斧`**）。
- **战锤原版准则**：任何涉及原版已有的人物、称号、地名、神明、兵种、武器、法术，必须先查 `多语言/术语库.md` 与原版本地化库（`多语言/EN/` → `多语言/localisation__.loc_CN.tsv`），100% 采用官方定译。

### 反模式 6：AI 生成腔（抽象化、二元解释与强行升华）

- **病灶**：具体的人和动作被写成抽象概念或制度（「以协议与刀光裁决战场」「把战场化作可执行的协议」）；用「并非…而是…」「不是因为…而是因为…」做二元解释；用「某种」「一种」「那份」兜底；用「丈量」「裁决」「定义」「承载」这类万能动词替代具体动作；段末再补一句升华总结。
- **判定**：把句子压回「谁对谁做了什么、结果如何」。如果信息量没增加，只多了形容词、解释和总结，就是 AI 味。
- **改法**：先找主语和动作，再选一个能看见的物件或后果（刀、血、箭雨、营门、尸体）；一句只放一个信息点；删掉解释句和总结句。

| 载体 | ❌ AI 生成腔 | ✅ 具体化改写 | 病灶 |
|---|---|---|---|
| 角色简述 | 2B 是寄叶部队的近战精锐。白刃悬于身后，目镜之后从不轻言；如今她以协议与刀光裁决震旦战场。 | 寄叶部队的近战处刑人。白刃负背，黑纱遮目；她从不多言，唯以冷冽刀光执行军令，裁断沙场生死。 | 「以协议与刀光裁决」把动作写成制度 |
| 装备背景 | 目镜并非遮蔽视线，而是将战场化作可执行的协议。 | 黑纱覆目，隔绝尘嚣与惨烈；目镜深处，唯余锁死目标的冰冷标尺。 | 「并非…而是…」二元解释 |
| 坐骑描述 | 古老凤凰以烈焰为羽，唯有意志澄澈的战士能与它共享天空。 | 古老凤凰振落漫天流火；唯有心无杂念之人，方能与它并翼高天。 | 「以…为羽」「共享天空」是英文比喻直搬 |
| 技能描述 | 有些目标必须被切断，不是因为憎恨，而是因为协议如此写着。 | 刀锋所向，无关私怨；指令既下，眼前的猎物便唯有授首一途。 | 被动语态加二元解释 |
| 能力提示 | 被她注视的人，往往把屈服误认作自己的心愿。 | 九尾舒展，媚术通神。凡与她四目相对者，往往甘心俯首听命，犹自以为遂了平生所愿。 | 「被…把…」西式被动，主语绕 |

---

## 二、标准双语文案模板（可直接复用的结构骨架）

### 模板 A：原版风两难事件（Dilemma 完整四件套）

当写入 `.loc.tsv` 时（遵循原版段末省句号、`\n\n` 分段、Choice Label 2~6 字、Choice Title 1~2 句角色理由）：

```tsv
dilemmas_localised_title_<mod_prefix>_<event_key>	<4~7字短标题，如：边关军饷之争>	false
dilemmas_localised_description_<mod_prefix>_<event_key>	<第1句：直接切入异变或争端>。{{CcoCampaignEventDilemma:FirstTargetFactionNameWithIcon}}与{{CcoCampaignEventDilemma:SecondTargetFactionNameWithIcon}}各自呈上急报，均要求优先获得这批军械。\n\n<第2段：点出两难约束与分支代价>。若将火炮调往北境，关隘防线将固若金汤，但南路商队恐难抵御劫掠；若分兵护卫商路，前线守军又将独自直面风暴。你准备如何裁夺？	false
cdir_events_dilemma_choice_details_localised_choice_label_<mod_prefix>_<event_key>FIRST	增援北境关隘	false
cdir_events_dilemma_choice_details_localised_choice_title_<mod_prefix>_<event_key>FIRST	关隘一旦失守，身后万民皆无宁日。先把重炮推上城头！	false
cdir_events_dilemma_choice_details_localised_choice_label_<mod_prefix>_<event_key>SECOND	护卫南路商队	false
cdir_events_dilemma_choice_details_localised_choice_title_<mod_prefix>_<event_key>SECOND	没有粮饷与铜铁，再坚固的城墙也守不住多久	false
```

对应同步写入目标项目要求的英文版：

```tsv
dilemmas_localised_title_<mod_prefix>_<event_key>	The Border Munitions Dispute	false
dilemmas_localised_description_<mod_prefix>_<event_key>	Urgent dispatches have arrived from both {{CcoCampaignEventDilemma:FirstTargetFactionNameWithIcon}} and {{CcoCampaignEventDilemma:SecondTargetFactionNameWithIcon}}, each demanding priority over the latest shipment of artillery.\n\nSending the guns north will bolster the passes against imminent assault, yet leave the southern trade routes exposed to raiders. Conversely, diverting escort forces to the roads will safeguard our coffers at the expense of the garrison's firepower. Where shall the munitions be deployed?	false
cdir_events_dilemma_choice_details_localised_choice_label_<mod_prefix>_<event_key>FIRST	Fortify the Northern Passes	false
cdir_events_dilemma_choice_details_localised_choice_title_<mod_prefix>_<event_key>FIRST	Should the gates fall, nothing behind them will survive. Bring the cannons to the walls!	false
cdir_events_dilemma_choice_details_localised_choice_label_<mod_prefix>_<event_key>SECOND	Escort the Southern Convoys	false
cdir_events_dilemma_choice_details_localised_choice_title_<mod_prefix>_<event_key>SECOND	Strong walls mean little if the treasury runs dry and the soldiers starve.	false
```

---

### 模板 B：原版风突发事件（Incident 三件套）

```tsv
incidents_localised_title_<mod_prefix>_<event_key>	<4~6字短标题，如：古墓重见天日！>	false
incidents_localised_description_<mod_prefix>_<event_key>	<起因：1句交代发现或战果>。<过程：1~2句描写细节或冲突>。<结论：1句点明对当前局势的影响，自然衔接下方Payload奖励>！	false
incidents_button_text_<mod_prefix>_<event_key>		false
```
*注：普通突发事件 `incidents_button_text_` 的 `text` 列留空（使用原版默认打勾按钮）；仅重大剧情章节面板填写 `继续` / `Continue` 或 `承知` / `So be it`。*

---

### 模板 C：神兵/器物与传奇人物三层背景文案（无双/总督规范）

1. **三句话神兵小传（以人铸物 → 战地意象 → 传承戒律）**：
   - **第 1 句（缘起与铸造）**：交代某场具体战事或险境中，何人以何种代价（断矛、残旗、炉火、虎牙）铸就此物。
   - **第 2 句（器物特征与细节）**：描写器物上的纹路、微光、声响或军中习俗。
   - **第 3 句（精神戒律）**：以一句凝练的誓言或告诫收尾（如 `甲内至今刻着最初的赐谕：身后尚有一人未退，披甲者便不得独归`）。
2. **一至二句话装备/技能卡片描述（LOC 落表用，25~45 字）**：
   - 提炼器物或技艺的核心意象，不写数值（如 `这柄战锤承载着王庭旧日的重量，每次落下都像为失序世界定下界线`）。

---

### 模板 D：战役剧情设计稿卡片（Markdown 审阅稿格式）

当用户在设计阶段要求编写「事件设计稿 / 剧情文案稿」（尚未生成 TSV）时，采用稳定草稿键与叙事/提示分离格式：

```markdown
### <event_id>_title

<!-- text:<event_id>_title -->
<事件标题>
<!-- /text -->

### <event_id>_body

<!-- text:<event_id>_body -->
<第一段：局势与冲突起因。>

<第二段：各方利害与眼前的抉择。>
<!-- /text -->

### <event_id>_hint

<!-- text:<event_id>_hint -->
<纯机制说明：触发条件、费用、持续回合、具体数值效果与路线锁定提示，不混入 body。>
<!-- /text -->
```

---

## 三、存量文案批量润色实战（《无双英灵录》864 条）

2026-11 对《无双英灵录》全部人物、技能、法术、专属装备、坐骑与特性背景做了一次整包返修，共 864 条记录、684 个句组，覆盖 10 个 `.loc.tsv`。做法与结果可直接复用：

- **分类**：`rewrite` 227 条、`polish` 421 条、`optional_empty` 32 条、`keep` 4 条；落盘后实际变化 645 条（3 条建议与现文一致），653 行（含 8 行重复键）。
- **审阅单**：调用方自己的审阅单生成器 生成自包含 HTML，按 30 个角色分组，头像内嵌为 WebP data URI，支持筛选与复制结论。
- **批次数据**：调用方自己的批次数据，每条为 `键 → (新文本, 标签, 改动理由)`。

四个真实踩坑点：

1. **不能拿 `git HEAD` 当基线**：工作区里已有未提交的坐骑退役改动（删行、移动条目），按 HEAD 比对会把这 10 行算成这次批量润色的破坏。
2. **同一键可能有两行**：`character_skills_localised_description_wyccc_lord_wangyuanji_skill_mount_barded_warhorse` 等在文件里以 `true` 和 `false` 各出现一次，两行都要替换。
3. **换行不能重排**：同一个 `.loc.tsv` 里 CRLF 与 LF 混排，写回要按行保留原结尾，不能用统一换行重写整个文件。
4. **英文合集不是 1:1**：这批 681 个键里，英文合集只有 4 个有对应条目（3 条同步、1 条保留），其余从未收录。先查再同步，不要凭空补 600 条英文。
