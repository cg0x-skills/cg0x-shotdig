# 镜签 ShotDig · 试用版

**一句话，定一幅画。** 先找出主体最值得保留的地方，再用一次代码抽签，决定如何让人看见它。

> 画一位拎着一袋橘子的花店店员。她用肩膀推开店门，正回头对我笑。

给出这样的题目即可。你也可以指定半身、右侧构图、俯视或某一行文字。其余选择留给导演。默认生成方案的画幅为 21:9。

## 安装

将仓库根目录的 `SKILL.md`、`agents`、`assets`、`references` 和 `scripts` 放在支持 Agent Skills 的宿主技能目录下同一个 `cg0x-shotdig` 文件夹内。重载技能后调用 `$cg0x-shotdig`。抽签和几何计算使用 Python 3.10 或以上的标准库。查资料、绘画和浏览器预览依赖宿主提供相应能力。

## 先试一手

在仓库根目录运行。抽签只需 Python，无需联网。示例把构图留给程序决定。给 draw 加 `--composition composition.04` 可以指定主体在右、左边留出连续背景。

```text
python -X utf8 scripts/shotdig.py check
python -X utf8 scripts/develop.py check
python -X utf8 scripts/shotdig.py draw --subject "花店店员" --brief "用肩膀推门，回头笑" -o draw.json
python -X utf8 scripts/shotdig.py verify draw.json
python -X utf8 scripts/shotdig.py frame draw.json
```

想看取景器，可运行 `python -X utf8 scripts/orbit.py serve --port 8765`，用浏览器打开 `http://127.0.0.1:8765/`。选择面部或其他锚点，转动相机，再调距离和视场。退出服务按 Ctrl+C。绘制具体题目时请按[取景指南](references/orbit.md)搭建对应简模。

## 能抽到什么

| 内容 | 试用范围 |
| --- | --- |
| 观察与动作 | 机位、运镜、戏眼各 8 张 |
| 画面语言 | 画法、画风、情绪各 8 张 |
| 媒介 | 实体和数字各 8 张 |
| 空间与表现 | 构图、视觉修辞各 8 张，修辞分 4 档 |
| 主审美 | 4 种，每种有两种造型、两组调度和两条表现路径 |

十个主池共 80 张。常规创作先按主审美选取协调的路线。想让全部主池参与独立抽签，用[严格发签](references/lot.md)。回执须使用相同牌库复演。

[完整流程](SKILL.md) · [主体研究](references/subject.md) · [三维摆位](references/blocking.md) · [配色](references/ground.md) · [题字](references/letter.md)

资料依据随审美条目列在 [forms.json](assets/forms.json) 中。程序提供绘画规划、参考和校验工具。
