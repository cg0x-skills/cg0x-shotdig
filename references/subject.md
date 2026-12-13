# 查证与定形

先保留原题与明确约束。对公开可查的主体，主动核对产品图、模型、标志、实物结构、手绘、常见动作或文化用法。逐一打开能支持当前判断的材料。官方识别、社群惯例和你的推断分别写明。用户素材只在授权范围内使用，不把私密内容当作搜索词。证据有限时直说，保留仍可成立的设计。

用遮挡测试找身份。去掉题字、惯用道具和颜色，轮廓或连接处还有什么能认出来？保留必要特征，挑一个不影响身份的习惯做改变，并给出肉眼能看见的结果。能从画面直接认出动作，就无需再编故事。物件从结构、材质、摆放和接触关系出发。

下面是明确限定只用草图的虚构练习。按题改写为 `study.json`。用过网络时换成能支持可见特征的真实公开来源。每条来源都要给出具体观察。

```json
{
  "brief":"照我的木凳草图安排一幅静物，不联网",
  "kind":"object",
  "must":"保留原有的三腿结构和缺口，不加人物",
  "research":{"status":"user_only","scope":"用户限定仅用所给草图，背面未知"},
  "sources":{"u":{"type":"user","title":"用户草图","url":"","observed":"圆座边缘缺一小块，三腿张开"}},
  "subjects":[{
    "name":"三腿木凳","kind":"object",
    "anchors":[{"form":"缺角圆座，三条外张的腿","why":"缺口确定是哪一把，三点支撑决定姿态","via":["u"]}],
    "convention":"常会作为正面陈列物，属于设计预判",
    "decision":"保留缺口，让它在投影里也能读出"
  }],
  "action":{"origin":"director","given":"","visible":"低斜光穿过凳面缺口，亮斑落在中间一条腿上"},
  "fresh":{"change":"从正面陈列改为看缺口投下的光","consequence":"把缺口转向灯，留出落光的腿面","recognition":"撤掉道具和颜色，缺口与三足仍在"}
}
```

- 整体 kind 可为 person、object、scene、mixed。人物化的产品按 person，混合人物和物件用 mixed，桌椅等可分别按 object、整体按 scene。每一项 kind 可用 person、object、scene。附属道具不必单列为主角。
- research.status 取 web、partial、unavailable、private、user_only。前两种须有真实打开的 http(s) 来源和引用。网页示例结构为 `{"type":"作者手绘","title":"作品原题","url":"原页完整地址","observed":"具体可见证据及局限"}`。本轮明确给定和推断用 user、inference，URL 留空。编号仅连接来源与判断。若某主体缺直接证据，在 scope 和 why 明说，不能用别人的材料作证。

action.origin 取 user、director 或 mixed。给定动作原文放在 given，自拟动作将 given 留空。visible 写可以画出来的动作。脚本验证引用与顺序，辨识度需对画面另行核对。

抽到主审美后，将造型指令翻译到实际主体。下面的 `designs.json` 示范字段，每个主体依次写一项，名称与研究稿一致。

```json
[{"name":"三腿木凳","structure":"三条腿向外分开，木座缺口内露出较浅的截面。","state":"凳脚压在同一平面，缺口漏下一线光，照亮一条腿的内侧。"}]
```
