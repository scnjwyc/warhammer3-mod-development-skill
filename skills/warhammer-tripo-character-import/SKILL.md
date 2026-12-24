---
name: warhammer-tripo-character-import
description: 为 Tripo 制作并交付独立建模视图，或将 Tripo 与其他无可靠战锤骨架的 AI 人物模型导入全面战争：战锤3；处理 FBX/GLB、头身拼接、分区减面与LOD、原版骨架绑定、宽袖裙裤权重、人物与坐骑的盔甲刚性及手袖变形检查、贴图材质、RMV2 转换及后台 Asset Editor 动作预览。用于新移植或修正现有移植；已有光荣原生骨架与动作的角色优先使用对应移植 Skill。
---

# Tripo 角色导入战锤3

Tripo 角色接入导入的攻击动作后，必须在最终绑定、缩放和装备上逐招验收。 执行[攻击动作导入后的逐招验收](../warhammer-mod-development/references/imported-attack-acceptance.md)，并交付逐招结果。

把用户提供的 AI 模型做成可复建的战锤角色资源，以用户指定的终点验收。经验来自桔梗的双 FBX 拼接、humanoid01b 绑定、五网格转换及实际 AE 动作预览；不要求未来角色使用相同骨架、动作或造型。

## 先确定本次终点

从当前请求和已有约定确定：制作建模参考图、模型修正、AE 动作预览，或进一步接入现有 MOD。仅要求建模参考图时，到各视角独立交付即完成。已明确的终点直接沿用。用户只改发色时，聚焦贴图、材质和相应预览；用户指定 AE 即完成时，到 AE 后交付，不追加兵牌、DB、Pack 或游戏接入。

保留原始 FBX/GLB 和贴图只读，在独立角色源目录制作。读当前文件、构建清单和实际产物，再决定修改位置。把模型、坐标变换、骨架、动作、材质和输出路径写入本地清单；案例的骨名、分量编号、比例与阈值只是示例。

Agent 不启动或重启游戏。AE 默认通过程序库在后台转换，通过独立 Windows 桌面进行实际界面预览，不切换输入桌面、不发送真实鼠标键盘输入。

## 按当前阶段读取

| 当前工作 | 阅读 | 得到的可检查产物 |
|---|---|---|
| 制作 Tripo 建模图，或选源、分部件、拼头身 | [01-source-and-splice.md](references/01-source-and-splice.md) | 各视角独立 PNG，或来源哈希、逐角 UV、部件标签、拼接模型 |
| 导入模型、手脸细节丢失、减面与 LOD | [09-mesh-optimization.md](references/09-mesh-optimization.md) | 逐档面数、保护区域和同镜头动作对照 |
| 选原版骨架、适配姿态、修权重 | [02-skeleton-and-weights.md](references/02-skeleton-and-weights.md) | 原版 bind、绑定模型、动作形变指标 |
| 新导入或返修带甲人物、骑手、车炮组、坐骑与战兽 | [10-armor-deformation.md](references/10-armor-deformation.md) | 甲片与软组织分区、逐动作形变峰值、手袖和接缝同帧对照 |
| 烘焙、DDS、PBR 润度、AO/假 SSS、肤色与发色 | [03-textures-and-materials.md](references/03-textures-and-materials.md) | 通道/mip 检查、3D AO 与分区 material_map、AE 前后对照 |
| GLB 转战锤格式、离线回读 | [04-build-and-readback.md](references/04-build-and-readback.md) | RMV2、wsmodel、材料文件、回读报告 |
| 在真正 AE 里播放与录制 | [05-isolated-ae-preview.md](references/05-isolated-ae-preview.md) | 槽位回执、截图、实际 AE 录制 |
| 用户要求游戏接入 | [06-optional-game-integration.md](references/06-optional-game-integration.md) | 本地接线与映射 Pack；实机由用户执行 |
| 游戏接入时自定义动作表，或转向/追击罚站 | [08-animation-slot-completeness.md](references/08-animation-slot-completeness.md) | 全槽用途、待机误接、方向角度、生成器与容器一致性 |
| 追溯经验、判断分享包观点 | [07-case-and-provenance.md](references/07-case-and-provenance.md) | 已验证范围、已知问题、参考出处 |

工具随包提供，入口与输入契约见各专题。C# 适配器基于 AssetEditor.CN 3.0.0 / .NET 10；从用户安装目录引用库，不包含 AE、原版游戏资源或桔梗模型。版本不同时先检查接口，不把编译成功等同于运行验收。Python 几何工具需要 NumPy；发色工具另需 Pillow、SciPy；Blender 脚本由 Blender 自带 Python 执行。

## 推进与验收

所有新导入模型默认尽量减面。按[减面和 LOD](references/09-mesh-optimization.md)对照原版分部位面数，保留手、脸、细缝和关节，用最终资产逐档比较。

1. 先找到同类成功角色与合适原版骨架/动作，比较身高、关节、武器和目标动作。无可靠源蒙皮时按目标骨架绑定。若源身体与手指已有可靠蒙皮、强行套骨会破坏比例，可保留源身体与权重，建立适合其关节位置的专属骨架，再逐节点重定向原版动作。实施与验收见 [保留原身体，用原版动作驱动专属骨架](../warhammer-mod-development/references/rmv2-skeleton/index.md#保留原身体用原版动作驱动专属骨架)。
2. 有硬甲或硬饰时，绑骨前先按[盔甲形变检查](references/10-armor-deformation.md)划分甲片、连接带和手袖保护区。每次改权重、减面或换动作后，用最终各档模型复测甲片内部与跨界边。若肩甲稳定但袖身被压扁、接缝拉长或握持变差，回到分区修正，再推广到共用身体的其他兵种。
3. 静止姿态通过后，用真实原版动作检查待机、走跑、冲锋、攻击、远程动作（适用时）、受击和死亡。脸/眼、手腕、袖口、裆部和膝盖分别观察。
4. 源模型、GLB、RMV2 回读与实际 AE 截图逐层对应。文件哈希和动作来源随报告保存，改模型后旧截图不能继续充当新版本证据。
5. 可复建后交付源文件、转换产物、预览和已知问题。区分“离线检查通过”“AE 界面已预览”“源 Pack 已保存”“用户游戏实测”。

遇到爆模先检查矩阵方向、bind/skin 语义和骨序；衣物拉丝再检查部件标签与权重；远景色斑检查材质隔离、图集空白和 mip。不要先靠改骨架位置、改截图或全局涂黑掩盖问题。

## 同包配套技能

当前技能覆盖模型到 AE 的核心流程，可以独立分享。后续接线直接读取同包内的以下技能与参考：

- [warhammer-mod-development](../warhammer-mod-development/SKILL.md)：动作、运行机制、Pack 工作流及外部资源专题。
- [RMV2 骨架修复](../warhammer-mod-development/references/rmv2-skeleton/index.md)：现有 RMV2 骨序、蒙皮与坐标修复。
- [角色贴图](../warhammer-mod-development/references/character-textures/index.md)：原版材质语义和复杂贴图处理。
- [角色创建](../warhammer-mod-development/references/character-creation/index.md)：用户要求新增传奇角色时的身份、生成链、Variant Selector 与画像接线。
- [美术](../warhammer-mod-art/SKILL.md) / [本地化](../warhammer-mod-translation/SKILL.md) / [文案](../warhammer-mod-copywriting/SKILL.md) / [UI](../warhammer-ui/SKILL.md)：画像、文本和 UI 的独立后续工作。

以当前用户要求和目标项目规则为准。技能文档不是上传、发布、修改其他 MOD 或启动游戏的授权。
