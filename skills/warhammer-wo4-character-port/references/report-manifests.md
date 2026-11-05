# 报告清单JSON

`scripts/build_review_report.py`只使用本地真实媒体与当前资源，输出自包含HTML及同名`.html.json`回执。先录制、提取截图和记下当时的运行资源哈希，再建立清单；生成器不会制作视频或下载图片。

## 动作清单

下列路径和哈希字段按实物填写；相对路径相对于JSON所在目录。

```json
{
  "schema_version": 1,
  "report_type": "actions",
  "report_id": "character-actions-r1",
  "character": "角色名",
  "title": "角色全部动作审核",
  "coverage": {
    "scope_note": "覆盖本轮全部导入动作，离线普通AE预览。",
    "expected_ids": ["I01", "A01"]
  },
  "in_game_verified": false,
  "items": [
    {
      "id": "I01",
      "name": "武器互动待机",
      "category": "待机",
      "status": "candidate",
      "source": "角色动作表与源clip编号",
      "notes": "说明完整姿态变化、武器互动和待审问题。",
      "vfx_expected": false,
      "vfx_in_preview": false,
      "runtime_files": [
        {"path": "../animations/character/idle.anim", "sha256": "录制时该文件的64字符小写SHA-256"}
      ],
      "media": [
        {"path": "media/I01.mp4", "kind": "video", "origin": "offline_ae", "view": "正面", "caption": "完整待机，目标运行模型与材质"}
      ],
      "details": {"时长": "按实际文件填写", "槽位": ["STAND_IDLE_1"], "特色": "明显的武器与姿态变化"}
    },
    {
      "id": "A01",
      "name": "特色攻击",
      "category": "普攻",
      "status": "candidate",
      "source": "角色动作与FX事件归属",
      "vfx_expected": true,
      "vfx_in_preview": true,
      "runtime_files": [
        {"path": "../animations/character/attack.anim", "sha256": "录制时该文件的64字符小写SHA-256"},
        {"path": "../animations/character/attack.anm.meta", "sha256": "录制时该文件的64字符小写SHA-256"}
      ],
      "media": [{"path": "media/A01.mp4", "kind": "video", "origin": "offline_ae", "view": "正面／侧面", "caption": "完整动作与FX"}],
      "details": {"权重": 1, "判定": "按已选设计说明伤害／纯物理／友军规则"}
    }
  ]
}
```

实际清单列全所有导入ID；例中两条只是格式示例，不满足真实整角色的数量／覆盖要求。每个动作需要目标资源视频以及至少一份录制时的`.anim`哈希。把相关模型、元数据、VFX与贴图等也放入`runtime_files`，可检出录制后变化；文件变动时先重录，不能为通过检查直接更新成新哈希。

`vfx_expected`与`vfx_in_preview`显式填写。需要FX但视频没有时，条目加`unavailable_reason`；它只能生成标为未完成的中间报告。源着色器研究或原作视频可以作对照，不能单独充当目标动作预览。

## 皮肤清单

表头同上，`report_type`改为`skins`，`coverage.scope_note`写清原版／DLC／本机MOD／本轮检索的范围与日期，`expected_ids`列全稳定Oxx／Mxx。

每条皮肤必填`id,name,category,status,source,source_kind`；`source_kind`为`official`或`mod`，作者公开页面放`source_url`。至少一张真实截图：

```json
{
  "id": "M01",
  "name": "民间外观名",
  "category": "民间改版",
  "status": "candidate",
  "source_kind": "mod",
  "source": "作者、版本、取得的本地素材／页面",
  "source_url": "https://example.com/author-page",
  "notes": "与原版差异及素材可用状态。",
  "media": [
    {"path": "skins/M01-front.png", "kind": "image", "origin": "offline_blender", "view": "正面", "caption": "已取得原MOD模型的后台预览"},
    {"path": "skins/M01-back.png", "kind": "image", "origin": "offline_blender", "view": "背面"}
  ],
  "details": {"部件": ["身体", "头发", "配件"], "素材": "已取得，尚未接入目标游戏"}
}
```

原作图用`source_game`，作者图用`author_capture`，用户游戏图用`user_game`，普通AE和Blender目标预览分别用`offline_ae`、`offline_blender`。`source_shader`是研究预览，`generated_art`是绘画资产；后两者不能冒充目标动作或现有皮肤的真实截图。最终兵牌／立绘可作为额外`generated_art`图片加入对应皮肤条目，但该条目仍须有真实模型／原作截图。

## 不完整报告、意见与绑定

- 所有expected ID必须都有条目，重复／遗漏即失败，`--allow-incomplete`也不跳过覆盖检查。
- 素材确实暂缺时，将该ID保留为条目，`media:[]`并填写`unavailable_reason`；动作还要明确两个FX布尔值。显式不完整模式可用于展示缺口，严格模式要求补齐。
- `decision`可为`pending,keep,remove,revise`，用于沿用用户已有决定。HTML选择只保存本页状态；下载／复制结果再由用户发送，不构成自动导入或批准合并。
- 导出含report_id、角色、清单哈希和逐ID意见。接收反馈时核对版本，避免把旧ID选择应用于另一角色或重排目录。
- 支持PNG/JPEG/WebP和MP4/WebM；媒体仅从本地读取并嵌入。来源URL只作页面链接，报告不依赖外部脚本或同目录资源。
