# 工程设计与写作指南

按任务读取。默认嘉立创 EDA 专业版。保留用户手改。

开工先按[项目复核流程](review/README.md)选阶段和拓扑，逐页读取适用正文。交付时按编号核实最终文件。[执行与交接](AGENTS.md) · [嘉立创封装比对](review/README.md#footprints)

<a id="stage"></a>
## 项目阶段

- 用途未指定，按可打样、焊接、调试的 Demo 设计。裸板、装配、上电、量产分别判断。
- 只限制受影响的步骤，写清原因和解除条件。孔位冲突在打板前改，温升留到样机测。
- [交付](writing/README.md#delivery)先给结果，只列影响当前决定的风险。

<a id="pcb"></a>
## 按需读取

| 任务 | 必读 |
|---|---|
| 选型、改版、备料 | [国产优先](bom/README.md#selection) · [BOM 检查](bom/README.md#check) · [Excel 示例](bom/BOM示例.xlsx) |
| 画图、审图 | [原理图](schematic/README.md) |
| PCB design and review | [General PCB guide](pcb/common.md) · [Stage checklist](pcb/common.md#check) · Add applicable topology guides and their §9 checks |
| AC/DC | [隔离反激](pcb/隔离反激设计指南.md) |
| Flyback transformer design or rewind | [Magnetics and Y-voltage simulation](pcb/隔离反激设计指南.md#transformer) |
| DC/DC | [同步降压](pcb/同步降压设计指南.md) |
| A/C 口 | [USB 快充协议与接口](pcb/USB快充协议与接口设计指南.md) |
| 无线发射 | [全桥谐振逆变](pcb/全桥谐振逆变设计指南.md) |
| 文档、PPT、界面 | [写作与排版](writing/README.md) |

<a id="checker"></a>
## 反激检查器

[记录与接口](pcb/隔离反激设计指南.md#agent) · [逐层查地铜](pcb/隔离反激设计指南.md#ground-check) · [脚本](pcb/flyback_check.py)

```sh
cd pcb
python3 -m pip install "shapely>=2,<3"
python3 -B -m unittest -q test_flyback_check
python3 -B flyback_check.py plan.json report.json > review.json
```
