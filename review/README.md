# 项目复核

先按任务确定要读的正文，再核对交付文件。用 Python 3.9 以上版本，在指南仓库根目录执行。把计划、工程、库快照和证据放在项目目录，避免提交客户资料。

## 开工与交接

核对 `git rev-parse HEAD`、`git ls-remote origin refs/heads/main` 和 `git status --short`。离线时记录本地版本和差异。主代理核对任务书、框图、电源域和接口，列全功能。每个阶段各建一个 JSON，路径相对计划所在目录。以双层同步降压带 USB 接口的裸板为例，保存为项目下的 `fab.json`。

```json
{
  "stage": "fab",
  "topology": ["buck", "usb"],
  "basis": "同步降压主路，USB 口供电与通信",
  "eda": "easyeda",
  "project": "board.epro2",
  "parts": "parts.csv",
  "library": "official",
  "files": ["requirements.md", "board.epro2", "plots.zip", "pinmap.csv"]
}
```

| 阶段 | 自动读取 | 重点证据 |
|---|---|---|
| select | BOM 1、3、5 | 国产比选、封装、锁定项 |
| schematic | 同上及原理图全文 | 源文件、网表和最终 PDF |
| bom | BOM 全文 | 位号明细、采购汇总与版本差异 |
| placement | PCB 通用和全部所选专篇 0–5、7–9，BOM 1、3、5，原理图 1、3–5 | 封装来源、尺寸、禁布和放置 |
| layout、fab | 在 placement 上加各篇第 6 节 | 分层实铜、回流、最窄处。裸板再查制造输出 |
| assembly | 在 fab 上补齐 BOM | 装配图、钢网、贴片表和选装 |
| bench | 在 assembly 上加各篇第 10 节 | 上电条件、实测和保护恢复 |
| writing | 写作全文 | 最终稿及目标尺寸下的阅读检查 |

只做文稿的最小计划可写成 `{"stage":"writing","files":["manual.pdf"]}`。PCB 的拓扑可多选，`flyback` 隔离反激、`buck` 同步降压、`usb` USB 接口、`tx` 全桥谐振逆变。均不适用才单选 `other` 并说明依据。工具按声明选篇，无法从文件名判断漏选。多种交付物分别跑对应阶段，例如交原理图和 PCB 要另跑 schematic。

```sh
P=../project/fab.json
python3 -B -m review "$P" init
python3 -B -m review "$P" next
```

执行人读到页末 END 后，用实际页码令牌和本页影响登记，再用 next 继续。遇截断重跑 next。交接时共用同一计划，串行写入。用 list 查看全部编号。固定编号跨排版保留，其余按篇章、节标题与正文行生成。复合条目在证据中逐点回答，表格行结合表头理解。

```sh
python3 -B -m review "$P" ack "$TOKEN" '主备两路都要核对掉电时的回流和反灌'
python3 -B -m review "$P" next
```

## 核查最终文件

冻结本阶段全部输入和输出后生成清单。保留每项的 id 和 baseline，逐项写 status、note 和 evidence。证据指向可重新打开的文件，注明测点、位号、页码、对象、限值和实测或计算结果。可以分批导入，输入清单路径相对当前工作目录。

```sh
python3 -B -m review "$P" template > ../project/items.json
# 逐项核查后再导入
python3 -B -m review "$P" import ../project/items.json
python3 -B -m review "$P" check
```

也可单项登记，如 `python3 -B -m review "$P" record PCB-CU-002 HOLD '底层回流未核对' layers.pdf`。记录保存在计划旁的 `*.review.json`。同一阶段的输入、输出或库快照变化，旧结论全部失效。单独换证据只影响引用它的项目。选篇、正文、工具或计划变更时保留旧档，用新计划名重开。修改工程要保留旧版记录，重新测量后再登记，禁止把旧表换哈希复用。

- PASS 需要证据。FAIL 是已确认错误，HOLD 是证据不足。退出码分别为 0、2、1。先处理阻碍当前步骤的项。
- NA 写明对象不存在的证据。EXCEPTION 写明适用条款、偏离原因和替代验证。DEFER 仅用于后续 PCB 阶段，填写 until 或用 `--until bench` 等指定。当前步骤所需条件不得延期。混合条目先核完本阶段，记录后续待测项。
- 国产检索、外料依据和五条封装核查都要完成。无外料或无特例时用全表证明，相关核查记 PASS。有特例时核实特例依据后再登记通过。
- 主代理从独立资料和最终输出复核。阅读回执只能发现漏页，文件哈希只能发现文件变化。工具不会判断结论真伪、自动证明电气安全或替代 ERC、DRC、原厂图纸和[反激专项检查](../README.md#checker)。

<a id="footprints"></a>
## 嘉立创封装比对

从独立确认的选型表准备 UTF-8 CSV，表头 `ref,code,mpn`。每个实际位号一行，含预留位。按料号从嘉立创 EDA 专业版系统库独立存档 `official/C数字.json`，保留原始 device、fp 和字符串 source。device 需含 footprintUuid 和 otherProperty 中的 Supplier Part、Manufacturer Part，fp 需含 uuid、libraryUuid。source 是库端 FOOTPRINT 原文。记录获取日期、版本和出处，不能从待查板反生成对照库。

```sh
python3 -B -m review "$P" footprints
```

支持含单个 .epru、单板的 .epro2 快照。检查器读板上位号与封装引用，比较来源 UUID 和库中物理 PAD 记录，保留重号。数量相同仍可能有编号、尺寸或位置差异。严格比对也可能报出格式差异。结果为空只说明这部分相符。另核原厂推荐尺寸、板上旋转和镜像、铜层及制造输出。旧格式、增量记录或无法解析的文件需先在原工具中另存受支持的快照并核对版本。

check 会重跑比对。位号缺失或多出直接报错。合法自建或库差异要逐位号说明。在计划中加入下列字段，三个文件分别保留原厂图、检索记录和独立逐焊盘比对。计划变更要重开复核。原始差异仍由 footprints 报出，check 列出 MANUAL 供复审。已消失的差异要撤掉对应例外。

```json
{
  "exceptions": {
    "J1": {
      "reason": "指定连接器定位柱与系统库图纸不一致，按原厂图第 3 页建封装",
      "reviewer": "实际复核人",
      "drawing": "connector.pdf",
      "search": "search.md",
      "comparison": "J1-pads.csv"
    }
  }
}
```

用户指定其他 EDA 时用 `"eda":"other"` 并填 edaReason 和 padReport 文件路径，files 中列入源文件和制造输出。逐位号人工复核同等内容。

<a id="tests"></a>
## 回归测试

```sh
python3 -B -m unittest -q review.test_review
# 反激测试环境需 Shapely 2.x
(cd pcb && python3 -B -m unittest -q test_flyback_check)
```
