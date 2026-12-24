# GLB → RMV2、材质与离线回读

## 环境与适配范围

附带 `scripts/ae_adapter/` 包含完整 C# 源码，从已安装 AssetEditor.CN 引用程序集。当前验证基线为 AssetEditor.CN 3.0.0、.NET 10、Windows；不修改 AE 安装目录，不需要打开游戏或 Pack。不同 AE 版本可能更改内部 API，先实际编译并核对接口。

附带 `scripts/export_glb.py` 由 Blender 后台运行，按原版 bind 创建 armature。默认换基只适合本 Skill 描述的 Blender 空间；可传 `--basis` JSON 替换。GLB 是中间交换格式，不是在其骨架里重新发明目标骨序。

## 数据契约

绑定 NPZ：`meta` 为 JSON，含 `bones` 骨名列表与 `meshes` 列表。每个 mesh 条目至少有 `name`；可选 `smooth_angle`（默认 180）。每网格保存：

| 键 | 形状 | 语义 |
|---|---|---|
| `name/v` | N×3 | 目标 bind 姿势、Blender 空间顶点 |
| `name/tri` | T×3 | 三角形顶点索引 |
| `name/tri_uv` | T×3×2 | 逐角 UV |
| `name/j`、`name/w` | N×4 | 原版骨序索引、归一化权重 |
| `name/tri_double` | T 布尔，可省 | 对这些三角形复制反向壳 |

双面壳会增加导出顶点；UV 缝、硬法线也会使 GLB/RMV2 顶点多于源顶点。每个最终 mesh 检查 65535 顶点限制，多网格是合法路径，不强制合成一个 primitive。若转换器自行拆网格，应重新生成 part/material 映射，不能沿用旧 part_index。

## 一次配置，显式路径

在角色源目录创建 `port.json`。所有普通相对路径均相对该配置目录；`source_root` 是提取后的游戏资源根。以下骨架和动作仅为桔梗案例：

```json
{
  "ae_directory": "C:/Program Files/AssetEditor.CN",
  "source_root": "../../extracted_game",
  "skeleton": "humanoid01b",
  "animation_set": "hu1b_elf_sword_and_bow",
  "opaque_template": "templates/opaque.xml.material",
  "alpha_template": "templates/alpha.xml.material",
  "manifest": "work/build_manifest.json",
  "out_root": "assets",
  "validation_dir": "validation",
  "clips": {
    "idle": ["STAND"], "walk": ["WALK_1"], "run": ["RUN_1"],
    "charge": ["CHARGE"], "attack_1": ["ATTACK_1"],
    "attack_2": ["ATTACK_2"], "attack_4": ["ATTACK_4"],
    "aim": ["AIM_LEVEL"], "fire": ["FIRE_LEVEL"],
    "hit": ["HIT_REACTION_STAND_1"], "death": ["DEATH_STAND_1"]
  }
}
```

`source_root` 里需有 `animations/skeletons/<skeleton>.anim`、根动作 bin 以及选中动作引用的文件。可选 `reference_model` 指定同骨架 RMV2，桥接时输出其几何作为比较。`skin_radius_limit` 可选，单位为目标骨架单位；不写时只记录半径，不把案例的 20 强行用于巨型角色。

manifest 将 GLB 网格名与材料对应；贴图路径也相对 `port.json`，不要因为 manifest 位于子目录再次拼它的父目录：

```json
{
  "glb": "work/character.glb",
  "skeleton": "humanoid01b",
  "output": "variantmeshes/my_character",
  "model": "my_character",
  "meshes": [{"name": "body", "material": "cloth"}],
  "materials": {
    "cloth": {
      "base_colour": "work/body.png", "alpha": false,
      "nonmetal_defaults": true
    }
  }
}
```

材料还可指定 `normal`、`material_map` 和 `mask` PNG。使用金属装备时提供正确的 `material_map`。若没有 alpha 材料，`alpha_template` 可不写；模板里的 shader、非纹理参数要从同类成功资产确认。

## 构建与执行

`$Build` 为本次任务专属临时构建目录；`$AE` 为用户已安装 AE 的目录。两个 C# 工程使用不同中间目录：

```powershell
dotnet build "$Skill/scripts/ae_adapter/PortAdapter.csproj" -c Release "-p:AeDirectory=$AE" "-p:BaseIntermediateOutputPath=$Build/adapter_obj/" -o "$Build/adapter"
& "$Build/adapter/PortAdapter.exe" "$Character/port.json" --bridge
& $Blender -b --factory-startup --python "$Skill/scripts/export_glb.py" -- --input "$Character/work/rigged.npz" --skeleton "$Character/validation/bridge/skeleton.json" --output "$Character/work/character.glb"
& "$Build/adapter/PortAdapter.exe" "$Character/port.json" --build
```

`--bridge` 记录根 bin、引用表、槽名、selection weight、anim/meta/sound 路径，按配置每类选择存在的动作并采样。它是在多个有效条目里选择权重较高的一个进行几何检查，不等于覆盖该槽所有随机动作。缺少必需类别会返回失败；提取所缺原文件或明确修改本轮动作计划，不静默少测一类。

`--build` 调用 AE 的 `RmvMeshBuilder.GetMeshSources / BuildWithSummary`，使用原骨架转换。正规导入 PNG 为 DDS、绑定 RMV2 的纹理、生成 material 与 wsmodel，再从刚写出的 RMV2 字节回读。它只生成资产目录，不写 Pack。

每档生成前先用[减面和 LOD](09-mesh-optimization.md)确定视距与保护区域。回读实际三角面和顶点、材质部件与骨权，在真实动作中检查 UV 条纹、轮廓跳变和手脚细节。

## 必须核对的输出

带甲模型须从回读的各档 RMV2 执行[盔甲形变检查](10-armor-deformation.md)。转换器的首、中、末帧只用于初筛。另在动作峰值复查硬片、接缝、袖身厚度与握持，记录对应帧号。

`validation/conversion.json`：骨架名/数量、输入输出哈希、网格与三角形数、各 part 顶点数、权重和索引、材料路径、动作首/中/末帧采样及非有限检查。`validation/readback/geometry.json` 为回读几何。失败返回非零，写出报告供定位，不能因文件已存在便宣称通过。

回读检查骨名与目标一致、`j < boneCount`、最多四权重、权重和接近 1、坐标有限；检查 wsmodel 的 lod_index/part_index 与实际网格数量匹配。若有明显缩放、左右颠倒或武器错位，回到坐标/skin 语义，而不是先改 wsmodel 隐藏部件。

转换器的中性 normal/material/mask 只提供明确选择的简化材质起点。复杂原版 shader、染色和半透明发片需按模板细化，离线报告不证明视觉一致。
