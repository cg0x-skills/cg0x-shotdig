# 同一动作，多台相机

先辨认承重脚、骨盆、躯干扭转、双肩高差、头颈方向与手掌正反，再加衣褶、头发和道具。用主体自身的左右标注。每次转动摄影机，分别推算近大远小、轮廓缩短、可见面、挡住和被挡的部分、投影与高光。背面允许看不见脸。让掌根到中指根的方向与掌心法线一起决定拇指在哪边。真实接触保持不变。

强透视、复杂遮挡或多视角用[三维摆位](blocking.md)。只需验算点和面时，将下例写为 `points.json`，运行 `python -X utf8 scripts/project.py points.json -o projection.json`。

```json
{
  "marks": {"joint":[0,1,0],"edge":[0.3,0.1,0],"a":[-0.2,0,-0.2],"b":[0.2,0,-0.2],"c":[0,0,0.3]},
  "cameras": {
    "under":{"eye":[0,-1,0],"target":[0,1,0],"up":[0,0,1],"fov":55},
    "side":{"eye":[2,0,0],"target":[0,0,0],"up":[0,1,0],"height":3}
  },
  "light":[-1,2,1],
  "segments":{"link":["joint","edge"]},
  "triangles":{"plate":["a","b","c"]},
  "planes":{"sole":{"point":"a","normal":[0,-1,0]}}
}
```

必填 `marks` 和 `cameras`。相机用位置、目标与画面上方向，垂直视场角 `fov` 用度，正交用可见高度 `height`，二选一。留在镜头前方的点可以落到裁幅外。其余可选。示例采用右手系，Y 朝上，Z 朝人物前方，X 朝人物左侧。光为从物体朝远处光源的向量。例中下机位的 joint 被 plate 遮住，侧机位不受它遮挡。

输出的 x 向右、y 向上，原点在光轴，单位为半幅高，depth 为沿光轴距离。segments 中 projected 为两点画面距离，transverse 是骨段相对中点视线的横向比例，接近零时沿视线。planes 中 toward_eye 与 toward_light 为方向余弦，正值分别表示面朝观察者和光源。朝向与遮挡要分别判断。blockers 与 light_blockers 仅列该点通向相机或光源的射线遇到的已建不透明三角面。空数组只能说明已建的面没挡到该点。工具不恢复真实三维、不估计软阴影，也不验证成图。
