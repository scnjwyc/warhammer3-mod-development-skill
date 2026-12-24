# 战锤3 MOD 开发技能包

包含开发、UI、光荣游戏角色移植、Tripo／AI 角色导入、本地化、美术、文案和战役大地图八个配套技能。角色创建、贴图批处理和 RMV2 修复仍作为开发技能内的按需参考。所需文档、术语、代码、UI 原始资料和索引均在 `skills/` 内，整体搬到其他目录后不依赖作者的工作区、个人技能目录、记忆库或私人脚本。

## 技能导航

| Skill | 用途 |
|---|---|
| [warhammer-mod-development](skills/warhammer-mod-development/SKILL.md) | DB/TSV、Lua、版本与证据、内存与反汇编、法术/动作、角色创建、语音、本地化、美术和 Pack 工作流 |
| [warhammer-ui](skills/warhammer-ui/SKILL.md) | TWUI XML、布局、CCO、运行时与离线查询 |
| [warhammer-koei-character-port](skills/warhammer-koei-character-port/SKILL.md) | WO4、DW9／DW9E 模型/动作/特效移植流程、原版与民间皮肤、全部动作 HTML 审核与报告生成器 |
| [warhammer-tripo-character-import](skills/warhammer-tripo-character-import/SKILL.md) | Tripo／AI 人物模型建模图、头身拼接、分区减面与 LOD、原版骨架绑定、盔甲刚性与手袖形变检查、贴图材质、GLB 转 RMV2 及后台 AE 动作预览 |
| [warhammer-mod-translation](skills/warhammer-mod-translation/SKILL.md) | LOC/TSV 翻译、术语查证与术语快照、效果文本规范、存量润色、换行校验脚本与批量落盘 |
| [warhammer-mod-art](skills/warhammer-mod-art/SKILL.md) | 主动/被动技能图标、普通单位兵牌与信息图、角色立绘与 porthole、500×500 MOD 封面 |
| [warhammer-mod-copywriting](skills/warhammer-mod-copywriting/SKILL.md) | 两难事件、突发事件、任务、战报、派系口吻矩阵、背景文案与旧稿批量润色 |
| [warhammer-campaign-map](skills/warhammer-campaign-map/SKILL.md) | 战役大地图制作、城址与行省、城镇与地貌构图、三款游戏素材库方法、编译、`ZOE_BLOCK` 审计与实机验收 |

开发技能内的专项入口：[角色创建](skills/warhammer-mod-development/references/character-creation/index.md)、[人物画像](skills/warhammer-mod-development/references/character-portraits.md)、[角色贴图](skills/warhammer-mod-development/references/character-textures/index.md)、[RMV2 骨架修复](skills/warhammer-mod-development/references/rmv2-skeleton/index.md)、[模型与动作导入](skills/warhammer-mod-development/references/external-model-animation-import.md)、[模型减面与 LOD](skills/warhammer-mod-development/references/model-lod-optimization.md)、[起手资格与真实命中](skills/warhammer-mod-development/references/melee-contact-eligibility.md)、[原作特效](skills/warhammer-mod-development/references/external-vfx-import.md)、[特效制作与验收](skills/warhammer-mod-development/references/vfx-production/index.md)、[特效美术判断](skills/warhammer-mod-development/references/vfx-art-direction.md)、[语音与 Wwise](skills/warhammer-mod-development/references/audio-voiceover.md)、[DLL 维护](skills/warhammer-mod-development/references/dll-maintenance.md)。

外部载具另有 [Unity 资源提取](skills/warhammer-mod-development/references/external-unity-asset-extraction.md) 与 [炮塔、多武器、履带和实际车速排查](skills/warhammer-mod-development/references/articulated-vehicles.md)，随包提供标准库只读车速审计工具，不依赖原 BMPT 工程。

## 安装

把 `skills/` 中 **八个完整文件夹** 一起复制到客户端实际配置的技能目录，保持它们互为同级。不能仅复制 SKILL.md；references、scripts、vendor 和索引都需要随目录保留。升级旧版时先备份旧目录，再替换这八个目录，并移走旧版独立的角色创建技能，避免客户端继续加载旧入口。分发按 [manifest.json](manifest.json) 的文件清单取文件，忽略 `.git/`、`__pycache__/` 和 `*.pyc`。

例如客户端已使用 `~/.agents/skills/`，就把这八个文件夹放进去；使用其他技能目录的客户端采用其本地配置。重新载入技能或开启新会话后使用。`docs/` 保存历史入口和同步记录，`tools/` 用于维护分享包；安装后的技能不依赖这两个目录。

## 随包依赖与外部环境

- 技能文档、术语快照、907 份 UI XML、CA 脚本/UI 文档及引用的原版 Lua/CCO 快照均已随包保存。它们是参考快照，不宣称覆盖未来游戏版本。
- UI 查询、解析、检查和索引重建使用 Python 3.10+ 标准库与随包 TWUI Studio 源码，从任意当前目录可运行。默认只加载随包解析器，不读取 `TWUI_STUDIO_ROOT` 或当前目录附近的外部代码；只有显式 `--studio` 才选择其他可信副本。完整编辑器界面另需 Tk/Pillow，见随包 [requirements](skills/warhammer-ui/vendor/TWUI_Studio/requirements.txt)。
- TSV 比较和 MCP 现有文件整理只需 Python 标准库；版本指纹审计需要 Node.js 18+，无需 npm 包。反汇编与 CA 字符串契约测试另用 [requirements-analysis.txt](skills/warhammer-mod-development/scripts/requirements-analysis.txt) 安装 Capstone 5.0.7 / Lupa 2.8。
- 实际 MOD 工作需使用者提供当前游戏数据、待修改 MOD、RPFM/schema 和确认的 Pack 映射。Lua 检查需要 Lua 5.1 兼容工具；图像生成使用当地配置的工具。它们是运行环境和任务输入，随包文档与脚本无需作者电脑上的文件。
- 角色报告生成器只用 Python 标准库，将使用者已取得的录像/截图内嵌为单个 HTML；模型/动作转换按需安装 Blender、Asset Editor 等公共软件。工具边界见 [可移植工具链](skills/warhammer-koei-character-port/references/portable-toolchain.md)。本包另附已验证DW9E格式的只读分卷提取器与G2A采样器及离线回归；不提供WO4专用读取器、AE控制钩子、粒子模拟器或原生近战DLL。
- 音频制作按任务需要配置 FFmpeg、Wwise 或已核验的 WEM 编码/解码工具；语音文档中的角色项目、素材清单和第三方 Pack 是注明来源的实例，不是包内必需文件，也不会自动下载。
- 本包不含游戏程序、完整贴图/模型库、第三方 MOD 本体或个人密钥。MCP 指南包含版本、探针分工与文件证据整理；作者的 Workshop Pack/Node 服务由使用者按需安装，技能包不会自动注册服务或操作游戏。Agent 只执行静态/离线/Pack 检查，游戏测试由用户操作。

TWUI Studio 固定为 `7e3e1be568fac3f5e9362d0494665fc549dc22eb`，上游源文件未修改，保留 [许可证](skills/warhammer-ui/vendor/TWUI_Studio/LICENSE.txt) 和 [第三方声明](skills/warhammer-ui/vendor/TWUI_Studio/THIRD_PARTY_NOTICES.txt)。原版资料保留各权利人的归属；本地整理不改变其原有权利或授权。

## 验证与维护

从任意目录执行：

```text
python -X utf8 <本包目录>/tools/validate_bundle.py --relocate
python -X utf8 <本包目录>/tools/test_helpers.py -v
python -X utf8 <本包目录>/skills/warhammer-ui/scripts/test_twui_kb.py --studio <本包目录>/skills/warhammer-ui/vendor/TWUI_Studio -v
python -X utf8 -B <本包目录>/skills/warhammer-koei-character-port/scripts/test_review_report.py
python -X utf8 -B -m unittest discover -s <本包目录>/skills/warhammer-koei-character-port/scripts -p "test_dw9e_*.py" -v
python -m pip install -r <本包目录>/skills/warhammer-mod-development/scripts/requirements-analysis.txt
python -X utf8 -B -m unittest discover -s <本包目录>/skills/warhammer-mod-development/scripts/tests -v
```

校验确认八个技能入口、无旧专项依赖或文件系统链接，检查本地 Markdown/HTML 链接、行内路径与命令示例、私人记忆引用、Python 语法、SQLite 完整性、907 份索引原文 SHA 和全包文件清单。`--relocate` 只搬移 `skills/`，清除继承的 Python/Studio 搜索路径，从不相关的工作目录测试 UI、DB、LOC、MCP、内存、版本审计、光荣角色内嵌报告与DW9E格式回归，不启动游戏。可选开发回归覆盖合成镜像、受控 Python 采集、MCP 文件证据和 CA 字符串契约。

角色报告的可选浏览器回归另按 [测试依赖](skills/warhammer-koei-character-port/scripts/requirements-review.txt) 配置 FFmpeg/Playwright，再给测试脚本加 `--browser`；核心生成和标准库回归不需要它们。

更新文件后用 `python -X utf8 tools/validate_bundle.py --write-manifest` 更新 [manifest.json](manifest.json)，再运行完整校验。本次更新及验证见 [2026-12-24 同步记录](docs/sync-2026-12-24.md)，前次记录见 [2026-12-20 同步记录](docs/sync-2026-12-20.md)。

同日新增的 Unity/载具专题与只读车速工具见 [载具合并记录](docs/sync-vehicles-2026-11-05.md)。
