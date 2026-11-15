# Unity 外部模型资源定位与提取

用于从 Broken Arrow（断箭）等 Unity 游戏恢复模型、骨架、贴图和组件关系。完成提取后，按 [外部模型与动画导入](external-model-animation-import.md) 接入战锤；载具接线另读 [关节车、炮塔与履带](articulated-vehicles.md)。本页提供方法，不包含游戏专用解包器或资源库。

## 先恢复引用，再导出网格

同时调查游戏数据文件和 StreamingAssets 中的 Addressables。断箭原案例从 `BrokenArrow_Data/StreamingAssets/aa/PC` 定位资源；其他版本和游戏先检查实际目录与 catalog，不只搜索 `data.unity3d`。

清单至少保存：bundle 路径及版本/哈希、CAB、对象类型/名称、path_id、container asset_path、PPtr 的 file_id/path_id。沿下列链路确认归属：

```text
prefab → GameObject/Transform → Renderer → Mesh / Material → Texture2D
```

对象名用于筛选候选，引用关系决定实际装配。不同 LOD、替换炮塔、升级武器和配件可能共享名称；先确定一种合法配置，再列出该配置的网格及材质。多个 mesh 引用不等于多辆完整车辆。

PPtr 的非零 file_id 需要依据 serialized file 的 externals 找到目标文件，再解析 path_id；不能把跨文件引用当成本地对象，或静默丢弃找不到的材质/配件。记录缺失依赖及其来源。

## 工具与大包读取

使用支持实际 Unity 版本的解析器，例如 UnityPy；记录解析器版本和不支持的对象。原生程序反汇编与 Unity 资产解析是不同工作，工具对某文件返回不支持，不代表已经反编译出模型或脚本字段。

优先建立轻量对象/容器索引，然后读取目标及依赖。若公共解析器无法高效读取大 UnityFS 包，再实现按需块读取：正确处理大端包头、版本相关对齐、blocks-info-at-end、块/节点边界和压缩标志，为目标节点提供可 seek 的切片。只缓存必要解压块；检查声明大小与实际解压长度。无压缩、LZ4、LZMA 等模式分别处理，未支持的模式明确报错。

MonoBehaviour 没有类型树时，字符串扫描只能定位名称或候选引用；完整字段布局需要对应类型信息。原案例提及的 inventory/export 构建器未随本技能提供，不能假定这些命令已经可用。

## 保留层级、枢轴与蒙皮

递归恢复每个 Transform 的真实平移、四元数和 scale，明确矩阵约定。以下使用列向量：

```text
W_child = W_parent × L_child
静态顶点落到 prefab 空间：p_prefab = inverse(W_prefab) × W_mesh × p_mesh
蒙皮顶点落到 prefab 空间：p_prefab = inverse(W_prefab) × Σ(w_i × W_bone_i × bindpose_i × p_mesh)
```

先确认解析器导出的顶点是否已经烘焙，避免重复应用世界矩阵。非均匀缩放时，法线使用相应线性变换的逆转置并归一化；切线、handedness 与三角绕序同步处理。

导出内容应保留骨名/索引、父子关系、bindpose、权重、submesh/material 对应和全部 LOD。单影响网格即使省略显式权重，也要按源格式恢复声明骨号及权重 1；不能默认绑骨 0。JSON、glTF 等可保存装配信息，裸 OBJ 主要用于看外观，不能单独充当完整枢轴与骨架来源。

断箭案例采用 X 镜像、反转三角绕序、法线/切线同步转换及 UV 的 V 翻转；这些是当时导出链的约定。迁移时先测试一个带方向标记的零件，确认导出器和目标导入器各自做了什么，不无条件再转换一次。

## 材质、LOD 与音频分开验收

- 按材质实际引用恢复颜色、法线、mask 和外部纹理。BaseMap 可见不证明完整 PBR 已恢复；HDRP MaskMap 不能直接当战锤 material_map。按目标 shader 重排通道，注明常量占位和未恢复功能。
- 车体、履带、玻璃等可能使用不同 shader。履带法线不能替代车体法线；记录各 LOD 的材质和纹理路径。DDS 同时检查实际压缩格式、alpha、Mip 和 header，不仅检查扩展名。
- 单独区分发射筒、飞行弹体、粒子和脚本逻辑；导出一个武器网格不会自动移植其弹道或特效。
- FMOD strings bank 的 GUID/event path 清单只证明事件定位。实际音频还需要找到样本及循环/单次段，完成解码和目标声音系统接线；DLL/API 必须匹配版本。战锤接入见 [音频与角色语音](audio-voiceover.md)。

完成提取的证据是：目标配置明确、引用已解析或列明缺失、层级和坐标可复现、网格/LOD/材质清单完整。转换、动画运行与用户游戏确认分别记录。

来源：用户提供的断箭/BMPT 移植经验中资源提取部分，按通用工具边界整理。跨包依赖说明见 [Unity AssetBundle 依赖](https://docs.unity3d.com/2019.2/Documentation/Manual/AssetBundles-Dependencies.html)；该来源不证明特定游戏版本的资源目录或格式已被本轮验证。
