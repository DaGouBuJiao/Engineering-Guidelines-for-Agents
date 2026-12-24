# 原理图设计指南

[按阶段选篇、逐页读取和核对证据](../review/README.md)

<a id="delivery"></a>
[阶段](../README.md#stage) · [国产优先](../bom/README.md#selection) · [写作与交付](../writing/README.md#delivery)

Default 嘉立创 EDA 专业版. Preserve user edits. Style only → snapshot netlist first, no electrical edits.

**Order**　Open a matching vendor DEMO/EVB or approved sheet. Trace its main path and one dense local loop. Draw the power path and return first → group peripherals at their IC pins → wire each loop → align and annotate. Apply to inherited blocks in scope. Never place unrelated parts in rows before routing.

## 1 主通路

- **Left to right**　input → conversion → outputs. **Isolated supply**　mains/filter → bridge/bus → switch/transformer → rectifier/filter → load. Align isolation gap, show feedback crossing. Whitespace conveys no PCB clearance.
- **PFC**　keep L, SW, rectifier and bus cap together. **Multiport**　shared rail once, one row per port. **TX**　IC centered, supply above, sense below, debug by signal pins. Show full mux names.
- **Buck**　CIN → switches → L → COUT. **USB**　separate port paths, show protection and sensing. **TX**　supply → bridge → tank → coil. **Battery**　mark charge/discharge, switching, sensing and protection.
- Group control, sampling, protection below their stage. Separate boards/pages by function. Face mating connectors, label board, ref, page, view and pin map. Leave ≥1 net-label column between groups. Thin dashed boxes only for variants, subboards or grouped options. Keep edges clear of text and nodes.

## 2 纸面样式

Landscape A4 single function, A3 full PSU. One electrical grid, snap pin ends. Move text separately. Keep pins snapped. Trial-print densest block first. Widen columns → move metadata to properties → resize/split sheet.

- H ≈ 2 mm printed reference capitals. Ref/value/net 1H, pin/note 0.85–1H, heading 1.3–1.5H. Times New Roman + 微软雅黑/苹方. Consistent baselines.
- White page. Wire/ref/value `#000080`, net/supply `#800000`, pin black. Optional IC `#FFFFB0`, no R/C fills. One solid stroke, power trunk at most one step heavier.

## 3 元件与标注

- Align series pins. Space parallel parts evenly between shared rails. Stack dividers, tap sideways. Repeat channels by translation, check port, suffix, ref and population.
- Group pins by function, names inside, numbers outside. Keep one ref across units (U3A/U3B), cross-reference sheets. Protect polarity, dots and pin numbers.
- **Vertical parts**　labels right, left-aligned. **Horizontal**　above. Move whole column if crowded. Text clearance ≈ 0.5H. Keep ref, value, significant tolerance, rating, polarity, critical suffix and interface function/pins. Distinguish mΩ/Ω/kΩ. Show package/power if substitution depends on it. Put purchase data in BOM, winding tables separately.

## 4 连接

- Orthogonal wires. Solid T junctions, stagger four-way joins. Allow perpendicular crossings without a dot between distinct nets. Never split a loop to avoid a crossing. Snap labels, ports and power symbols. Verify by net highlight.
- Draw local filter, divider, compensation, sense and tank paths through return. Supply up, ground down. Show distinct ground nets and actual link. Never unify labels across a series part.
- **Example**　Buck with direct feedback → stack the divider beside FB, output above, return below. Draw the tap to FB and show any feedforward capacitor across the upper resistor. A detached divider sharing only an FB label fails.
- **Generators**　Check local pin connectivity by wire geometry and junctions alone. If split, move/rotate parts or widen the block and reroute. Report unresolved pins. No labeled-stub fallback.
- **Long runs**　paired ports at boundaries, consistent scope/prefix/channel. Align label with wire. Give both destination sheets/zones separately from net names. Update after pagination.

<a id="assembly-options"></a>
## 5 条件与选装

One functional title per sheet. Keep calculations and shopping lists off-sheet. Shared conditions below title, local ones by ref. Keep version and critical conditions on excerpts.

- **DNP**　retain ref/value, mark applicable variant, match [BOM](../bom/README.md#purchase).
- **TBD**　state what fixes the value. **Open pin**　EDA no-connect marker. Resolve legacy NC against BOM.

## 6 交图前打开最终 PDF

- [ ] **SCH-CHK-001**　**Whole page**　Compare flow, grouping, density and returns side by side with the reference. Check cropping, sheets and overlaps.
- [ ] **SCH-CHK-002**　**Local trace**　Ignore net names except supplies, grounds and boundary ports. Follow each local loop pin to pin. Need a label lookup? Reposition, rewire and re-export even if ERC passes.
- [ ] **SCH-CHK-003**　**Target size + monochrome**　Check dense labels, units, dots, polarity and pins. Keep power/ground symbols and text clear of unrelated wires and junctions. Redraw apparent shorts.
- [ ] **SCH-CHK-004**　Trace channels, crossings, power, feedback and both directions of cross-references. Test search/jump.
- [ ] **SCH-CHK-005**　**Source**　ERC, highlight, 国产比选及国外料依据. **Style edit**　diff per-net (ref,pin) sets, names, values, footprints and population.
- [ ] **SCH-CHK-006**　Match project, board, function, revision, date, page/total, variants and notes across PDF, source and BOM. Check fonts and searchable text.

**Style basis**　31 SchDoc files incl. revisions. 8,332/8,358 wire segments orthogonal. Colors and fonts are defaults only.
