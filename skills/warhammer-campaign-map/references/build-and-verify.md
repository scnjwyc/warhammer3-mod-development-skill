# 编译和验收

## 对齐同一个地图版本

1. **冻结当前基准。** 从源码、映射 Pack 和最近成功的构建读取地图 ID、范围、世界宽深、栅格轴向与分辨率、地块与战略格比例、正式开局。使用目标游戏的同类战役作二进制格式和资源结构参照。已运行的模组、序章、超凡帝国与扩展战役可能采用不同的图层、表和入口，按实际文件核对。仅改景观的任务通常只需重编受影响的地形资源。
2. **统一坐标。** 经纬度先走同一投影，再转换成图像像素、战略格和世界坐标。南起的格行与北起的栅格行要显式换算，逐个核对奇偶列偏移、半像素中心和世界 Z 方向。记录城镇整格占地、路网、河口、海峡登陆点、禁行格和水陆分布。参考城和河口可用于发现整图上下翻转、偏半格或海岸漂移。
3. **尺度和网格。** 明确比例改的是边长还是面积。两轴各乘 0.9 时，面积约为原来的 81%。缩放由同一组输入重算高度、海床、像素索引、地块、海岸、坐标、模型和树木落点。高度和颜色可采用连续重采样，材质索引和区域颜色用离散重采样。河宽、切线、水面多边形、桥头和景观 Transform 一起换算。根据目标分辨率核对缩小后的城基、视距、道路弯道和登陆间距。
4. **逻辑版。** 新增或移动城市时，同步地图地区、城址、行省主次关系、建筑槽、开局派系及对应 Loc（仅项目启用多语言时同步英文等译本）。稳定沿用原有城市和地区 ID，新增地区追加到 `map.hex` 列表末尾，替换对象时清理旧键。拆分既有大区时，仅在目标旧区内做六角格多源测地线 Dijkstra（附轻量山地高差代价使边界沿山脊走），保证主陆块单连通且其余地区逐格不变。继承《三国》`map.hex` 的边缘区先核查原图北界遗留禁行位（东亚约 `row 640..699` 的 `byte2 & 8`）与假河边位（`byte4`），按当前编译高程、坡度和内陆湖重算禁行，封堵开局军队不可达的孤立山地小口袋（可避免 CAIME `HLCIGenerator` 触及 255 上限），再用 BFS 验证全图新旧陆城均可到达。导出 `map.hex`、区域 lookup、`map_data.esf` 和 `pathfinding.ppd`，按目标战役生成 HLP、SPD。独立核对区域、城址、道路边、两端登陆和海峡接驳。作者画的一条线、地块上的一条路和军队通行是三项独立数据。进行开局生成前检查城市占地无重叠、道路无意外断点、禁行区无误伤城路。
5. **渲染版。** 分区改造每次从冻结的改前干净基线重算，对已验收邻区海岸输出显式锁定指标（`max_h_diff = 0.0`）。从同一套 Terry 源编译逻辑高度、渲染高度、法线、相机高度、地块与遮罩、`global_map`、`global_props.bin`、树表和河流。确保近远景地块、地表数组及索引同源。`map_data.esf` 更新后用新版 `map_data.esf` 重烘焙 `global_props.bin`（刷新物件归属地区键）并清理新城市占地圆内树木后重烘焙 `trees.campaign_tree_list`，其余已验收贴图可原样保留。成品用目标版本实际编译器打开回读，检查极值、局部地形截面、误差、未覆盖地块、森林是否入水、模型离地值以及引用资源；河流须沿中心线按 `0.5 px` 步长回读压缩后 BC6H `full_height_map.dds` 核验零埋没样本，内陆湖盘核验 16 个边界点全埋入岸缘。全图误差平均值只能辅助判断，陡崖、城基、桥头与关键海岸要看局部。
6. **入口和开局。** 借同类原版入口查卡片、战役键、派系选择、数据文件和本地化；按用户指定的兼容范围验证。地图 ID、地图目录、lookup、地图和战役 DB 行、城名字串、开局记录及实际 Pack 应指向同一地图和版本。开局通过游戏引擎的开局生成流程生成（`user.script.txt` 写 `mod "<pack>";`、`process_campaign_startpos <campaign>;`（战役名**不加引号**，加引号会被静默跳过）与 `quit_after_campaign_processing;`），回读城市、区划、引用、兵力与所有权，并执行下方 **ZOE_BLOCK 审计与修补**直至全图 `empty_zoe = 0`。`startpos.esf` 必须与同轮 `map_data.esf`、`pathfinding.ppd`、`hlp_data.esf`、`spd_data.esf` 成套写入；正式发布 Pack 删除全部临时 `db/start_pos_*` 生成表，并清理临时 `user.script.txt` 与 `data/campaigns/<map>/startpos.esf` 松散输出。只有目标 Pack 的 DB 被改动时按项目规则跑 RPFM Error 诊断，区分已解释的自定义地图键基线项和本轮新增实际缺项。

## 开局 `ZOE_BLOCK` 审计与 ESF 回包（防城牌漂移）

- **现象与根因**：`startpos.esf` 编译期的局部 6 邻域卡口校验会对距离海岸或山地禁行缓冲格仅 2 格的城址否决全部 ZOE 格（含 1 格回退），写出空的 `SETTLEMENT -> ZOE_BLOCK`（`count = 0`）。运行时空 ZOE 使 `recompute_zoe_aabb` 保留 `(+FLT_MAX, +FLT_MAX, -FLT_MAX, -FLT_MAX)`，城牌锚点偏移溢出为 `±Inf`：镜头正对城市时 `clip.w = -Inf` 被剔除消失；镜头偏离时 `clip.w = NaN`，投影函数 `ucomiss(NaN, 0.0f)` 误入零分支返回 `NDC(0, 0, 0)`，将城牌钉死在屏幕正中心。
- **修补方法**：每次重编 `startpos.esf` 后，全图扫描每座城的 `SETTLEMENT -> ZOE_BLOCK`。若存在空数组，按引擎原生单格城编码（`blen=0x07, cnt=0x01, elen=0x06, 0x07 <u16_le col>, 0x07 <u16_le row>`）补入该城精确中心格 `(col, row)`，并同步重算祖先节点 varint 长度与 ESF 头部字符串表偏移；用 `pathfinding.ppd` 核验补格后邻接可通行格连通性未被阻断。东亚项目直接运行 `mod/东亚/fix_startpos_zoe.py`。
- **ESF LZMA1 无 EOS 约束**：CA `startpos.esf` 的外层 `COMPRESSED_DATA` 要求**无 EOS 标记**（`writeEndMark=0`）的原始 LZMA1 流，并复用 `COMPRESSED_DATA_INFO` 原 5 字节 `props`（如 `5d 00 00 04 00`）与精确解压长度（`0x18` 三字节大端）。改用 `7z.exe` 单文件打包（`-t7z -m0=LZMA:d=<dict>:lc=<lc>:lp=<lp>:pb=<pb> -mf=off -mhc=off -mhe=off -mx=5`）并截取 32 字节签名后的原始流（Python 标准库 `lzma` 会强制追加 EOS 标记，不可直接写出）。
- **验证与生效边界**：写出前依次通过（1）零改内层 ESF 逐字节往返、（2）`FORMAT_ALONE` 精确长度解压且 `eof=True`、零 `unused_data`、（3）内层 ESF 全树严格遍历、（4）`--dry-run` 二跑确认 `empty_zoe = 0` 且未改动城 ZOE 不变。`ZOE_BLOCK` 在开局时序列化进存档，修复仅对**新开档**生效。

## 工具和东亚项目入口

- Terry 工程承载高度、材质、海床、物件和河流图层。东亚位于 `mod/东亚/project-kit/raw_data/terrain/campaigns/`。逻辑源在 `project-kit/raw_data/EmpireDesignData/campaign_maps/`。地图范围和物理尺寸以当前 `source-summary.json` 为准。
- CAIME 用于战略格与寻路，Assembly Kit 的 `MapDataBuilder.x64.exe` 用于 `map_data.esf`，AtlasWH3 及东亚的 `compiler/FlatTerrain.csproj` 负责地形、地块、查找纹理和 HLP/SPD 的生成或回读。隔离目录跑 `FlatTerrain.exe` 编译时，设 `WYCCC_3K_MAP_ASSETS=<mod>/compiled` 以解析自制 `wyccc_3k/` 资产；执行 `--build-tiles` 须调用同目录含 `libSkiaSharp.dll` 的构建（如调用方隔离工具目录中的 `FlatTerrain.exe`）。`MapDataBuilder.x64.exe` 遇中文等非 ASCII 路径会 `0xC0000005` 崩溃，且 Assembly Kit XML 必须无 UTF-8 BOM；通过纯 ASCII NTFS 联接（`mklink /J`）挂载隔离沙箱，补齐 `db_version.txt`、`_kv_rules.xml` 与种子 `map_data.esf` 后执行 `process=map_data`。修复版 `CAIME.exe` 可经反射加载 `MapHexFile` 与 `DatabaseViewModel` 离线调用 `PathfindingExporter.Export` 生成 `pathfinding.ppd`（核对 `VerifyRegionIndices=True` 与零 HLCI 报错）。RPFM 用于 Pack 资源的核查与导入。已有工具优先查调用方项目自带的地图工具说明（如 `wh3-map-lab` README），使用当前可用且在项目内核对过的构建。遇到格式差异时先用小样本和原版同类文件做往返验证。
- `build_campaign_grid.py` 和 `japan_roads.py` 分别构建格网与地形约束下的道路。全量重建前先核对 `japan-roads.json`、城镇与行省计划、最新格网报告、`mountain-walls.npy` 及景观预设。旧阶段脚本里写死的城市列表、分辨率或原版样本，须与本轮输入一致。用当前地图验证，替换城镇后要特别检查按城名分配景观的脚本是否仍覆盖全城。
- `build_native_landscape.py` 可查原版道路地块、路灯、岸线和地表的落地方法。乡野布局查 `japan_district_scenery.py`，山体及雪线查 `build_mountain_passes.py` 和 `refine_mountain_relief.py`。这些是项目实现实例，其他地图用本项目的等效工具即可。

## 实机进图截屏复测（需用户明确授权）

1. **授权与启停门控**：仅在用户明确要求实机验证时启动游戏（授权不延伸到后续修改轮次）。启动前确认新编译的源 Pack 已保存且未占用；测完立刻关闭 `Warhammer3.exe` 并核对 `Get-Process -Name 'Warhammer3'` 为空，避免残留锁住 Pack。
2. **纯净播放集与全新开局**：通过 Wyccc 启动器切到目标地图专用精简播放集（仅启用待测地图 Pack，如「东亚实机验证」）再启动。进入主菜单走「战役 → 新建 → 目标战役 → 开始战役」开全新档，绕开「继续战役」（易误载其它地图旧快速存档，且旧存档会固化历史 `ZOE_BLOCK` 等开局数据）。
3. **桌面操作与截屏通道**：本机非交互命令行里的 Python `ImageGrab`/`ctypes` 无法操作可见桌面，统一使用 `agent-desktop` 插件：
   - 截屏调用 `screenshot` 并指定 `screen: "0"`（不要传 `monitor-xxxxx` 设备 ID）。
   - `mouse-click` / `mouse-wheel` 若报封装参数错误，用同起止坐标的 `drag({ from_xy: "X,Y", to_xy: "X,Y", headed: true })` 执行可靠点击；发键用 `press({ combo: "..." })`（参数名为 `combo`），按 `End` 可将歪斜的战役镜头复位朝北。
4. **小地图网格标定与镜头落稳**：
   - 先落到 3D 战役视距后截 1 张图，用脚本裁剪右上角小地图并叠加 `10px` 屏幕坐标网格；结合黄色视锥与鼠标悬停显示的 `地区:` Tooltip，用两座已知地标算出精确换算比例（例如 `2560×1440` 下东亚小地图约 `35 map px / minimap px`），直接定点飞往目标区域，不要盲点猜测。
   - 点击小地图后战锤 3 镜头约有 `0.5–1.5s` 平滑滑行，须等镜头落稳再截屏，并通过画面地标与 Tooltip 确认落点后再评估（切忌把飞行途中的画面当成目标点）。
5. **多视角严审与归档**：
   - 每个重点修改区至少从 **核心近景、南/北入口、外围过渡带** 拍 3–5 个视角，顺带检查背面穿山残段（如长城/桥头）、非雪地错位雪树、孤立异色山体与草地 1px 直线法线缝。
   - 筛选代表性验收原图归档到项目验收目录（禁止塞进文档目录或散落桌面；设计稿目录仅存放中文命名的正式设定与设计稿），汇报时客观分开列出已达标部分与实机发现的残余瑕疵。

## 出包验收口径

按地图变动范围核对项目源和正式 Pack。改城时从候选地图、导航与生成后开局同时核对城址、城名和路网。改景观时从输出的真材质索引及模型落点确认更新已写入。保持原版和第三方供体只读，遵循项目的启停游戏、Pack 写入与发布范围。离线报告记录真实完成的检查，只有进入新战役并在对应镜头核对后才标记实机视觉通过。