# 2026-11-05 载具与 Unity 提取经验合并

将用户提供的断箭/BMPT/T-14/T-15 Skill 中可复用的方法并入现有开发技能，没有新增重叠技能入口。输入压缩包 SHA256：`758656e9b99cc6adbfe14f7177c665a89ba251a80fd2172258cd4088a791c4d8`。

## 内容

- 新增 [Unity 资源提取](../skills/warhammer-mod-development/references/external-unity-asset-extraction.md)：资源索引、跨文件引用、prefab 层级、坐标、LOD/材质和音效事件边界。
- 新增 [载具制作与排错](../skills/warhammer-mod-development/references/articulated-vehicles.md)：独立炮塔与副射手、挂点、履带车轮、选弹和实际车速四链。
- [外部模型专题](../skills/warhammer-mod-development/references/external-model-animation-import.md) 补充父局部空间、CA inverse 磁盘列序、稀疏通道和 RMV2 顶点格式边界，保留原有后台 AE 流程。
- 改写并收录 [只读车速工具](../skills/warhammer-mod-development/scripts/audit_vehicle.py)，必须指定单位，按列名解析，输出来源与覆盖字段，拒绝猜测同层冲突。它不写 DB/Pack，不证明运行时限速，也不自动修改参数。

原动画工具的 `-1` 稀疏映射误读和 RMV 重建不更新 header 的问题没有带入；这两份旧格式模块未收录。旧工程路径、专用提取/构建器、案例固定骨号/参数、未成功的实时俯仰和 `.pyc` 均未作为必需资源引入。现有源 Pack 工作流保持不变。

## 验证

[车速工具回归](../skills/warhammer-mod-development/scripts/tests/test_audit_vehicle.py) 7 项通过：四链、输入只读、源覆盖与来源、缺失引用、同层冲突、相同重复、输入错误和搬移后 CLI/退出码。另以当前原版蒸汽坦克导出数据完成四链只读核查，缺失引用为 0。

开发 Skill 的 frontmatter 检查、合集静态校验和 11 项独立目录搬移检查通过，链接、Python 语法、索引与清单检查无错误。新工具另有单文件复制后从无关目录运行的回归。两边新增专题、工具及测试内容一致；已有专题按各自基准局部更新，没有用项目版覆盖合集较完整的文档。

本轮只修改技能、工具及维护文档，未修改游戏 Pack、启动游戏或发布远端内容。原案例反馈保留车型/版本和未验证范围；没有把历史用户确认写成本轮游戏实测。
