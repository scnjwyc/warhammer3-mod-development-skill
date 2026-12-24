# 独立桌面中的实际 AE 动作验收

## 两种证据分开

AE 程序库转换、Blender 渲染和离线蒙皮都能发现问题，但都不等于打开实际 AE 界面播放。用户要求 AE 验收时，在实际 AE 的超级视图中加载本轮资源，从 fragment/slot 选择动作，保留 metadata 和道具事件，输出截图及回执。

本包提供 `scripts/ae_preview.py` 与 `scripts/ae_preview_hook/`。它们通过 `CreateDesktopW` 创建未切换的 Windows 桌面，通过 `CreateProcessW` 只在这张桌面启动新的 AE；仅子进程带 `DOTNET_STARTUP_HOOKS`。文件 IPC 控制该进程，不发送鼠标键盘、不打开游戏、不向 Pack 保存，不覆盖用户正在使用的 AE 进程。

AE 需要已有可用的战锤3游戏路径和原版资源设置，支持 folder project。缺少资源/设置或版本接口变化时先读启动日志与弹窗快照，报告具体缺项；不要改用用户桌面连续点击。后台窗口也需要有效渲染设备和 Windows 交互会话，服务会话不保证可用。

## 准备

1. 转换产物放在独立 assets 根目录；准备 VMD，明确引用本轮 wsmodel 和兼容动画骨架。VMD 结构从成功角色匹配，不由预览器猜测。
2. 只把本次资产与必要依赖复制进 folder project，不能把整个大型 MOD 作为未知状态打包进去。原版动画/武器可由 AE 已配置游戏依赖解析。
3. 在本次临时构建目录编译 hook：

```powershell
dotnet build "$Skill/scripts/ae_preview_hook/PortAePreview.csproj" -c Release "-p:AeDirectory=$AE" "-p:BaseIntermediateOutputPath=$Build/hook_obj/" -o "$Build/hook"
```

在角色目录创建 `preview.json`；其中路径相对该 JSON，`assets` 中路径则相对 `asset_root`：

```json
{
  "ae_exe": "C:/Program Files/AssetEditor.CN/AssetEditor.CN.exe",
  "hook": "work/build/hook/PortAePreview.dll",
  "asset_root": "assets",
  "assets": ["variantmeshes/my_character", "variantmeshes/variantmeshdefinitions/my_character.variantmeshdefinition"],
  "model": "variantmeshes/variantmeshdefinitions/my_character.variantmeshdefinition",
  "fragment": "hu1b_elf_sword_and_bow",
  "slots": ["STAND", "WALK_1", "RUN_1", "CHARGE", "ATTACK_1", "ATTACK_2", "ATTACK_4", "AIM_LEVEL", "FIRE_LEVEL", "HIT_REACTION_STAND_1", "DEATH_STAND_1"],
  "follow_bone": "root",
  "camera_height": 0.95,
  "camera_zoom": 4.0
}
```

骨、槽和机位按角色改。model 与 fragment 必须明确；预览器不自动为别的角色套桔梗动作。

## 执行

`$Run` 是一个全新的任务专用目录。prepare 保存配置副本及每个复制文件的哈希，project 的 `SourcePackPath` 和 `OutputPackPath` 都为 null，git init 仅服务于 AE folder project 的历史面板：

```powershell
python -B "$Skill/scripts/ae_preview.py" --config "$Character/preview.json" --run "$Run" prepare
python -B "$Skill/scripts/ae_preview.py" --run "$Run" launch
python -B "$Skill/scripts/ae_preview.py" --run "$Run" cmd scene
python -B "$Skill/scripts/ae_preview.py" --run "$Run" record --name all_slots --fps 10 --angles 20 --follow
python -B "$Skill/scripts/ae_preview.py" --run "$Run" cmd close
```

另可调用 `slots/status/time/play/camera/follow/capture/windows`；复杂参数用 `--args-file <json>`，例如 time 的 `{"seconds":0.7}`，camera 的 `{"yaw":105,"pitch":-8,"zoom":3.2}`。独立启动记录含 PID、进程创建时间、桌面、hook 哈希。每次发命令先核对同一进程身份；完成只关闭这一个进程。

准备和启动都不会覆盖已有 run。若启动/命令失败，保留该 run 的日志；在核实自身进程后关闭，再建立新 run 重试。正常完成后把需要交付的截图/日志移出临时目录，之后清理本次临时目录。不要清理用户原有项目、其他 AE 或运行中的游戏。

## 防止录到旧帧

seek 后读取 `renderSequence`，等待至少两个新渲染序号，若存在异步 presenter，再等 `PresentedSequence` 追上，之后截图。根运动走跑先等姿态更新，再按根骨水平位置跟随相机，并再等新帧。只改播放器时间后立即截图，会把上一帧错标成下一帧。

每张记录：slot、slot index、实际动画路径、metadata、请求/实际时间、渲染/展示序号、机位、尺寸和截图哈希。静止/保持段可能合理地连续相似，重复图检测只是筛查；不能一概认定相同图就是播放失败。

按时间逐帧 seek、截图、再用 ffmpeg 合成的 10 fps 视频是**实际 AE 截图序列**，不是实时帧率/性能测试。保留采样帧顺序与时间，不用帧插值修掉变形。取四方向近景看脸/发色，取中远景看 mip，动作中看袖、手、裆、膝和脚底。

## 弹窗与 metadata

保留 fragment、slot 和 metadata，道具显示/隐藏事件依赖这些内容。清除编辑器的 splash/target/fire gizmo 可以改善观察，但不能通过删除 metadata 消除武器问题。

默认不关闭未知弹窗；超过命令时限输出各窗口标题、文本和 PNG。桔梗曾遇原版箭矢 wsmodel 的 “Mismatch between expected mesh and lod counts” 提示，确认是该原版道具后，才允许配置 `allow_known_notice: true` 自动走该消息的关闭路径，并记录回执。其他项目先调查来源，同一文字也可能意味着本次模型的 part/LOD 真有错误。

逐帧 seek 能验证造型与几何，但不保证所有道具事件都按实时播放顺序重放。需要验收武器握持/显隐/射击时，另从动作起点 play，观察事件前后；metadata 已加载本身不证明武器行为通过。后台界面的槽位显示文字也可能未刷新，以回执实际 anim 路径配合画面判断。

带甲模型按[盔甲形变检查](10-armor-deformation.md)复看原版与修订版各自最差帧。核对举臂、屈肘时肩甲与袖身的关系，连播检查武器握持。坐骑补看低头和肩胛运动，含骑手的组合要看全身和侧背面。

## 验收声明

声明具体槽位、帧数和资源哈希，写清已知穿插/遮挡。仅 AE 通过时报告“可在 AE 中完成动作预览”，不能写“已接入游戏”或“布料物理完全正常”。视频颜色、脸部或衣形若仍需调整，保留具体未解决点。
