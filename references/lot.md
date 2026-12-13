# 严格发签

用户要求各维度独立随机时，先按原题及顺序确定每幅的明确限制。每幅独立、单主体，同批共享画幅和指定构图。按不同明确要求分批。程序先生成系统随机种子，再逐项计算。每批构图无放回抽取，八张用完再洗。其它轴各自抽，允许不同题抽到同一结果。只认代码签，不挑签或暗中换牌。

```text
python -X utf8 scripts/lot.py issue "画一个灯塔守望者" "一张老唱片" -o lots
python -X utf8 scripts/lot.py verify lots
python -X utf8 scripts/lot.py verify lots/001.json
```

每题单独工作。先核实编号签与题目，再写[主体研究](subject.md)和造型。执行下列命令，换成当前编号。禁止传入额外手次、牌面、种子和构图。该题需要三维参考时按[摆位](blocking.md)制作，复用同一签再绑定相机与选色。

```text
python -X utf8 scripts/develop.py cast --study study.json --lot lots/001.json -o cast.json
python -X utf8 scripts/develop.py lock cast.json --subjects designs.json -o locked.json
python -X utf8 scripts/develop.py stage locked.json -o plan.json
python -X utf8 scripts/develop.py receipt plan.json -o draw.json
python -X utf8 scripts/lot.py verify lots/001.json --plan plan.json --receipt draw.json
```

优先落实原题和身份。牌义相冲时取能共同成立的可见部分，标明没有落实的条件。交给画师的只有原题、最终可执行的画面描述与获准使用的参考资料。
