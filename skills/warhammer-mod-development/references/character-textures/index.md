# 战锤角色贴图处理

用于战锤3 MOD 角色 `base_colour` DDS 批处理。核心原则是：**LDR 颜色贴图的目标格式由原始贴图决定，不能把所有贴图统一转成 BC6H。**

## 不可违反的边界

- 只修改调用时明确指定的目标 MOD 源目录；Pack 只能导入该项目映射的源 Pack，不能另存未登记 Pack。
- 原始文件必须先复制到批次的 `input_original`，并记录 SHA-256；该目录不可被 Photoshop 或转换工具覆盖。
- 只处理 `base_colour`/`base_color`。normal、material、roughness、metallic、alpha 专用贴图即使当前是 BC7/BC6H，也不得自动按颜色贴图转换。
- 所有覆盖必须先完成整批预检；任意缺失、重复、格式、尺寸、Mip 或哈希错误都停止整批，不做部分覆盖。
- 恢复只能来自 `input_original`/已核实的原始来源，不能从已经转换过的输出回滚。

## 格式判定（必须以原始 DDS 为准）

BC6H 是 HDR 格式。把原本的 DXT1/DXT5 颜色贴图统一改成 BC6H，会导致整体发灰发白、透明/眼部区域异常；不要根据当前 BC6H 反推目标格式。

| 原始格式 | 目标目录/导出格式 | DXGI 头（若使用 DX10 DDS） | 备注 |
|---|---|---:|---|
| DXT1，无 Alpha | `BC1_UNORM_SRGB` / BC1 RGB 4 bpp | 72 | 允许传统 `DXT1` 头；无透明 |
| DXT1a，1-bit Alpha | `BC1a_UNORM_SRGB` / BC1a RGBA 4 bpp | 71/72 | 检查源 Alpha 后再归类 |
| DXT5 | `BC3_UNORM_SRGB` / BC3 RGBA 8 bpp | 78 | 选择 interpolated alpha，保留 Alpha |
| BC7_SRGB | `无需转换/BC7_UNORM_SRGB` | 99 | 已是合适的 LDR sRGB 格式 |
| BC7_UNORM、未知 DXGI、其它 FourCC | `需人工确认` | — | 不要自动转换 |

校验器应同时接受传统 `DXT1`/`DXT5` 头和 DX10 的 BC1/BC3 sRGB 头，但必须拒绝 DXGI 94/95（BC6H）作为本批次最终输出。颜色贴图应使用 sRGB；normal/material 等线性贴图不进入本流程。

## 批次结构与来源解析

推荐结构如下，所有分类目录保留 MOD 相对路径：

```text
BC6还原分类_角色_时间戳/
├─ input_original/                 不可修改的原始字节
├─ 待转换/BC1_UNORM_SRGB/
├─ 待转换/BC1a_UNORM_SRGB/
├─ 待转换/BC3_UNORM_SRGB/
├─ 已转换/BC1_UNORM_SRGB/          用户导出的结果
├─ 已转换/BC1a_UNORM_SRGB/
├─ 已转换/BC3_UNORM_SRGB/
├─ 无需转换/BC1_UNORM_SRGB/
├─ 无需转换/BC7_UNORM_SRGB/
├─ manifest.csv
└─ README.txt
```

来源优先级：

1. 用户提供的原始 `variantmeshes/_variantmodels` 目录，按完整相对路径匹配。
2. 原始包中明确的 `model/daji`、`props/chinese/rigid` 等已核实映射。
3. 若外部原始目录缺失，使用嵌套 MOD Git HEAD 中的原始 Blob；在 `manifest.csv` 写明 `source_reference`，不能静默跳过。

预检必须确保每个当前 BC6H 文件都有来源，且来源与当前文件的宽、高、Mip 数一致，然后才创建批次并恢复 MOD。

用户有时会用 Photoshop/NVIDIA DDS 插件把结果平铺到 `已转换/BC1_UNORM_SRGB` 或 `已转换/BC3_UNORM_SRGB` 根目录。应用时可以在“完整相对路径”查找失败后按“目标分类 + 唯一文件名”匹配；同名多于一个必须报错，不能猜测。清单外文件也必须报错。

## 用户转换提示

- DXT1 无 Alpha：导出 BC1 RGB / DXT1 no alpha。
- DXT1a：导出 BC1a RGBA / DXT1a 1-bit alpha。
- DXT5：导出 BC3 RGBA / DXT5 interpolated alpha；导入时要保留源 Alpha（需要时勾选“Load Alpha as Channel Instead of Transparency”）。
- 不要选择 BC6H 作为本批次的输出格式；不要把这批 BC6H 输出再转成 BC1/BC3，因为 BC6H 不保存原 DXT5 Alpha，应从 `待转换` 或 `input_original` 重新导出。
- 保持原始宽高、Mip 数和文件名；不要垂直翻转。输出应为颜色贴图 sRGB。
- Read Properties 对话框是读取设置，不是压缩格式选择；BC1/BC3/BC7 在 DDS 导出时选择。

## 应用前的逐张预检

对每个 `manifest.csv` 行检查：

1. 已转换文件存在且能解析 DDS 头。
2. 目标格式为 BC1/BC1a/BC3 的允许头，不能是 BC6H。
3. 宽、高、Mip 数与 manifest/原始文件一致；Mip 不足也要拒绝。
4. `input_original` SHA-256 仍与 manifest 一致。
5. 文件名匹配唯一，没有缺失、重复或清单外 DDS。

预检通过后才把已转换文件写回 MOD 相对路径；写入后逐张重新计算 SHA-256，并生成 `apply_report.csv`。原始已正确的 BC1/BC7 文件不需要重复转换，但应保留在 `无需转换` 并保持 MOD 中的原始字节。

## 源 Pack 同步与锁定处理

源文件覆盖完成后，按项目 `pack_map.json` 找到源 Pack，优先用 RPFM MCP：

1. `set_game_selected("warhammer_3", rebuild_dependencies=true)`。
2. 打开映射的源 Pack，使用返回的 `pack_key`。
3. 只用 `add_packed_files` 导入本次修改的 DDS，目标路径为 manifest 的 MOD 相对路径。
4. `save_packfile` 保存源 Pack。
5. 在同一打开 Pack 的会话运行 `diagnostics_check`；只阻塞新增的 Error。已有 DB 重复键、缺失 minspec/PortraitSettings 等项目警告要单独报告，不要把它们归因于 DDS。

如果保存返回 Windows `os error 5`/“拒绝访问”，先确认 Pack 是否被 RPFM UI 或其它程序占用；不要杀进程、不要另存临时 Pack、不要绕过映射。让占用程序关闭该 Pack 后重试导入和保存。保存成功后可抽取少量样本，用 SHA-256 与 MOD 源文件核对。

## 恢复与报告

- 单张或整批恢复始终从 `input_original` 复制；恢复前后都验证哈希。
- 报告批次路径、原始来源、分类数量、格式统计、尺寸/Mip 结果、MOD 覆盖数量、Pack 保存和诊断结果。
- 若输出仍为 BC6H、Alpha 丢失、Mip 减少或源文件被改动，停止覆盖并要求用户从原始分类目录重新导出。

## 现有脚本说明

`scripts/textures/dds_utils.py` 可读取 DDS 宽高、Mip、FourCC、DXGI 和 SHA-256。旧版 `prepare_texture_batch.py`/`apply_texture_batch.py` 面向早期 BC7→BC6H 流程；对 LDR DXT1/DXT5 还原任务不得直接套用其“输出必须 BC6H”的旧规则，必须使用本页的 BC1/BC3 分类与逐张预检逻辑。若扩展脚本，保持上述批次结构和 all-or-none 安全策略。
