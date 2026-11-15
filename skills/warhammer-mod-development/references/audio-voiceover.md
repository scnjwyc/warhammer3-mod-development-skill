# 战锤3角色语音与Wwise声库

用于原视频切音、角色独立配音、VO声库制作，以及仍播原版、无声、战斗正常但大地图电流声的排查。游戏版本、工具版本和只读参考应随本次产物记录；离线通过与用户听到正确声音分别报告。外部战舰的引擎循环、炮声、船钟、DAT 登记附包和 HIRC 顺序坑位见[大和号移植坑位清单](yamato-port-lessons.md)。

## 从录屏制作素材

用 `ffprobe` 读取真实时长、音轨、采样率和声道。先保留原音轨或无损工作母带，再剪独立台词；录屏有连续背景音乐时，以字幕出现/消失和人工核对确定边界，不能仅按静音切分。淡入淡出不应切掉词头、词尾。清单记录源视频、起止秒数、原作情境、可见字幕、目标用途和采样哈希；屏幕中文字幕不等于日语转写。

按用户指定的动作类别和数量选片；长句、含其它角色姓名的对白、受伤/死亡声分别标注，不把不适合的台词硬填进指令池。保留原切片与处理版供比较。可先用48 kHz、单声道PCM16，轻度高低通、降噪、统一音量并做数毫秒淡入淡出；参数按原片调整。普通降噪没有消除背景音乐，不能写成人声分离成功。

自包含试听页可内嵌MP3，WAV作为制作母版。音频、运行时 `.wem/.bnk/.dat`、内嵌音频的试听页和素材压缩包按项目 `.gitignore` 保留本地；提交脚本、台词时间点、分组和必要验证摘要。已被Git追踪的音频需移出索引，保留磁盘文件。

## 原生VO接线

先检查实际使用的 `main_units`（步行、坐骑和其它形态）、`agent_subtypes`、`audio_vo_actor_groups`，再逐层核对：

`角色/单位 → actor group → VO_Actor + VO_Culture → Dialogue_Event路径 → 随机容器 → Sound → WEM`

独立actor group可只填一个同名 `vo_actor_1`。独立语音文化同时核对 `main_units.audio_voiceover_culture`、`audio_voiceover_culture_override` 和 `agent_subtypes.audio_vo_culture_override`；DB最终值必须与事件树中的文化一致，尤其注意跨派系生成和坐骑。修改现有主键时保留完整行的其它字段。

本地参考“英灵召唤”使用自定义actor和文化：`lin_vo_actor_*`、`lin_vo_culture_Summon_Servant`；其声库位于全局 `audio/wwise/`，BKHD语言是 `english(uk)`，Sound的SourceBits是1。参考“贞德”借用原版Repanse actor并替换声音，不是独立actor示例。参考Pack只读，不能将其角色、音频或整张原版表导入目标Pack。

`VO_Actor` 与 `VO_Culture` 是不同的事件参数。逐事件读取当前原版参数顺序和类型后构造路径；不要假定所有事件均为“文化、演员”。原生三类常用入口：

| 用途 | 战役 | 战斗 |
|---|---|---|
| 选中 | `campaign_vo_selected` | `battle_vo_order_select` |
| 移动 | `campaign_vo_move` | `battle_vo_order_move` |
| 攻击 | `campaign_vo_attack` | `battle_vo_order_attack` |

每类的随机池包含用户要求的完整台词，使用洗牌/避免重复设置；不把不同指令混进同一池。其它条件可采用原生Any（ID 0），但actor/culture必须对应DB。

## 声库与混音器

以本机原版和当前AssetEditor生成器为格式基准。已用格式为WH3 V136（BKHD `0x80000088`，project ID 2361）；版本更新后重新确认。Wwise ID为小写名称的FNV-1，不是FNV-1a；分配新媒体、播放对象、actor和culture时检查对应命名空间冲突。

容器连接原生VO Mixer，而不是复制参数后换一个根Mixer ID。当前参考战役Mixer为306196174，战斗orders Mixer为1009314120；这些是版本实例，不是跨版本固定接口。战役可以直接引用已有Mixer。战斗按AssetEditor `AddBattleVoiceActorMixer` 生成：保留原版NodeBaseParams，Children只声明本库前面已写入的目标对象。“英灵召唤”的77个Mixer子节点均在同库定义。不要把Dialogue_Event整树合并规则套到Mixer，不要将原版和其它角色库的子节点全部塞进每份Mixer；父Mixer可外部引用与当前库声明子节点是两回事。

Sound的codec、stream type、SourceBits、WEM头部、文件路径及BKHD语言须一致。插件 `0x00040001` 是 **Wwise Vorbis**，`0x00020001` 才是ADPCM，`0x00010001` 是PCM。只读参考“英灵召唤”和本机原版战斗普通语音使用Vorbis，参考WEM的RIFF fmt标记为 `0xffff`、长度66；应直接解析媒体确认，不能只凭插件整数猜格式。曾制作的PCM版可被vgmstream无损解码，但用户实测三人无声，故该结果不能证明WH3接受此播放链。WAV改扩展名不能代替制作WEM。

优先使用与目标游戏匹配的Wwise转换器。没有本机Wwise CLI时，可用 `pas2k/wav2wem` 路线，并固定源码提交、记录编码器哈希和参数。无双英灵录使用提交 `38e916953bec63862b13b449d780d1303a1bf29c`、`-q 6 -no-hash`（王异为q8），将48 kHz mono PCM16母版转为Wwise Vorbis；**编码后必须按下节核对并修正实际setup标识，该提交的原样输出并非完整可用路线。** 更改编码时同步更新HIRC Sound插件和媒体大小，并逐对象验证其它字段未变。

Vorbis是有损编码，验证应比较采样率、声道、样本数、非静音、削波、波形相关性、整体增益和重建误差，不要求PCM字节相等。无双英灵录q4有一段未过项目20 dB误差信噪比阈值，q6的36段最小值为22.63 dB；这是该批素材的验证条件，不能机械当作所有音频的通用听感标准。

原生 `.wem` 应以音频条目导入，核对当前RPFM导入选项及音频路径，再保存映射Pack。流媒体能否读取与普通资源解包是不同检查；Pack全局压缩设置不能证明单个音频条目的实际压缩状态。仅改音频时不为校验再次打开或回读Pack，若已有日志或用户结果指向压缩问题，再针对该故障调查。

## Vorbis setup标识与大地图杂音

遇到“战斗语音正常，大地图只有沙沙声/电流声，恢复原版配音的角色正常”，先对照两个场景是否引用同一媒体，再检查WEM的setup标识；单文件被vgmstream正确解码，不能排除游戏内配置缓存冲突。固定版本wav2wem将 `fmt.uHashCodebook` 写成常量 `0x20CEF588`，实际setup会随编码配置变化，必须依据内容计算。

对本项目的WH3 Vorbis格式（`fmt`长度 `0x42`、tag `0xffff`），解析RIFF的 `fmt ` 与 `data` 块，按以下算法验证。偏移均相对于对应块的内容，不固定使用整个文件的绝对偏移：

```python
import struct

setup_offset, audio_offset = struct.unpack_from("<II", fmt, 0x28)
assert 0 <= setup_offset < audio_offset <= len(data)
setup = data[setup_offset:audio_offset]
assert len(setup) >= 2 and struct.unpack_from("<H", setup)[0] == len(setup) - 2
setup_hash = 2166136261
for byte in setup[2:]:
    setup_hash = ((setup_hash * 16777619) ^ byte) & 0xFFFFFFFF
assert struct.unpack_from("<I", fmt, 0x3C)[0] == setup_hash
```

这是原始二进制setup内容的 **FNV-1 32位**，不包括开头两字节的包长，不做名称哈希使用的小写转换，也不是FNV-1a。在原版与自定义媒体的对照范围内，同一标识应对应同一setup；质量档位、采样率和示例哈希仅用于复核，不能替代逐文件计算。

如果仅标识错误，只修正 `fmt` 内这四字节并更新制作报告哈希；音频包、长度及其它字段应保持一致，修前后独立解码的PCM应逐字节相同。制作器生成时计算，验证器从实际本地文件重新计算并拒绝不匹配结果，避免重建时复发。随后按 [源Pack流程](pack-workflow.md) 导入并保存，由用户完全退出后重开游戏，分别复测大地图与战斗。

**2026-10-24实测教训：** 无双英灵录保留9人的108段媒体有两套setup，却全部使用 `0x20CEF588`；该值还与四段原版大地图22,050 Hz媒体的不同setup撞号，战斗orders核心库未引用这四段。按内容计算后，96段q6媒体为 `0x1C16EBEE`，王异12段q8媒体为 `0x5921D930`。仅改四字节标识并同步源Pack，108组修前后解码音频完全一致，用户随后确认“目前语音正常了”。这支持本轮修正有效；没有引擎缓存跟踪或逐角色/事件的实测矩阵，不扩写为这些项目均已逐项验收。本段保留该案例的输入差异、最小修改与验证边界；复用算法无需取得来源项目的制作记录。

## 合并共享Dialogue_Event

给原事件添加自有actor路径时保留全部原版分支。原生决策树存在提前终止叶节点；读取时结合声明深度和合法子索引边界判断，不能把非零Sound ID误当成空子树。写回后逐路径比较原版 `(路径 → AudioNodeID、weight、probability)`，不只比较节点数量。

**同一MOD的多个角色也会覆盖同名事件。** 新增第二、第三名角色时，将全部角色的作者分支与当前原版合成完整树。可输出一个公共合并库；如果为了兼容既有布局保留多份同事件副本，每份都应带相同完整树。不能分别制作“原版+单个角色”的多个声库，让名字排序决定哪名角色还能发声。

区分播放库、供合并的作者库及运行时合并库。AssetEditor采用文件名排序控制覆盖先后；当前实现记录为降序加载，较小名称优先。检查实际启用的全部声库及语言目录，避免只在一个作者库中找到正确分支就宣布成功。

DAT可记录自有 `VO_Actor`/`VO_Culture` 状态供编辑工具识别；它不能替代正确的DB、树路径、混音器或播放对象。已有普通VO事件不因添加DAT就自动支持新分支。

## 自定义音效：事件、声库和触发链

外部载具、武器或其他战斗音效先按原作实际资源建立素材清单，分别记录用途、母带和 WEM 哈希、编码方式与目标事件。先用独立解码器核对媒体，逐层核对 Sound、Pool、Mixer、Action、Event、DAT 和行为入口；媒体解码成功不代表游戏已加载或实际播放。

### 事件登记与播放诊断

当前战锤3版本中，自定义 Action Event 的 `battle_sound_effect:is_valid()` 查询 DAT 初始化的事件名字字典；它为 true 不证明 Wwise Event 或 BNK 已加载，也不证明实际可听。选择已知原版事件为正对照、不存在的事件为负对照；两种查询对照成立后，再以 `battle_sound_effect:new()`、`load()`、`play3D()` 和 `is_playing()` 做有界试听，记录调用成功与否及 0、100、500、1500 ms 状态，结束时停止实例并清理定时器。原版炮击能播放而原版怠速不播放时，记录两个对照各自的结果；试听可听与单位行为触发分开判断。

诊断战斗 MOD 使用自身 `core:get_env()` 里的 `bm`，必要时通过 `core:get_static_object("battle_manager")` 取得；不能假定根 `_G` 持有 `bm`。脚本须限制作用对象、避免操作单位和镜头，并在提前结束时清理；项目禁止 Agent 启动游戏时，由用户完成游戏测试。

T-34 案例中，仅在主 Mod 放入自定义 DAT 时八个事件无效；经用户确认并保存只含相同 DAT 的 Movie 附包后，八事件变为有效。该例证明该组合下事件登记恢复，未证明所有 DAT 都需要 Movie，亦未取得实际挂载顺序；Movie 自动加载，应说明影响并遵守目标项目的 Pack 路径及授权规则。

### HIRC 顺序与声库绑定

自建 SFX bank 的 BKHD ID 与实际 bank 文件词干哈希一致，Play Action 的 bank 引用指向该 ID；DAT 中的 Event 名与 HIRC Event 和实际触发端互相对应。不可把 Event 名、音频元数据标签和 bank 文件词干当成同一个键。Wwise 名称 ID 使用小写名称的 FNV-1；所用格式与版本应先对照本机原版。

按每个容器的 `Children` 依赖排列 HIRC：Sound 先于所属 Pool，子 Pool／Mixer 先于声明它的容器，随后输出 Action 和 Event；检测缺失对象、重复 ID 和循环。`DirectParentID` 是反向引用，不作为 Children 的同向拓扑依赖；外部引用的原生父节点与本库声明的 Children 分开检查。克隆原版节点时保留非目标 `NodeBaseParams` 字节，并用独立解析器逐项对照；曾出现负随机音量被序列化成正大数，不能仅凭解析成功认定参数正确。

2026-11-07 T-34 受控对照：DAT 登记恢复后四种自定义试听仍无播放状态；仅重排 SFX bank 的 43 个对象并修正两条 Mixer 子节点前向引用，保持 HIRC 对象 payload、BKHD、WEM、VO、DAT、DB 等不变，并将诊断版本号更新。新版中四种试听在 500／1500 ms 都为 `playing=true`，用户随后反馈“现在成功了”。这强烈支持该案例的对象顺序是关键因素，但不能推广为全部无声问题的唯一原因；用户未逐项说明真实单位触发、空间衰减和停止行为。

### 车辆行为接线

发动机等持续音效检查实体音频类型、循环映射、分组和 Play／Stop 事件，结合当前原版速度／加速度 RTPC；仅为实际发声实体设置自有音频，辅助实体的静音类型需核对当前原版合法值。动画炮击／装填应检查实际加载的 `.anm.snd.meta`，由 `SoundTrigger_v10.SoundEvent` 指向 `audio_metadata_tags.key`，再由 DB 行指向 Wwise Event。每个播放对象核对 codec、媒体长度、语言和父 Mixer；实体行为及声音启停要由用户实际核验。

当前版本的 Battle 声库发现路径及过滤规则应以本机原版和实际版本核查；Asset Editor 的可创建类别列表本身不是引擎白名单，不能仅据此断定某个 bank 不会加载。

## 验证与故障边界

- 素材：句子完整、无重叠切片；分组数量正确；采样率/声道/峰值检查；Vorbis标识与实际setup一致，原版与自定义媒体间无异构setup共用标识；独立解码逐采样或按codec容差比较。
- DB：角色、所有单位形态、actor与文化一致；逐单元格比较，非目标字段不变。
- 声库：ID唯一、参数顺序/类型、父Mixer、池内媒体、全部原版路径、全部自有角色路径及同事件副本一致；战斗Mixer.Children逐项指向本库已写入对象，保留原版Mixer参数。
- Pack：依照 [源Pack流程](pack-workflow.md) 只导入变化路径并保存。本地音频/声库逐字节或按格式精确比较，DB逐单元格比较；仅对本次修改DB的目标Pack扫描Error。仅改音频、脚本或LOC时不追加Pack回读、重开或诊断。文档/技能无需导入游戏。

RPFM出现 `No Schema provided` 时检查同一MCP会话的 `is_schema_loaded`，重新选择 `warhammer_3` 并加载依赖后再导表。当前MCP的 `import_tsv` 覆盖已有PackedFile；新增表先用 `new_packed_file` 在完整目标路径建立对应版本的DB，再导入TSV。工具报告失败立即停止后续保存，不把“其它文件导入成功”当成完整接入。代理对 `set_game_selected` 的大响应报IPC frame limit时，可在本地直接使用同一RPFM HTTP MCP会话，读取并缩减输出；这仍是MCP，不需要先换CLI。

“文件一致、Error=0”只证明离线与Pack检查成立。妲己先后出现“仍播原音”和“选中/移动/攻击全部无声”的反馈，必须区分症状。三人战斗Mixer.Children改为各自三个池后，用户明确确认仍全部无声；不要再将该结构修正写成播放修复。用户同时确认参考MOD能发声，因此当前环境中的参考声库布局是有效对照。随后只改36个WEM及六个播放库中72个Sound的codec/size，用户于2026-10-23确认“现在可以了”。这是Vorbis方案在该环境可用的游戏内证据；不据此推断其它PCM用法一律不受支持。尽量一次改变一层，保留修前证据、代码与源Pack哈希，避免同时改编码、文化、事件和加载布局后失去判别能力。播放、音量和空间衰减分别记录，不把“能发声”扩大为所有场景均已验收。

## 复用已验证路线

新增角色前先检查源视频实际提供哪些声音。建模鉴赏视频可能前段只有模型、末段只有攻击/受伤短喊，没有对白；读取鉴赏菜单标签并按实际用途记录，不虚构字幕或将受伤/死亡声填入选中/移动池。素材缺类别时先完成提取，按用户选择接部分事件或等补充素材。文件语言按实际音轨确认，不能由系列名或中文界面推断成日语。

读者在自身工具链中显式配置已验证的Wwise Vorbis编码器，缺少时先完成可做的素材整理并报告缺少的工具，不将扩展名改为WEM或回退到未经验证的PCM制品。复用步骤为：保留原切片和48 kHz mono PCM16处理母版 → 按角色配置编码Vorbis → 计算并核验实际setup标识 → V136 Sound `PluginId=0x00040001`、StreamType=2、SourceBits=1、实际WEM字节数 → 原生Mixer与独立actor/culture → 合并所有已接入角色的共享事件 → 对本地媒体和声库独立解码/精确比较 → 导入保存 → 用户分别复测大地图与战斗。全局 `audio/wwise/` 与BKHD `english(uk)` 为来源项目已验证布局，使用前核对目标游戏版本；以上流程不调用来源项目的构建器。

新增第四名及以后角色时让素材、构建、验证、共享合并从同一份角色清单读取；检查旧脚本的角色枚举、固定“三人”断言和媒体数，避免只增加声库却漏掉共享事件。已有角色路径与已验证媒体应逐字节/逐路径保留。部分事件接入还要明确未提供事件的回退策略：只改独立actor而不补对应路径会导致那些事件无声。

## 依据与实例

- 本地“英灵召唤”工坊3552538974与“贞德”3808955266的只读Pack对照；实际Steam库路径由本机安装或项目映射取得。
- 无双英灵录案例的格式、编码、标识修正、解码比较与用户复测结果已摘要于本页。复用时建立自身素材清单，至少记录角色、源视频/音轨、切片区间、用途、actor/culture、媒体ID、编码参数、setup哈希和目标Pack；不需要作者的素材或私有脚本。
- [AssetEditor编译与命名](https://github.com/donkeyProgramming/TheAssetEditor/blob/master/Editors/Audio/Shared/AudioProject/Compiler/AudioProjectCompilerService.cs)、[声库生成](https://github.com/donkeyProgramming/TheAssetEditor/blob/master/Editors/Audio/Shared/Wwise/Generators/SoundBankGeneratorService.cs)、[vgmstream Wwise解析](https://github.com/vgmstream/vgmstream/blob/master/src/meta/wwise.c)。
- [wwiser插件ID定义](https://github.com/bnnm/wwiser/blob/master/wwiser/parser/wdefs.py)、[wav2wem转换器](https://github.com/pas2k/wav2wem)。

本页给出可离线阅读的接线与校验步骤；上述公开链接用于来源追溯及按需选择公共工具，不是额外的技能文件依赖。实际制作仍需使用者提供音频、目标游戏数据及所选编码/解码工具。
