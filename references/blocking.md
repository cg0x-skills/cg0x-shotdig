# 三维摆位

从 figure、studio 或 still 选尺寸起点。依据本题重新搭建关节、实体、前后景、接触面和光源。图中画面只有桌子时也要建出桌板的厚度。示例姿态只用于校准。

```text
python -X utf8 scripts/block.py sample studio -o scene.json
python -X utf8 scripts/block.py build scene.json -o guides
python -X utf8 scripts/block.py verify guides
```

- 起点有 figure 人物、still 静物和 studio 人与场景。样例用米。Y 向上，Z 朝主体前方，X 朝主体左手侧。人物右臂为橙，左臂为青。换站姿先调关节和手，再看指尖和支点。坐姿要让骨盆接到坐面，股骨转向膝，脚回到地面。同时修改骨盆、衣料和躯干的朝向，不能只移动鞋。
- `marks` 是有名字的世界坐标点。实体写进 `solids`，每个有独立 id 和 #RRGGBB 色。box、oval 用 at 和三个半尺寸 radius，axis 决定局部纵向，right 决定横向。rod 用 a、b 两端与 r，可给 end 做变粗变细。triangle 用 points 三顶点。位置可引用 marks 名或直接写三维数组。方向为向量。移动支点时更新直接写死的坐标。可以清空 hands 和人物相关记录，只留物件。多个主体用不同 id。

相机在 cameras 中命名。朝向和视野见[投影](space.md)。强透视用实际眼点和目标点，避免靠整体放大模拟。先用侧面检查承重，再从主镜看指尖、膝、鞋和衣料互相遮了多少。近物的夸张要有从远处连过来的支撑和相称的细节。

用 inspect.html 检查体块，用 projection.json 核对 bounds_px、pixels、blockers 和手掌方向。掌心朝镜时 palm_dot 为正。只把对应相机的干净 PNG 给画师作空间参考。简模的颜色、简化比例和测试背景都不决定画风。镜面、软体和折射需另作光路或受力推演。

下面示范明确指定顶视的常规委托。scene.json 须含已调好的 top 相机。随机镜头去掉两次 `--pin`，严格签沿用已发牌面。

```text
python -X utf8 scripts/develop.py stage locked.json --pin view.top -o first.json
python -X utf8 scripts/block.py build scene.json --plan first.json --camera top -o overhead
python -X utf8 scripts/develop.py stage locked.json --pin view.top --camera overhead/camera.json -o final.json
python -X utf8 scripts/block.py verify overhead --plan final.json
python -X utf8 scripts/develop.py verify final.json --against locked.json
```

改构图、相机、动作或画幅需重建参考。需要用户自己选镜时改用[手动取景](orbit.md)。
