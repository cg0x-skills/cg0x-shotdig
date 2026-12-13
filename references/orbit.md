# 手动取景

仅在用户指定时开启。先完成当前题的身份、动作、表情、情绪和场景。将视线目标、受力、接触和夸张点写入 performance.txt。静物写清结构与支点。按[摆位](blocking.md)建模，单位为米，Y 向上，Z 朝主体前方。用 marks 命名面部或胸廓等锚点，focus 指定默认点。已有计划时由计划给出画幅与主形范围。

```text
python -X utf8 scripts/orbit.py add scene.json --title "取景" --performance performance.txt --plan plan.json
python -X utf8 scripts/orbit.py serve --port 8765
```

用 add 返回的编号替换 CASE。在浏览器打开 `http://127.0.0.1:8765/?case=CASE`。服务仅监听回环地址。所有命令在同一工作目录运行，或统一在子命令前给 `--store` 指向独立的作业目录。只想体验控件可直接启动服务，使用自带的通用人偶或静物。

锚点决定看哪里，球面半径决定相机与锚点的距离。靠近会改变近远物体的相对大小，改变垂直视场只影响取景。转沙盘仅改变观察视图。手动镜覆盖观察方向与光学参数，保持表演、构图、原签和世界光不变。仰视不保证见到鞋底，须考虑脚与地面的实际关系。不要强行转脸、抬腿、换手或挪动遮挡物。

锁定后用 `python -X utf8 scripts/orbit.py latest --case CASE` 取回结果。离线取景时执行以下命令，从页面导出参数文件。单独的预览 PNG 不含完整参数。

```text
python -X utf8 scripts/orbit.py page CASE -o viewfinder.html
python -X utf8 scripts/orbit.py apply CASE selection.json -o shot
python -X utf8 scripts/orbit.py verify shot --case CASE
```

锁镜绑定同一表演和场景。换题须重新核对锚点与坐标，在新场景独立取景。交付前对照干净的透视参考检查成图的画心、近物大小、边缘裁切和谁挡住谁。程序校验参数关联，绘画模型仍可能偏离参考。
