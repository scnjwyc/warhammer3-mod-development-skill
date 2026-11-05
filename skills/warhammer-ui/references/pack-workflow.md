# UI 源文件接入 Pack

保存、隔离、原版只读依赖和导入统一使用 [源 Pack 工作流](../../warhammer-mod-development/references/pack-workflow.md)。仅对本次新增、修改或删除 DB 表的目标 Pack 运行 Error 诊断；LOC 不属于此处的 DB。

UI 专项：XML/PNG/Lua 用 `add_packed_files`，DB/LOC TSV 用 `import_tsv`；覆盖布局必须使用实际原路径。`.twuiproj` 和编辑器 ZIP 都不是可直接加载的 Pack。检查本次修改的模板、图像、loc key 和脚本引用，不为消除依赖诊断而把原版资源库复制到补丁。

仅修改 UI、图片、脚本或 LOC 时，在本地源完成格式/引用/尺寸检查，导入映射 Pack 并保存后结束 Pack 操作，不为校验再次打开、读回或扫描。保存前确认目标路径、会话和条目集合仍是必要的写入步骤。

Studio 结构诊断与 RPFM Pack 诊断是不同层次，均不等于游戏验证。Agent 不启动游戏；交互、UI 缩放、重开和读档由用户复测。
