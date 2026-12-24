# BOM 设计指南

[按阶段选篇、逐页读取和核对证据](../review/README.md)

[选料](#selection) · [封装](#examples) · [汇总](#purchase) · [检查](#check) · [静态示例](BOM示例.xlsx) · [下载](https://github.com/DaGouBuJiao/Engineering-Guidelines-for-Agents/raw/refs/heads/main/bom/BOM%E7%A4%BA%E4%BE%8B.xlsx)（8 位号，7 汇总行，5 件实装。改明细后重新生成）

<a id="selection"></a>
## 1 国产优先

- **BOM-SEL-001**　**New/edit**　search Chinese brands first by function. Recheck legacy parts, including MCU, power ICs/modules, MOSFETs, protection and passives. Verify brand origin independently of stock location.
- **BOM-SEL-002**　Prefer domestic parts meeting electrical, package, reliability, safety and delivery requirements. Favor ample 立创商城 stock, low cost, volume use, 嘉立创 basic/common extended library and multiple sources. Consolidate only across compatible conditions.
- **BOM-SEL-003**　**Foreign parts**　record `位号 | 选用型号 | 国产候选型号 | 未选原因及依据`. No candidate → log sources and filters. Old BOM/EVB alone never justifies retention. Honor user locks and cite them.
- **BOM-SEL-004**　[Demo](../README.md#stage)　quantity, stock, lead time. **Production**　tier prices, continuity and alternatives too. Avoid EOL, obscure or sole-source parts. Document exception and fallback.
- **BOM-SEL-005**　[Schematic](../schematic/README.md)　show debug values. Store full MPN, maker, footprint and substitution limits in properties.

## 2 按位号建明细

Key = board + revision + variant + ref. One physical part per row, qty 1. Merge symbol units (U3A/B), flag duplicate, blank and missing refs. Natural sort R2 before R10. Freeze manual edits.

- SCH + variant → function, value, population. PCB + drawing → actual lands, pinout, orientation, clearance, dimensions. Manufacturer + approved parts → order code. Preserve exact case, zeros, punctuation and suffix. Never infer MPN from top mark.
- Search 立创 by exact code/MPN. Match brand, suffix, drawing and pins. Ambiguous → keep original, record only shared facts and missing evidence.
- **R**　Ω vs mΩ, tolerance, power, TCR, pulses, 2/4 terminals. **C**　dielectric, polarity, liquid/solid, AC/DC rating, ESR, ripple, lifetime, safety class. X/Y class alone gives no mounting style. Diameter alone gives no chemistry.
- **L/bead**　L at bias, Isat, DCR or impedance at frequency. **Bridge/diode/FET**　polarity, pinout, voltage, recovery, technology. **IC/connector**　firmware, pin count, orientation, mount, pegs. **Transformer/choke**　drawing revision, pins, bobbin, winding spec. **Fuse/NTC**　speed, ratings, breaking capacity or cold R and size.

<a id="examples"></a>
## 3 封装转换

Classify → extract explicit dimensions → verify against pads/body → remove only duplicate package text. Preserve electrical values. Record conflict as 待确认. Resolve before ordering that part. List ≤3 supported alternatives and deciding tests.

| 输入 | 整理后封装 | 核对 |
|---|---|---|
| 56uF/400V, CE10*25W | D=10,H=25 | mm, pitch separately |
| 100nF/50V/0603, 0805C | 待确认 | resolve part vs pad mismatch |
| 300uH 6*3*3 | 6*3*3 | body vs pads |
| 30Ω@100MHz, 1206L | 1206L | bead, preserve frequency |
| Y cap | P=10mm or SMD8.1*6mm | actual mounting |
| DFN5*6, A7, F7 | retain until verified | pin order, type and library |

Retain type suffixes such as 0603C, 1206R, 1206L when verified. R/C/L suffixes and inch/metric conventions are library-specific. Confirm height, pitch and orientation even for identical names.

<a id="purchase"></a>
## 4 采购汇总

Match headers by name. Keep six columns. Generate from detail.

- BOM明细（调试） `类型、参数、位号、封装、数量、备注`
- BOM汇总（采购） `参数、类型、位号、封装、数量、备注`
- 封装来源 `位号、原参数、原封装、整理后封装、处理依据`

Merge only identical board/rev/variant, type, specs, footprint, notes, MPN, firmware, restrictions and population. Split changed refs first. Join refs with `, `. Quantity = ref count.

Buy only rows marked 实装 or starting with `实装，` in 备注. [DNP/TBD](../schematic/README.md#assembly-options) stay listed. Resolve legacy NC/DNI and 0 Ω by variant. NC pins do not remove parts. Need = max(0, boards × qty + spares − usable stock). If positive, meet MOQ and round up to pack multiple. Unknown ≠ zero.

Put brand/MPN and restrictions in 参数/备注. Include 立创 code, exact URL, available stock, currency, unit price, price break and date here or in a keyed table. Unknown → 待查.

## 5 改版

Export matching versions from 嘉立创 EDA 专业版 by default. Read AD in compatible tools. Diff by key, never position. Count matched, changed and unmatched. Recheck 待确认, regenerate summary. Reuse verified mappings only within scope, test one positive and one counterexample.

<a id="check"></a>
## 6 交付检查

- [ ] **BOM-CHK-001**　Reopen XLSX. Match SCH/PCB/detail both ways. Explain all deltas including changed value, package, pinout, paste and population.
- [ ] **BOM-CHK-002**　Expand summary → every physical ref exactly once. Reconcile qty by fitted/DNP/pending. No unconfirmed purchases.
- [ ] **BOM-CHK-003**　[国产优先](#selection) covers pending parts too. Missing comparison, unknown origin or unjustified foreign choice → return for selection, no pass.
- [ ] **BOM-CHK-004**　Spot-check mΩ, suffix, magnetic drawing, safety class, polarity. Verify links, stock, MOQ, pack, tiers, quantities, filters, long codes, units and leading zeros.
