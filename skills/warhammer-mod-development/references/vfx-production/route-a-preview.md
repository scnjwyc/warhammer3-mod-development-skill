# Route-A 沙箱预览与我们的工作流

来源为 [SUNOFinfinity/wh3-vfx-workflow](https://github.com/SUNOFinfinity/wh3-vfx-workflow/tree/6c0180550d13414c446237cfb74e17f91d0ea3be)（MIT）。以下是对该提交的文档和工具接口审阅。命令按当前本机副本另行核实，版本基准和预览能力以其 [制作规范](https://github.com/SUNOFinfinity/wh3-vfx-workflow/blob/6c0180550d13414c446237cfb74e17f91d0ea3be/baker/WH3_VFX_AUTHORING_SPEC.md)和实际输出为准。主工作流可以单独使用，选择 Route-A 时再准备其依赖。

| 上游做法 | 项目中的用法 |
|---|---|
| JSON 清单、网格 NPZ、源贴图和可选运动轨道，统一编译原生资源 | 新做且受支持的层可用同一份 IR 重烘。已有原生 VFX、特殊材质和外部引擎特效可沿用当前资源格式与导出器。 |
| L1-A 验源，L1-B 验沙箱，L2 从沙箱渲染视频与诊断图 | 借用同一候选回读和版本留证。普通 AE 继续承担实际原生资源与原作对照；对 L2 无法绘制的层用可用工具补证据。 |
| 读取 Pack 动作、蒙皮和骨轨迹，在 Houdini 对齐后同屏渲染 | 枪口焰、刀光与砸地优先用真实 clip、外观及武器对位。我们的动作导出和后台 AE 已可用时，可以直接走项目路线。 |
| 已审候选经哈希检查后直接写 PFH5，并可注入动作事件 | 采纳候选版本记录与临时包差量核对。放入正式包的文件先落本地源，由项目的现有构建和 RPFM 工作流同步。 |
| 独立特效美术指导 | 沿用已有[美术判断专题](../vfx-art-direction.md)，补充同镜头、同时间和同候选的诊断证据。 |

## 什么时候使用沙箱

- 同时需要编译实际资产、回读引用、多机位视频或明暗环境对照，且目标 emitter 与材质由上游支持时，使用 Route-A。
- 已有项目工具能复现问题，或特效依赖特殊材质、原作渲染状态、真实战场混合及复杂宿主机制时，先使用原项目工具。上游 VAT 提供几何诊断，最终延迟光照属于该版本覆盖外。实际天气、地形遮挡、透明排序和动作混合以对应可观察证据为准。
- 首次使用或依赖变化时先审阅副本与工具来源。路径尽量指向本机现有工具，依赖、配置、缓存和产出留在独立工作目录，避免上游 `install.ps1` 的用户级环境变量与全局 Skill 部署。配置、静态产出和游戏文件使用范围按上游项目文档及本项目约定核实。

## 证明预览可复现

1. 在上游副本核实现有显式 Python 解释器、配置和工具。用 `baker/doctor.py --profile basic` 检查常规依赖，动作提取用 `--profile action`。首次完整验证，在隔离目录用 `examples/generate_smoke_ir.py --out <ir>` 生成小样，再用 `baker/preview_ir.py --ir <ir> --out-dir <review> --keep-sandbox-pack --env daylight --cam-mode ground --fps 12` 编译与出片。检查 L1-A/B、沙箱、L2 JSON 和视频内容。仅成功生成样例 IR 只说明源素材能生成。
2. 用同一份沙箱生成正式审片及诊断图。留存 `*_preview_signoff.json`、对应沙箱路径和版本标识，必要时记录 hash，保留机位、环境和关键时刻。暗亮对照按缺陷选择，检查 Raw、Bloom、合成与实际播放。`PARTIAL` 时逐项读取 `omissions`，标清仍需要何种证据。任一修订导致审过的资源或挂点变化时，重出相关审片。
3. 动作同屏可参考上游 [动作技能](https://github.com/SUNOFinfinity/wh3-vfx-workflow/blob/6c0180550d13414c446237cfb74e17f91d0ea3be/skills/wh3-action-vfx-from-pack/SKILL.md)。只读提取用 `inspect_pack_actions.py`、`extract_action_motion.py`、`export_action_model.py`，按实际外观及单位缩放取证。需要 Houdini 场景时用 `build_action_scene.py`，同屏用 `preview_action_vfx.py` 和同一个沙箱。对照 `action_review.json`、`action_vfx.mp4`、特效视频及时间点。确认末帧通过播放覆盖实际尾迹时间。解码或资源归属未知时，优先使用本项目已验证的工具和原版对照。
4. 从已审候选整理改动清单，列明包装层、业务宿主、实际资源路径和活动事件。沙箱条目对比用于确认源资产版本。沙箱自带的注册 DB 转回本项目 TSV，并按真实需求决定是否接入。动作编辑如需临时运行上游写入器，仅以副本为目标，提取经核对的变化到源文件或构建器，保留其他 META 标签及容器内有效副本。最终保存使用 `SKILL.md` 第 4 节。

## 项目里的判断例子

- 新做黑洞法术应该把不透明深度、吸积盘覆盖和背景扭曲分开验证。先检查包装层是否真的启用各个标记，再在有地面纹理的亮背景里看折射及遮挡（注：Houdini 黑洞复盘文档未随本包分发）。
- 移植原作剑影，应保留原作参考、确认图集逐帧采样和刀刃轨迹。从原作着色器预览改用普通 AE 验证战锤原生候选时，分别注明两套实际表现。原作层级、图集与原生动作时间见[外部特效专题](../external-vfx-import.md)。
