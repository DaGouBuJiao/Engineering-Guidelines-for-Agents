# PCB 共用规则

Read once per job, then each applicable [topology](../README.md#pcb). Units mm. Default 嘉立创 EDA 专业版, ordinary fab, [Demo](../README.md#stage). Project overrides defaults only within electrical, safety and process limits.

## 0 执行

- Before editing, reopen and hash baseline. Freeze scope, hand edits, locks, interfaces, copper and keepouts. Match stable IDs then board/ref/pin/pad/net/layer/shape. Preserve manual changes over stale generators.
- Before selection use [国产优先](../bom/README.md#selection). Resolve exact suffix datasheet, EVB schematic/PCB, BOM, layout notes, firmware and errata conflicts. Record source revisions and open issues. Map every pin, duplicate/split pad, exposed pad, jumper, DNP and dangling end. Never assume exposed pad = GND.
- Enumerate expected objects from schematic and states before measuring. Record `rev/hash, state, object/layer, origin/view, limit/source, actual, worst XY, result, evidence, next action`. Confirmed violation FAIL > missing/ambiguous/stale HOLD > verified PASS. NA needs proven absence. No averaging or rounding to pass.
- **Per simultaneous state**　pin voltage extremes, load, peak duration, reset/fault, cold start and hot limits. `Pin = Σ(Pout_i/η_i) + uncounted auxiliaries`. Mark efficiency boundaries. Count each loss once. DC `Iavg=Pin/Vin`. Check shared tab, harness, switch and return drops, local valleys, RMS and peaks separately.

<a id="small"></a>
## 1 小板默认值

Applies to Buck, USB and TX daughterboards. AC/DC uses its own section 7.

- ≤4 layers, double-sided assembly allowed. At 4 layers reserve one continuous ground plane, ideally no signals, ≤2 non-ground routes. Count each unbranched path separately. Record net, ends, transitions and return cuts.
- Signal width ≥0.20 mm. Different-net copper gap ≥0.20 mm on every layer. Increase for electrical/current/impedance needs. Fixed footprint exceptions only per documented land pair and necessary immediate escape, with maker/fab evidence, layer and boundary. Restore normal rules outside. Verify real pad overlap, no tangent-only joins.

## 3 布局

Calibrate two drawing dimensions, units, origin and view. Freeze outline, slots/radii, holes, thickness, connector datum/orientation, both height limits and harness. Lock power endpoints. Partition before routing. Stop unpoured/unrouted for placement-only review. Overlay opposite pads, tails, holes, escape paths, bypass and heat sources. Move parts first. No escape shortcuts through IC centers. Resolve solder sequence, handling, stencil and rework from both faces.

- Tab side margin = (min slot − max finished tongue thickness)/2 − max offset. Include plating, warp, root radius, insertion depth, tolerance and multiple tabs. Match both faces by pin/net and verify independent connections. Solder on both faces, no assumed interlayer link. See [slot mount](隔离反激设计指南.md#board-tabs) if applicable.
- Back magnet clearance = min standoff − max soldered tail − remaining deformation/tolerance. Also check shell, magnetic coupling and heat. Section every overlap. Inspect both faces, underside, hidden pads, lead bends and probe/rework access in build order. Record missing models.

<a id="copper"></a>
## 6 实铜

- Native net pours for power. No fills, trace bridges, islands, slivers or stubs. Maximize useful GND/stable rails, minimize SW. Preserve keepouts. Report each layer’s copper union minus holes/slots over board area minus slots. Same denominator across revisions. Never inflate with isolated copper or SW wings.
- Trace each same-net power segment and return for each state. On a fresh frozen copy omit track objects **before union**, keep poured copper, pads, rings and plated walls. Subtract holes/slots. No NPTH links or assumed component shorts. Required pour paths must survive. Flat plots alone cannot prove object type.
- For every intended solid pad on each layer, including missing pours — `area((pad − holes/slots) − same-net repoured regions) = 0`. Require 100% even for exposed pads. Exclude flashes, traces and via rings from regions. Preserve explicit thermal spokes, Kelvin boundaries and keepouts. Move parts/vias, expand, chamfer, repour. Never shrink pads/clearance to pass.
- Measure minimum width normal to flow, neck length, hole webs, layer sharing at both ends, copper/plating, RMS/peak, drop and temperature. Erosion screens necks, verify endpoint loss. Check ground cuts at slots, antipads, via rows and transitions. Parallel local vias per bypass ground. No shared neck to a remote array. Count connected vias, target layers and first neck per group.
- Constant-width traces, straight where possible, 45° turns only. Remove jogs, overlaps and hidden tails. Pour edges H/V or 45°/135°, each turn ±45° (smaller included angle 135°). No right/acute corners. Check outer/inner boundaries as drawn, repoured, merged per net/layer and plotted. Exclude actual circular pads, rings, caps and mechanical arcs.
- Check all ten unordered track/pad/via-ring/pour pairs per layer including same types, inner unused lands and antipads. Measure real edges. **Same net**　check solder encroachment and unintended joins.
- [Kelvin](https://www.analog.com/en/resources/analog-dialogue/articles/optimize-high-current-sensing-accuracy.html)　map ± from IC through widths, end caps, vias and branches to allowed sense areas. Use true sense pins or validated 2-terminal pickoffs. All power intersections inside targets only. **Cut each target separately**　no alternate path via planes, vias, test pads, tabs or adjacent channels. Model filters, switches, loads and jumpers per state. Internal sense per maker.

<a id="fab"></a>
## 7 工艺

- Standard 嘉立创 footprints preferred. Align pin 1, view, actual terminals, maker land pattern, EVB and library. Mirror once. Verify pitch, pad exposure at worst placement, holes, height, mask, paste and first article. Include reserves. SMD R/C inch 0603/0805/1206 only by default, including reserves. No 0402 or >1206. Check power, pulses, voltage and biased capacitance.
- Ordinary through vias, tent both faces by default. No blind/buried/micro or via-in-pad, including same net. Overlay drill and ring with SMD pads/openings on both faces including tolerance. Exempt only designed component holes. Verify finished copper, drilling, plating, annulus, hole/edge gaps, mask dams, solder bridges, exposed-pad paste windows and wicking. Check stencil exclusions for tabs, test points, hand solder and DNP.
- Overlay original/fab silk with mask, edges and slots. Meet fab clearance even without overlap. Keep outlines intact, reposition/rotate or share borders before clipping. Only tented-via interruptions tolerable. Check both views, refs, pin 1, polarity, VIN/VOUT/GND and insertion marks. Check clipped borders, pad/slot clearances, fab minimum stroke and probe angle/ground clip. Show hidden marks on assembly view.

<a id="review"></a>
## 8 回读

- Change → invalidate affected evidence. Recheck opposite side, neighbors, coupling, thermal paths, joins, return cuts, tolerances, firmware, labels and variants. Compare to baseline, justify every regression.
- Save, close, clean-import delivered package. Compare before/after repour. ERC, DRC, unrouted and warnings separately. Diff physical pin maps, attributes, assembly, copper, mask, paste, silk, outline and drills. Normalize units, origin, mirror, polarity. Independently reconstruct copper, check opens/shorts and coordinate registration. Match all deliverables. Flag absent layers, missing models and unknown component paths.
- Test automation on synthetic cases only — trace bridge breaks on removal, narrow pour survives but flags neck, premature Kelvin join changes geometry despite same netlist, stale drills/missing layer cannot pass.

## 10 样机

Record revision, installed parts, firmware, source, cables, load, ambient, enclosure, probes, criteria and stop limits. Verify supplies and protection before increasing load. Compare open/enclosed, cold/hot, concurrent valleys and ripple at source, tabs and pins. Log power and temperatures over time. Separate calculations, EDA, plots, fit, bench and compliance evidence. [Report](../writing/README.md#delivery) only relevant outcomes.
