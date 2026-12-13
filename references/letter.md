# 题字

仅在明确要求可读文字时开启。逐字核对指定大小写、分行、空格与标点。依据读者先看哪里、画面的笔触、留空、光线和媒介决定字的骨架、字距、墨色、字重和落点。先看轮廓是否抢走表演，再查小尺寸能否读清。已有图优先用单独图层，保护原图。

request.txt 写原始要求，下面的 copy.json 逐行排列。literal 表示指定文本，commissioned 表示受托拟写。

```json
[
  {"role":"画外船次","origin":"literal","text":"Ferry 07"}
]
```

```text
python -X utf8 scripts/letter.py brief --explicit --request request.txt --copy copy.json --plan plan.json -o copy-lock.json
python -X utf8 scripts/letter.py lock --brief copy-lock.json --design design.json -o lettering
python -X utf8 scripts/letter.py verify lettering --brief copy-lock.json --plan plan.json
```

来源可换成 `--image original.png` 或 `--draw draw.json --number 1`。简报与核验使用相同输入。design.json 的画布匹配实际像素，place、hand、ink 描述位置、字形和材料。paint 表示随画绘制，不传 style。独立字层 layer 使用 style，坐标为基线锚点，字号以像素计，字距以 em 计。示例仅演示结构。

```json
{
  "canvas":[1200,900],
  "first":"先看到系缆的手，再沿绷直的绳读到船次。",
  "protect":"绳与船头的缺口不填，最亮的白留给指尖。",
  "rhythm":"绳收紧后有一次回弯，直干和弧足沿用同样的力。",
  "medium":"纸背凸起只擦掉直干边缘的少许油墨。",
  "contrast":"取暗堤上的雾灰，低于手背，逐笔核对过暗处。",
  "rejected":"船身的大号模板字会横穿手腕，改变第一眼。",
  "proof":"缩至手机宽，辨清双 r、0 和 7，核对绳结完整。",
  "settings":[
    {"route":"layer","place":"画外左下，沿下沿水平排，距左边 84 px，基线距底 78 px。",
     "hand":"F 的长竖稳住左边，y 的尾端往回兜。中等粗细，字腔放开。",
     "ink":"灰蓝油墨平压，细边略干。",
     "style":{"font":"serif","size":60,"weight":400,"italic":false,"tracking":0.02,"x":84,"y":822,"anchor":"start","rotate":0,"color":"#B0C4C9","paper":{"grain_px":4,"loss":0.35}}}
  ]
}
```

检查 layer.svg 在目标环境的字体、基线、纹理、缺字和裁切。示例字体需按画面选定并确认可用，SVG 没有内嵌字库。逐字对照成图与原文，画内绘制的部分也要核验。
