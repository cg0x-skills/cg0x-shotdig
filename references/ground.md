# 背景与主体一起配色

在作画前确定视觉优先级、相邻色和大面积底色的用途。让明度分出轮廓，让色相或冷暖帮助辨认层次，注意饱和面积对小色块的包围。用灰阶和缩略图检查关键边界，再看全幅。指标只说明候选的差异，选哪一种须说明它对当前画面的收益和牺牲。

把实际色样和设计意图写成 intent.json。示例展示比较方法。

```json
{
  "goal":"深外衣与浅色肩带都要分明，脸比背景亮。",
  "scope":"只改背景，保住发丝和肩带透明边。",
  "basis":"已定角色的服装与肤色预案，尚未成图。",
  "areas":"左侧保留连续净面，背景纯色。",
  "rule":"把明度放在两种服色之间，彩度以浅衣为限，优先让背景远离肤色与衣色。",
  "samples":{
    "coat":{"name":"外衣","hex":"#543451"},
    "strap":{"name":"肩带","hex":"#82C5A4"},
    "skin":{"name":"面颊","hex":"#F3C3AB"}
  },
  "method":"gap","dark":"coat","light":"strap","chroma":"strap",
  "hues":["coat","strap","skin"]
}
```

- `gap` 适用于要同时拉开多种色相且两档明暗间有位置的题。指定一深一浅作为明度边界，中点在这段区间最大化较小的明度差。用指定彩度，比较有色锚点最大空弧的中点、与深锚反向、与深锚同向、等明度中性。最大空弧中点最大化离最近锚点的圆周角距，等宽时取起点角度最小的一段。锚点与彩度由导演选择。这是为特定目标设定的构造方法，绝非通用和谐定律。出 sRGB 色域时保持 L* 与色相先减彩度，再按 8 位数值复算。如结果相同，视为同一颜色的不同来路。
- 要求近似色、单色阶、弱对比、材料本色或另有构思时，用 `"method":"explicit","options":{"cool":"#809BAC","warm":"#B59B80"}` 取代上例最后两行字段。按本题重定规则和候选。唯一点名色用 `"method":"fixed","options":{"given":"#EEF1F4"}`。复杂布景先看主要邻接面，按需分别比较，保留原光源，不强行铺纯底。

```text
python -X utf8 scripts/ground.py study intent.json -o color-study.json
python -X utf8 scripts/ground.py lock color-study.json --pick gap --why "兼顾外衣和肤色两侧的色相间隔" --cost "整体偏冷" -o ground.json
python -X utf8 scripts/ground.py verify ground.json
python -X utf8 scripts/develop.py stage characters.json --ground ground.json -o plan-final.json
```

已有原画只换背景时给 lock 与 verify 同时传 `--source original.png`。明确保护范围并核对发丝、透明边、接触影与未改区域。工具提供选色比较与验证，实际换底须用获准的图像编辑方式。
