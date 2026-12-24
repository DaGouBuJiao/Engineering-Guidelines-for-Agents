# PCB design and review

[按阶段选篇、逐页读取和核对证据](../review/README.md)

For rigid MCU, sensor, mixed-signal, interface and power boards. [Constraints](#profile) → [placement](#floorplan) → [power](#power) and [signals](#signals) → [fabrication](#fab) → [review](#check). Add applicable [topology guides](../README.md#pcb). Follow device and fab rules for RF, memory buses, dense packages and special processes.

Defaults · 嘉立创 EDA 专业版 · ordinary fabrication · mm · [Demo](../README.md#stage). Project constraints override defaults within electrical, safety and process limits.

## 0 Scope and baseline

- Before editing, reopen and hash baseline. Freeze scope, hand edits, locks, interfaces, copper and keepouts. Match stable IDs then board/ref/pin/pad/net/layer/shape. Preserve manual changes over stale generators.
- Before selection apply [domestic sourcing](../bom/README.md#selection). Resolve exact suffix datasheet, EVB schematic/PCB, BOM, layout notes, firmware and errata conflicts. Record source revisions and open issues. Map every pin, duplicate/split pad, exposed pad, jumper, DNP and dangling end. Never assume exposed pad = GND.
- Enumerate expected objects from schematic and states before measuring. Record `rev/hash, state, object/layer, origin/view, limit/source, actual, worst XY, result, evidence, next action`. Confirmed violation FAIL > missing/ambiguous/stale HOLD > verified PASS. NA needs proven absence. No averaging or rounding to pass.
- **Power budget per simultaneous state**　pin voltage extremes, load, peak duration, reset/fault, cold start and hot limits. `Pin = Σ(Pout_i/η_i) + uncounted auxiliaries`. Mark efficiency boundaries. Count each loss once. DC `Iavg=Pin/Vin`. Check shared tab, harness, switch and return drops, local valleys, RMS and peaks separately.

<a id="profile"></a>
## 1 Constraints before placement

- Define layer count, thickness, finished copper, dielectric stack and assembly process. Load native rules for width, gap, edge, hole, annulus, mask, paste, via and region restrictions. Check rule priority on the tightest real pad escape.
- Classify nets by voltage difference, current, edge rate and sensitivity. For each critical class record endpoints, return, allowed layers, width/gap, vias, impedance or timing budget and source. Use the stricter applicable clearance. Review insulation boundaries separately, including slots, screws, shields and cables.
- Preferred through via · 0.30 drill, 0.50 pad OD. Confirm annulus and finished hole with the fab. Distinguish component holes and NPTH. Size high-current transitions by copper and temperature. For dense escapes, try orientation, package and stack changes before relaxing any rule.

<a id="small"></a>
### Buck, USB and wireless TX daughterboards only

AC/DC uses its own §7. Other boards use the approved stack and net classes.

- ≤4 layers, double-sided assembly allowed. At 4 layers reserve one continuous ground plane, ideally no signals, ≤2 non-ground routes. Count each unbranched path separately. Record net, ends, transitions and return cuts.
- Signal width ≥0.20 mm. Different-net copper gap ≥0.20 mm on every layer. Increase for electrical/current/impedance needs. Fixed footprint exceptions only per documented land pair and necessary immediate escape, with maker/fab evidence, layer and boundary. Restore normal rules outside. Verify real pad overlap, no tangent-only joins.

<a id="stack"></a>
## 2 Stack and return paths

- **Two layers**　Keep one face as continuous a reference as possible. Overlay critical traces on the opposite copper. Move a crossing trace or via row if it forces a long return detour.
- **Multilayer**　Assign each fast signal layer an adjacent continuous reference. Four-layer example · signal / GND / GND / signal, rail pours outside. If an inner layer carries split rails, verify each adjacent route against the actual splits.
- **Transitions**　Trace the return through every layer and connector change. Stitch nearby when changing reference planes within one GND net. For different references, verify a suitable AC return or reroute. Never bridge isolation with stitching. [TI routing](https://www.ti.com/lit/an/spraar7j/spraar7j.pdf#page=8)

<a id="floorplan"></a>
## 3 Placement

Lock mechanics → connectors and protection → power stages and bypass → oscillators and analog front ends → buses and logic → test access. Reserve escape channels, reference copper and return vias before filling gaps.

Calibrate two drawing dimensions, units, origin and view. Freeze outline, slots/radii, holes, thickness, connector datum/orientation, both height limits and harness. Lock power endpoints. Partition before routing. Stop unpoured/unrouted for placement-only review. Overlay opposite pads, tails, holes, escape paths, bypass and heat sources. Move parts first. Keep unrelated routes out of IC centers. Allow intended fanout and obey package keepouts. Resolve solder sequence, handling, stencil and rework from both faces.

- Tab side margin = (min slot − max finished tongue thickness)/2 − max offset. Include plating, warp, root radius, insertion depth, tolerance and multiple tabs. Match both faces by pin/net and verify independent connections. Solder on both faces, no assumed interlayer link. See [slot mount](隔离反激设计指南.md#board-tabs) if applicable.
- Back magnet clearance = min standoff − max soldered tail − remaining deformation/tolerance. Also check shell, magnetic coupling and heat. Section every overlap. Inspect both faces, underside, hidden pads, lead bends and probe/rework access in build order. Record missing models.

<a id="power"></a>
## 4 Power, protection and heat

- Trace source → connector → protection → regulator → load and back for startup, normal load, sleep and partial power. Check reverse feed via I/O, debug and parallel supplies. Verify enable order, pull domains, brownout and recovery.
- **Decoupling**　For each supply pin group, trace local capacitor → pin → IC return → capacitor. Minimize the enclosed area including vias. Avoid shared narrow returns. Place bulk storage at current steps. Check effective capacitance, ESR and regulator stability against the actual circuit.
- **Protected ports**　Route exposed contacts through the protection pad before branching. Give the clamp a short discharge path to the intended reference. Keep the unprotected segment away from protected traces on every layer. Check polarity, leakage, capacitance and DNP behavior. [TI ESD](https://www.ti.com/lit/an/slva680a/slva680a.pdf#page=4)
- **Heat**　Map simultaneous losses to pads, connected planes, vias, airflow and enclosure. Check stacked hotspots on opposite faces. Keep references, crystals and ambient sensors clear of heat sources. State ambient, load, duration and assumptions for thermal estimates.

<a id="signals"></a>
## 5 Signal routing

Reserve fast and sensitive paths before general I/O. For each clock, PWM or switching node, inspect adjacent sensitive routes for parallel length, separation, broadside overlap and shared returns. Move parts or change layers with the reference intact.

| Circuit | Layout and review |
|---|---|
| MCU | Verify boot straps, reset timing, unused pins and pin mux at reset and run. Keep programming, recovery and a nearby GND reachable after assembly. |
| Crystal | Place crystal and load network at oscillator pins. Keep the loop compact and clear of switching nodes and clocks. Include stray capacitance. Follow device-specific guard and plane guidance. [ST AN2867](https://www.st.com/resource/en/application_note/an2867-oscillator-design-guide-for-stm8afals-stm32-mcus-and-mpus-stmicroelectronics.pdf) |
| Sensors, ADC, op amps | Group input, filter, reference and return. Keep high-impedance nodes short and clean. Separate noisy currents by placement. Join AGND/DGND per IC guidance. Check ADC settling, offset and coupling. [ADI mixed signal](https://www.analog.com/en/resources/analog-dialogue/articles/what-are-the-basic-guidelines-for-layout-design-of-mixed-signal-pcbs.html) |
| I²C, SPI, UART | Verify levels and unpowered pins. I²C · pull-up domain, bus capacitance, rise time and sink current. SPI · clock branches, setup/hold and termination. UART · TX/RX mapping, shared reference and cable loading. |
| CAN, RS-485 | Check pair polarity, bus ends, actual termination, bias, stub delay, common-mode range and return or isolation path. Include cables and optional nodes. |
| Fast pairs and buses | Use the fab stack for impedance. Follow the interface topology, termination and skew budget. Keep pair spacing and transitions symmetric. Check uncoupled sections, via stubs, connector pinout and polarity. Tune only constrained groups using total delay. [TI interfaces](https://www.ti.com/lit/an/spraar7j/spraar7j.pdf) |
| Radio modules | Copy the approved antenna placement, clearance by layer, feed geometry and matching provision. Check battery, display, cable and case in the assembled orientation. |

<a id="copper"></a>
## 6 Copper and routing

- **PCB-CU-001**　双层板默认顶底分别铺可用地铜，按电源域处理。逐层记录网络、禁布区、回流和未铺原因。隔离带、开关节点、天线和高阻敏感区按专篇和原厂限制避让。
- **PCB-CU-002**　从重新铺铜后的最终文件逐层核实实铜、最窄处、过孔连接与回路。分别保留顶底层证据，不能只数铺铜对象。

- Use native net pours for power stages and high-current paths. No fills or trace bridges on required pour paths. Remove islands, slivers and unintended stubs. Maximize useful GND/stable rails, minimize SW. Preserve keepouts. Report each layer’s copper union minus holes/slots over board area minus slots. Same denominator across revisions. Never inflate with isolated copper or SW wings.
- **Voids**　Inspect both faces and each plane, especially under parts and between via rows. Derive keepouts from design constraints. Never project a same-layer gap onto other layers without a reason. Check through objects, insulation, coupling and return continuity. Recover usable copper or document the constraint.
- **Pour verification**　Trace each required segment and return per state. On a fresh frozen copy omit track objects **before union**, keep poured copper, pads, rings and plated walls. Subtract holes/slots. No NPTH links or assumed component shorts. Required pour paths must survive. Flat plots alone cannot prove object type.
- For every intended solid pad on each layer, including missing pours — `area((pad − holes/slots) − same-net repoured regions) = 0`. Require 100% even for exposed pads. Exclude flashes, traces and via rings from regions. Preserve explicit thermal spokes, Kelvin boundaries and keepouts. Move parts/vias, expand, chamfer, repour. Never shrink pads/clearance to pass.
- Measure minimum width normal to flow, neck length, hole webs, layer sharing at both ends, copper/plating, RMS/peak, drop and temperature. Erosion screens necks, verify endpoint loss. Check ground cuts at slots, antipads, via rows and transitions. Use parallel local ground vias for high-current bypass groups. No shared neck to a remote array. Count connected vias, target layers and first neck per group.
- Constant width per segment between defined transitions. Straight where possible, 45° turns only. Allow width changes only for documented escapes or impedance transitions. Remove jogs, overlaps and hidden tails. Pour edges H/V or 45°/135°, each turn ±45° (smaller included angle 135°). No right/acute corners. Check outer/inner boundaries as drawn, repoured, merged per net/layer and plotted. Exclude actual circular pads, rings, caps and mechanical arcs.
- Check all ten unordered track/pad/via-ring/pour pairs per layer including same types, inner unused lands and antipads. Measure real edges. **Same net**　check solder encroachment and unintended joins.
- [Kelvin](https://www.analog.com/en/resources/analog-dialogue/articles/optimize-high-current-sensing-accuracy.html)　map ± from IC through widths, end caps, vias and branches to allowed sense areas. Use true sense pins or validated 2-terminal pickoffs. All power intersections inside targets only. **Cut each target separately**　no alternate path via planes, vias, test pads, tabs or adjacent channels. Model filters, switches, loads and jumpers per state. Internal sense per maker.

<a id="fab"></a>
## 7 Fabrication and assembly

- **PCB-FP-001**　选型时按完整型号、后缀和立创料号查嘉立创官方器件及封装库，含预留位。记录检索来源、日期、器件与封装 UUID 或无匹配结果。
- **PCB-FP-002**　官方封装与原厂推荐焊盘、端子和工艺相符时直接引用。名称、商城编号或外形相同不能证明引用了原库。保留库来源及版本。
- **PCB-FP-003**　无匹配、原库冲突或用户锁定特殊工艺时，逐位号记检索记录、差异、原厂图纸页码、替代封装及复核人。自建或修改后标明来源，不能标成原库。没有例外时用全板来源表证明。
- **PCB-FP-004**　从最终工程独立回读每个位号。逐个物理焊盘比对编号、位置、形状、尺寸、孔、镀层、阻焊和钢网。保留重号、分裂焊盘、散热焊盘及机械脚。对照原厂图、EVB、实物端子和库，核对视图、镜像一次、脚一、间距、高度和最差贴偏下露铜。装配阶段另查首件。
- **PCB-FP-005**　对齐原理图、BOM 与板上位号，列出缺项和多项。来源、物理比对或例外依据缺失时暂停受影响的封装放行，确认错误则修正后重查。见[封装核查](../review/README.md#footprints)。
- **PCB-RC-001**　SMD R/C inch 0603/0805/1206 only by default, including reserves. No 0402 or >1206. Check power, pulses, voltage and biased capacitance.
- Ordinary through vias, tent both faces by default. No blind/buried/micro or via-in-pad, including same net. Overlay drill and ring with SMD pads/openings on both faces including tolerance. Exempt only designed component holes. Verify finished copper, drilling, plating, annulus, hole/edge gaps, mask dams, solder bridges, exposed-pad paste windows and wicking. Check stencil exclusions for tabs, test points, hand solder and DNP.
- Overlay original/fab silk with mask, edges and slots. Meet fab clearance even without overlap. Keep outlines intact, reposition/rotate or share borders before clipping. Only tented-via interruptions tolerable. Check both views, refs, pin 1, polarity, VIN/VOUT/GND and insertion marks. Check clipped borders, pad/slot clearances, fab minimum stroke and probe angle/ground clip. Show hidden marks on assembly view.

<a id="review"></a>
## 8 Changes and readback

- Change → invalidate affected evidence. Recheck opposite side, neighbors, coupling, thermal paths, joins, return cuts, tolerances, firmware, labels and variants. Compare to baseline, justify every regression.
- Save, close, clean-import delivered package. Compare before/after repour. ERC, DRC, unrouted and warnings separately. Diff physical pin maps, attributes, assembly, copper, mask, paste, silk, outline and drills. Normalize units, origin, mirror, polarity. Independently reconstruct copper, check opens/shorts and coordinate registration. Match all deliverables. Flag absent layers, missing models and unknown component paths.
- Regression-test automation on synthetic copies only. Verify each fault is detected — trace bridge breaks on removal, narrow pour survives but flags neck, premature Kelvin join changes geometry despite same netlist, stale drills/missing layer cannot pass.

<a id="check"></a>
## 9 Review checklist

Check the requested stage and affected functions. For each issue give ref/net, layer and location, observed value, limit, impact and fix. Recheck the failed path after edits.

- [ ] **Inputs**　Check source revision, hand edits, schematic ↔ PCB pin map, fitted variants, net classes, fab limits and stack.
- [ ] **Placement**　Board datum, mating, tolerances, height, footprint orientation, solder and probe access. Bypass, protection and return space reserved.
- [ ] **Routing**　Trace supplies both ways, every fast transition and sensitive return. Check isolation, pair skew, impedance, thermal necks, local vias, shield and chassis ties.
- [ ] **Repour**　Inspect each layer for unintended voids, partial pads, bypasses, floating islands, broken references and blocked ground access. Recheck tightest gaps. Run applicable topology checklists.
- [ ] **Bare PCB**　Reopen, repour, resolve DRC and unrouted nets. Check ERC and netlist changes separately. Overlay independent copper, mask, outline, slot and drill exports against source. Verify stack and order settings.
- [ ] **Assembly**　Match BOM, DNP, variant, side, XY origin, rotation, polarity, paste and assembly drawing. Confirm fixture and programming access.
- [ ] **Bring-up**　Define supply limits, test points, expected readings and recovery path. Keep bench findings separate from fabrication checks.

<a id="test"></a>
## 10 Bring-up

Check rail resistance and polarity unpowered. Use a current-limited source where appropriate. Verify rails, sequence, reset, clocks, programming, idle current and one interface at a time before combined load.

Record revision, installed parts, firmware, source, cables, load, ambient, enclosure, probes, criteria and stop limits. Verify supplies and protection before increasing load. Compare open/enclosed, cold/hot, concurrent valleys and ripple at source, tabs and pins. Log power and temperatures over time. Separate calculations, EDA, plots, fit, bench and compliance evidence. [Report](../writing/README.md#delivery) only relevant outcomes.
