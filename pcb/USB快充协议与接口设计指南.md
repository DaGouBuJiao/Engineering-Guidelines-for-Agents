# USB 快充协议与接口设计指南

[按阶段选篇、逐页读取和核对证据](../review/README.md)

<a id="agent"></a>
## 0 执行

Read [PCB 共用规则](common.md) once, then [检查表](#check) by state/channel. Verify the exact port configuration even for integrated converters. For mains, isolation and slots see [反激](隔离反激设计指南.md).

<a id="profile"></a>
## 1 约束

Apply [小板默认值](common.md#small) and [国产优先](../bom/README.md#selection) before part lock. Recheck legacy parts.

<a id="power"></a>
## 2 端口供电

Source ports only. Check data, sink and dual-role requirements separately. Match exact port combination and controller suffix. Map shared vs independent rails, per-port recognition, shunts, switches, discharge, detection and returns. Check integrated power stages separately per [Buck](同步降压设计指南.md) or [AC/DC](隔离反激设计指南.md).

- **Per simultaneous state**　`Pin≈(VA IA + VC IC)/η` for shared input-to-socket efficiency. Independent rails divide separately. Starting at COUT? Add FET, shunt, copper and contact losses through sockets. Count [TX input](全桥谐振逆变设计指南.md#power) once.
- Mark bus/socket sides, pinout, body diodes, gate drive and voltage sense for each FET including dual packages. For internal switches identify observable endpoints. Trace on/off, controller unpowered and residual VBUS. Check reverse paths via diodes, sense, pullups and discharge. Verify blocking, pulse energy, discharge segment and re-enable conditions.

<a id="floorplan"></a>
## 3 分区

Confirm A/C order from front and actual bottom drawing. Check plug boots together, shell stakes, through pins, insertion, overhang, housing and tool access. Keep controller bypass, shunts, switches, discharge and sense close. Split after filter. Reserve TVS, CC caps, returns and probes before routing. With TX split at input, route control along quiet edge. Reconsider split boards if returns break or hotspots stack.

<a id="usb"></a>
## 4 入口保护

**A+C**　trace A D± and C D±, CC1, CC2 separately through **every physical contact** in both orientations. Shared VBUS never implies joined D lines. Scope shell, shield, VBUS and other pins separately.

- **Continuous copper**　contact → TVS signal pad → filter cap signal pad if fitted/reserved → IC. Both parts shunt to specified returns. Place at socket, separate dirty/clean sides, shortest protection return. DNP preserves signal continuity only. [TI ESD](https://www.ti.com/lit/an/slva680a/slva680a.pdf)
- Check TVS standoff, dynamic clamp, capacitance, polarity and leakage. Include IC, socket and parasitics in protocol load. SOD-323 DNP, 330 pF per CC, upright through-hole C and LED removal are project options. Never copy CC load to data. When removing LEDs, reconcile dedicated resistors, drive, GPIO, refs and BOM. Preserve shared functions.
- Verify initial connection. On separate fresh copper copies remove **all** signal metal in one pad footprint, including overlapping pours/tracks. Cut TVS → entry reaches neither IC nor cap. Cut cap → entry still reaches TVS but not IC. Both cuts alone proving disconnect cannot certify order. Check alternate contacts, layers and stubs. Redefine boundaries for arrays, muxes, internal links and buses.

<a id="protocol"></a>
## 5 协议与切换

**Log per port/orientation/order/load**　controller capability → firmware advertisement → negotiated contract → sustained socket V/I/time/temp. Attach protocol trace aligned to both VBUS, switch voltages, VGS and branch currents. Verify per-port and total limits separately. Mark faults hidden by shared sensing.

- [CC](https://www.ti.com/document-viewer/lit/html/SSZT279/GUID-93D270F9-DBC1-4A38-9BCE-20937FB7D8B0)　pin mux, role, reset/unattached state, active CC and enable timing.
- [PD/PPS](https://www.usb.org/sites/default/files/D2T2-1%20-%20USB%20Power%20Delivery.pdf)　fixed PDO/current vs cable and power stage. Capture capabilities, request, response, ready. **APDO range/current/power**　test low/mid/high and adjacent steps under load/limit.
- [QC](https://www.qualcomm.com/news/onq/2015/09/introducing-quick-charge-30-next-generation-fast-charging-technology)　target version, allowed pins, D± map, enable, exclusions, negotiation, exit and fallback. Repeat with different cable/load.
- Test A alone, C alone in both orientations, A→C, C→A, simultaneous, empty cable vs device, light load, detach and rapid replug. Define debounce and restoration. **Shared 5 V policy if specified**　withdraw HV, renegotiate/discharge, verify bus, then enable second port. Check for old HV pulse, chatter and cross-feed.
- With [TX](全桥谐振逆变设计指南.md#wlc)　one state table for power owner, commands, ACK/readback, throttling, enable, timeout and recovery. Verify I²C roles/address, pullup domains, firmware, reset and single-rail backfeed.

<a id="copper"></a>
## 6 实铜

[Pour and Kelvin checks](common.md#copper). Trace COUT ± to every contact. Size shared copper for simultaneous current and branches for port limits. Check discharge boundaries, bypasses, shell, anchors and shield vs signal ground.

<a id="fab"></a>
## 7 制造

[Footprints, vias, mask and silk](common.md#fab). Verify assembled probe access.

<a id="review"></a>
## 8 改版

[Snapshot, repour and readback](common.md#review). **Synthetic faults**　inner TVS bypass and reversed TVS/cap must both fail.

<a id="check"></a>
## 9 送审检查

- [ ] 01　baseline, scope, hand edits, locked geometry
- [ ] 02　exact EVB/pins, 国产比选、国外料依据, supply, cost, library, substitutes and BOM
- [ ] 03　port states, orientation, total budget
- [ ] 04　switching, discharge, blocking and limits
- [ ] 05　partition, both faces, fit, tails and access
- [ ] 06　every contact passes protection order, DNP identified
- [ ] 07　land map, exposure, mask and paste
- [ ] 08　input ground via groups and first necks
- [ ] 09　advertised, enabled, negotiated and loaded states
- [ ] 10　track removal, necks, thermal paths and 100% solid pad coverage
- [ ] 11　shunt contacts and shared-sense limits
- [ ] 12　all-layer gaps, exceptions, width, joins, 45° turns and return continuity
- [ ] 13　through vias outside pads, R/C, silk and assembly marks
- [ ] 14　dual attach, I²C fallback, LEDs and options
- [ ] 15　ERC/DRC, warnings, pin diff, plots, drills and repour
- [ ] 16　matching assembly, exceptions and bench plan

<a id="bench"></a>
## 10 样机

Run sections 4–5 across loads, both plugs, TX ping/start/ramp/stop, resets and rail loss. Record step response, droop, current limits, reverse feed, IC/FET/shunt/tab/socket heating, fitted vs DNP, specified ESD tests, first solder and insertion cycles.
