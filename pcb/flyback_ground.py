"""Check EasyEDA Pro positive Gerber regions against independently planned ground masks.

This reader accepts a narrow, explicit plot dialect. Unsupported artwork is
inconclusive, never a zero-area layer. Coordinates in the plan are mm, Y down.
"""
import math
import re
from zipfile import BadZipFile, ZipFile

from shapely import from_wkt
from shapely.errors import GEOSException
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

PRIMARY = ("13a", "13b")
SECONDARY = ("10a", "10b")


class Unsupported(Exception):
    """An input that needs a different plot reader."""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def supported(ok, message):
    if not ok:
        raise Unsupported(message)


def mask(value):
    if isinstance(value, list):
        require(len(value) == 4 and all(type(n) in (float, int) and math.isfinite(n)
                                        for n in value), "expected [xmin,ymin,xmax,ymax]")
        require(value[0] < value[2] and value[1] < value[3], "invalid box")
        geom = box(*value)
    else:
        require(isinstance(value, str), "expected polygon WKT")
        geom = from_wkt(value)
    require(geom.geom_type in ("Polygon", "MultiPolygon") and geom.is_valid and
            not geom.has_z and 0 < geom.area < math.inf, "invalid masking polygon")
    return geom


def parts(geom):
    if geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    return [p for g in getattr(geom, "geoms", ()) for p in parts(g)]


def example(geom):
    """The largest missing piece, with one point inside it for locating the fault."""
    piece = max(parts(geom), key=lambda p: p.area, default=geom)
    return dict(xy_mm=list(piece.representative_point().coords[0]), bbox_mm=list(piece.bounds))


def flash(xy, tool):
    kind, a, b = tool
    x, y = xy
    if kind == "R":
        return box(x-a, y-b, x+a, y+b)
    if a == b:
        return Point(xy).buffer(a, 32)
    r = min(a, b)
    return LineString([(x-a+r, y-b+r), (x+a-r, y+b-r)]).buffer(r, 32)


def gerber(lines, outline=False, vias=None):
    """Read the EasyEDA millimetre 4.5 export. Retain regions apart from other copper."""
    tools, pours, objects, pads = {}, [], [], {}
    region = last = tool = count = None
    path, section = [], None
    supported("%FSLAX45Y45*%" in lines and "%MOMM*%" in lines and
              lines[-1] == "M02*", "expected complete metric 4.5 Gerber")
    for line in lines[:-1]:
        if line.startswith("G04 "):
            if line.startswith("G04 Copper Areas: "):
                count = int(line[18:-1])
            m = re.fullmatch(r"G04 (Copper|Pad|Via|Track) (Start|End)\*", line)
            if m:
                section = m[1] if m[2] == "Start" else None
                last = None
            continue
        if line in ("%FSLAX45Y45*%", "%MOMM*%", "G75*"):
            continue
        m = re.fullmatch(r"%ADD(\d+)([CRO]),([\d.]+)(?:X([\d.]+))?\*%", line)
        if m:
            supported((m[2] == "C") == (m[4] is None), "aperture with hole or missing dimension")
            supported(float(m[3]) > 0 and float(m[4] or m[3]) > 0, "invalid aperture")
            tools[m[1]] = (m[2], float(m[3])/2, float(m[4] or m[3])/2)
            continue
        m = re.fullmatch(r"G54D(\d+)\*", line)
        if m:
            tool = tools[m[1]]
            continue
        if line == "G36*":
            supported(not outline and section == "Copper" and region is None, "non-pour region")
            region = []
            continue
        if line == "G37*":
            supported(region and len(region) >= 4 and region[0] == region[-1], "open pour")
            poly = Polygon(region)
            supported(poly.is_valid and poly.area > 0, "complex or invalid pour contour")
            pours.append(poly)
            region = last = None
            continue
        m = re.fullmatch(r"G01X(-?\d+)Y(-?\d+)D0([123])\*", line)
        supported(m, "unsupported Gerber command: " + line[:60])
        xy = (int(m[1])/1e5, -int(m[2])/1e5)
        op = m[3]
        if outline or region is not None:
            ring = path if outline else region
            supported(op == ("1" if ring else "2"), "multiple or invalid contours")
            ring.append(xy)
        elif op == "3":
            supported(section in ("Pad", "Via") and tool, "unclassified flash")
            shape = flash(xy, tool)
            if section == "Pad":
                pads.setdefault(xy, []).append(shape)
            elif vias is not None:
                vias.setdefault(xy, []).append((tool, shape))
            objects.append(shape)
        elif op == "1":
            supported(section == "Track" and last and tool and tool[0] == "C", "unsupported stroke")
            objects.append(LineString([last, xy]).buffer(tool[1], 32))
        last = xy
    if outline:
        supported(path and path[0] == path[-1] and len(path) >= 4, "open board outline")
        board = Polygon(path)
        supported(board.is_valid and board.area > 0, "invalid board outline")
        return board
    supported(region is None and count == len(pours), "incomplete copper regions")
    return pours, objects, pads


def drills(lines, hits=None):
    supported("METRIC,LZ,0000.00000" in lines and lines[-1] == "M30", "drill format")
    sizes = {}
    tool = None
    for line in lines[:-1]:
        if line.startswith(";") or line in ("M48", "METRIC,LZ,0000.00000", "%", "G05", "G90"):
            continue
        m = re.fullmatch(r"(T\d+)C([\d.]+)", line)
        if m:
            supported(float(m[2]) > 0, "invalid drill")
            sizes[m[1]] = float(m[2])/2
        elif line in sizes:
            tool = sizes[line]
        else:
            m = re.fullmatch(r"X(-?\d+\.\d+)Y(-?\d+\.\d+)", line)
            supported(m and tool, "unsupported drill command")
            xy = float(m[1]), -float(m[2])
            hole = Point(xy).buffer(tool, 32)
            if hits is not None:
                hits.setdefault(xy, []).append((tool, hole))
            yield hole


def load_plot(path, layers, features=None):
    with ZipFile(path) as archive:
        names = archive.namelist()
        require(len(set(names)) == len(names), "duplicate ZIP member")
        def lines(name):
            return [s.strip() for s in archive.read(name).decode("utf-8-sig").splitlines() if s.strip()]
        copper = {name for name in names if re.search(r"\.(?:GTL|GBL|G\d+|GL\d+|G[IP]\d+|GBR)$", name, re.I)}
        drill_files = {name for name in names if name.lower().endswith(".drl")}
        required = {"Gerber_TopLayer.GTL", "Gerber_BottomLayer.GBL"}
        supported(required <= copper and copper == set(layers.values()) and
                  len(copper) == len(layers), "missing, extra or unsupported copper layers")
        supported(drill_files and "Gerber_BoardOutlineLayer.GKO" in names, "outline or drills missing")
        supported(not any(re.search(r"\.(?:gm\d+|xln|rou|gml|gko)$", n, re.I)
                          for n in names if n != "Gerber_BoardOutlineLayer.GKO"),
                  "additional mechanical layers")
        board = gerber(lines("Gerber_BoardOutlineLayer.GKO"), True)
        bores = []
        for name in sorted(drill_files):
            source, hits = lines(name), {}
            bores.extend(drills(source, hits))
            if features is not None:
                features["drills"][name] = (hits, ";TYPE=PLATED" in source and ";TYPE=NON_PLATED" not in source)
        holes = unary_union(bores)
        supported(not holes.is_empty, "no drill hits for through-hole anchors")
        plots = {}
        for key, name in layers.items():
            try:
                vias = {}
                plots[key] = gerber(lines(name), vias=vias)
                if features is not None:
                    features["vias"][key] = vias
            except (Unsupported, GEOSException, UnicodeError) as exc:
                plots[key] = str(exc)
        return board, holes, plots


def stitch_distribution(top, bottom, centers, radius_mm):
    """Return pre-drill overlap and the subset far from verified stitch centers.

    Use one return path at a time. This is a geometric screen, not a test of
    electrical connectivity. The caller verifies the rings, plating and cuts.
    """
    require(type(radius_mm) in (int, float) and math.isfinite(radius_mm) and radius_mm > 0,
            "positive stitch review radius in mm")
    overlap = top.intersection(bottom)
    discs = []
    for xy in centers:
        require(isinstance(xy, (list, tuple)) and len(xy) == 2 and
                all(type(v) in (int, float) and math.isfinite(v) for v in xy),
                "invalid stitch center")
        point = Point(xy)
        require(overlap.contains(point), "stitch center outside two-layer overlap")
        discs.append(point.buffer(radius_mm, 64))
    return overlap, overlap.difference(unary_union(discs)) if discs else overlap


def stitch_exceptions(domains, plots, features, mapping, proof, emit):
    """Whitelist individual ring objects and drill walls, never a spatial cutout."""
    accepted = {}
    for net, domain in domains.items():
        if "stitch_vias" not in domain:
            continue
        require(domain["side"] == "primary", "stitch list only for supplemental primary copper")
        points = domain["stitch_vias"]
        require(isinstance(points, list) and points and all(
            isinstance(x, list) and len(x) == 2 and all(type(y) in (float, int) and math.isfinite(y)
                                                       for y in x) for x in points), "stitch coordinates")
        coords = set(map(tuple, points))
        require(len(coords) == len(points), "duplicate stitch coordinates")
        if not proof(domain.get("stitch_evidence")):
            emit(["13b"], "*", net, "HOLD", "missing native stitch evidence")
        if len(plots) != 2 or any(isinstance(plot, str) for plot in plots.values()):
            emit(["13b"], "*", net, "HOLD", "stitches require two readable copper layers")
            continue
        surfaces = {}
        for key, (pours, _, _) in plots.items():
            labels = mapping.get(key)
            if (isinstance(labels, list) and len(labels) == len(pours)
                    and all(isinstance(label, list) and len(label) == 4 for label in labels)):
                surfaces[key] = unary_union([p for p, label in zip(pours, labels)
                                             if label[1:3] == [net, "supplement"]])
        if len(surfaces) != 2:
            emit(["13b"], "*", net, "HOLD", "stitches need both pour mappings")
            continue
        # The EasyEDA combined PTH file includes its via-only subset.
        pth = {"Drill_PTH_Through.DRL", "Drill_PTH_Through_Via.DRL"}
        valid = set()
        for xy in sorted(coords):
            hits = {name: (d[xy], plated) for name, (d, plated) in features["drills"].items() if xy in d}
            if set(hits) != pth or not all(plated and len(items) == 1 and items[0][0] == .15
                                           for items, plated in hits.values()):
                emit(["13b"], "*", net, "FAIL", "stitch PTH or via drill mismatch", xy_mm=list(xy))
                continue
            for key, region in surfaces.items():
                rings = features["vias"][key].get(xy, [])
                if (len(rings) != 1 or rings[0][0] != ("C", .25, .25)
                        or not region.contains_properly(rings[0][1])):
                    emit(["13b"], key, net, "FAIL", "stitch ring absent or outside supplement", xy_mm=list(xy))
                    break
            else:
                valid.add(xy)
        # Keep all unrelated flashes and walls, even when they overlap the accepted ring.
        walls = unary_union([hole.boundary for hits, _ in features["drills"].values()
                             for xy, items in hits.items() if xy not in valid for _, hole in items])
        for key in surfaces:
            rings = {id(features["vias"][key][xy][0][1]) for xy in valid}
            # Check full disks too. The normal copper check subtracts the drill
            # interior and deliberately exempts the anchor land.
            pads = plots[key][2]
            lands = unary_union([g for group in pads.values() for g in group])
            for xy in sorted(valid):
                ring = features["vias"][key][xy][0][1]
                if ring.intersects(lands) or ring.intersects(walls):
                    emit(["13b"], key, net, "FAIL", "stitch on pad or other drill", xy_mm=list(xy))
            accepted[key, net] = rings, walls
    return accepted


def connectivity(primary, domain, copper, holes, pads, others, stitches=None):
    """Test the pour alone. Tracks and vias may not join otherwise disjoint pieces."""
    pieces = parts(copper)
    info = {"components": len(pieces), "anchor": domain.get("anchor")}
    if not pieces:
        return "FAIL", "no supplemental pour" if primary else "no return pour", info
    if not primary and len(pieces) != 1:
        return "FAIL", "split return on this layer", dict(info, **example(min(pieces, key=lambda x: x.area)))
    xy = domain.get("xy")
    if not (isinstance(xy, list) and len(xy) == 2 and
            all(type(n) in (int, float) and math.isfinite(n) for n in xy) and info["anchor"]):
        return "HOLD", "identify the anchor pin and coordinates", info
    lands = pads.get(tuple(xy), [])
    if len(lands) != 1:
        return "HOLD", "anchor flash missing or ambiguous", info
    land = lands[0]
    if not holes.contains(Point(xy)) or land.difference(holes).area == 0:
        return "HOLD", "verify through-hole anchor and annulus", info
    for piece in pieces:
        if piece.intersection(land).area == 0:
            return "FAIL", "no direct connection to anchor", dict(info, **example(piece))
    if primary:
        # Cut out the allowed pad. Even a point contact elsewhere is a bypass.
        allowed, walls = stitches if stitches is not None else (set(), holes.boundary)
        if stitches is not None:
            info["internal_stitches"] = len(allowed)
        neighbors = unary_union([g for g in others if g is not land and id(g) not in allowed] + [walls])
        extra = copper.intersection(neighbors).difference(land)
        if not extra.is_empty:
            return "FAIL", "contact outside the single anchor", dict(info, **example(extra))
    else:
        width = domain.get("min_neck_mm")
        if width is None:
            return "HOLD", "missing project neck width", info
        require(type(width) in (float, int) and math.isfinite(width) and width > 0, "min_neck_mm")
        info["eroded_components"] = len(parts(copper.buffer(-width/2)))
        if info["eroded_components"] != 1:
            return "HOLD", "measure bottleneck at project width", info
    return "PASS", "direct connection", info


def ac_boundary(spec, board, zones, domains, proof, emit):
    """Check the frozen input envelope independently of the clearance masks."""
    empty = Polygon()
    if not spec or not spec.get("area"):
        emit(["13a"], "*", "*", "HOLD", "missing AC front envelope")
        return empty
    region = mask(spec["area"]).intersection(board)
    primary = unary_union([z for n, z in zones.items() if domains[n]["side"] == "primary"])
    valid = (region.geom_type == "Polygon" and not region.interiors and
             region.area > 0 and primary.covers(region))
    points = set()
    for key in ("entry_xy", "rectifier_xy"):
        pair = spec.get(key)
        if not isinstance(pair, list) or len(pair) != 2:
            valid = False
            continue
        for xy in pair:
            require(isinstance(xy, list) and len(xy) == 2 and
                    all(type(v) in (int, float) and math.isfinite(v) for v in xy),
                    "invalid AC pin coordinates")
            points.add(tuple(xy))
            if not region.covers(Point(xy)):
                valid = False
    if not valid or len(points) != 4 or not proof(spec.get("evidence")):
        emit(["13a"], "*", "*", "HOLD", "verify AC envelope, entry and rectifier pins")
    # A missing pin record must not suppress a visible incursion.
    return region


def audit_exclusions(plan, report, board, zones, proof, text, emit):
    """Check each subtraction before union. A second mask must not hide an overreach."""
    checks = report.get("exclusion_checks", {})
    require(isinstance(checks, dict), "exclusion_checks must be an index map")
    items = plan["exclude"]
    require(set(checks) <= {str(i) for i in range(len(items))}, "unknown exclusion index")
    for i, item in enumerate(items):
        basis = item.get("basis")
        if basis == "projection" and item.get("decision") == "remove":
            continue
        layer = item["layer"]
        area = mask(item["area"]).intersection(board)
        record = checks.get(str(i))
        valid = (isinstance(record, dict) and record.get("basis") == basis
                 and record.get("layer") == layer and record.get("limit") is not None
                 and text(record.get("alternative")) and proof(record.get("evidence"))
                 and record["evidence"] != item.get("evidence"))
        if basis == "projection" and valid:
            valid = (record.get("net") == item.get("net")
                     and record.get("source_layer") == item.get("source_layer"))
        # A matching polygon does not establish an electrical reason to block another layer.
        if basis == "projection" and isinstance(record, dict):
            mechanism = record.get("mechanism")
            copied = mechanism == "same_layer"
            if copied or mechanism not in ("insulation", "multilayer", "coupling", "return_path") or not text(record.get("rationale")):
                for net, zone in zones.items():
                    region = area.intersection(zone)
                    if region.area > 0:
                        gate = "13a" if plan["domains"][net]["side"] == "primary" else "10a"
                        emit([gate], layer, net, "FAIL" if copied else "HOLD",
                             "same-layer rule used across dielectric" if copied else "missing projection basis",
                             exclude_index=i, **example(region))
        excess = area.difference(mask(record["limit"])) if valid else area
        if valid and excess.area == 0:
            continue
        for net, zone in zones.items():
            region = excess.intersection(zone)
            if region.area == 0:
                continue
            gate = "13a" if plan["domains"][net]["side"] == "primary" else "10a"
            if valid:
                emit([gate], layer, net, "FAIL", "exclusion beyond reviewed limit",
                     exclude_index=i, excess_mm2=region.area, **example(region))
            else:
                emit([gate], layer, net, "HOLD", "missing independent exclusion check",
                     exclude_index=i, unchecked_mm2=region.area, **example(region))


def inspect_windows(plan, report, layer, zones, labels, pours, holes, bare, proof, text, emit):
    """Check specified witness areas on real artwork without changing any exclusions."""
    windows = plan.get("windows", {})
    records = report.get("window_checks", {})
    require(isinstance(windows, dict) and isinstance(records, dict) and
            set(records) <= set(windows), "invalid ground window index")
    for name, spec in windows.items():
        require(text(name) and isinstance(spec, dict) and spec.get("layer") in plan["layers"],
                "invalid ground window or layer")
        if spec["layer"] != layer:
            continue
        domain, use = spec.get("domain"), spec.get("use")
        require(domain in zones and use in ("functional", "reference", "ground", "clear"),
                "invalid window domain or use")
        primary = plan["domains"][domain]["side"] == "primary"
        gate = "13a" if primary else "10a"
        region = mask(spec["area"])
        require(zones[domain].covers(region), "window outside ground domain")
        if use == "clear":
            target = bare
        else:
            net = spec.get("net")
            require(text(net) and (net == domain if use != "functional"
                                   else net not in zones), "window net / use mismatch")
            role = ("supplement" if primary else "return") if use == "ground" else "other"
            target = unary_union([p for p, (_, n, r, _) in zip(pours, labels)
                                  if n == net and r == role]).difference(holes)
        missing = region.difference(target)
        record = records.get(name)
        complete = (isinstance(record, dict) and text(record.get("reason")) and
                    text(record.get("alternative")) and proof(record.get("evidence")))
        status = "FAIL" if missing.area > 0 else ("PASS" if complete else "HOLD")
        why = {"FAIL": "window artwork mismatch", "HOLD": "missing window review",
               "PASS": "window verified"}[status]
        emit([gate], layer, domain, status, why, window=name, use=use,
             mismatch_mm2=missing.area, **(example(missing) if missing.area else {}))


def inspect(plan, report, path, proof, text, rows):
    def emit(gates, layer, net, status, reason, **values):
        for gate in gates:
            rows.append(dict(gate=gate, layer=layer, net=net, status=status, reason=reason, **values))

    both = PRIMARY + SECONDARY
    layers, domains = plan["layers"], plan["domains"]
    require(isinstance(layers, dict) and isinstance(domains, dict) and
            all(map(text, layers)) and all(map(text, domains)), "ground scope")
    full = plan.get("scope") == "full"
    require(full or plan.get("scope") == "probe", "ground scope must be full or probe")
    if not full:
        emit(both, "*", "*", "HOLD", "local probe only")
    if not proof(plan.get("evidence")) or not proof(report.get("source")):
        emit(both, "*", "*", "HOLD", "missing mask basis or native net mapping")
        return
    features = dict(vias={}, drills={})
    board, holes, plots = load_plot(path, layers, features)
    zones = {}
    for net, d in domains.items():
        if not text(d.get("anchor")):
            emit(["13b" if d["side"] == "primary" else "10b"], "*", net, "HOLD",
                 "missing anchor identity")
        require(d["side"] in ("primary", "secondary"), "invalid ground domain")
        zone = mask(d["zone"]).intersection(board)
        require(zone.area > 0 and all(zone.intersection(z).area == 0 for z in zones.values()),
                "empty or overlapping ground domains")
        zones[net] = zone
    for side, gates in (("primary", PRIMARY), ("secondary", SECONDARY)):
        if not any(d["side"] == side for d in domains.values()):
            emit(gates, "*", "*", "HOLD", "missing " + side + " domain")
    ac = ac_boundary(plan.get("ac_front"), board, zones, domains, proof, emit)
    exclusions = []
    for index, e in enumerate(plan["exclude"]):
        require(e["layer"] in layers or e["layer"] == "*", "unknown exclusion layer")
        require(e["kind"] in ("keepout", "occupied"), "unknown exclusion type")
        if not text(e.get("reason")) or not proof(e.get("evidence")):
            emit(both, e["layer"], "*", "HOLD", "unsubstantiated exclusion")
        shape = mask(e["area"])
        basis = e.get("basis")
        target = e["layer"]
        source = e.get("source_layer")
        if basis == "projection":
            # One decision per net and ordered layer pair. Never promote a
            # same-layer clearance to a board-wide exclusion by default.
            if not (source in layers and target in layers and source != target and
                    text(e.get("net")) and e["kind"] == "keepout" and
                    e.get("decision") in ("keep", "remove") and
                    proof(e.get("review")) and e["review"] != e.get("evidence")):
                issue = "unreviewed cross-layer exclusion"
            elif e["decision"] == "remove":
                continue  # Rejected masks cannot hide an uncovered area.
            else:
                issue = None
        elif (basis == "structure" or (basis == "local" and target in layers)) and source is None:
            issue = None
        else:
            issue = "classify exclusion or specify a single local layer"
        kind = e["kind"]
        if issue:
            affected = [n for n, z in zones.items() if shape.intersection(z).area > 0]
            if not affected:
                emit(["10a", "13a"], target, "*", "HOLD", issue, exclude_index=index)
            for net in affected:
                gate = "13a" if domains[net]["side"] == "primary" else "10a"
                emit([gate], target, net, "HOLD", issue, exclude_index=index)
            if basis == "projection":
                # Neither a void nor copper proves a defect until review.
                kind = "occupied"
        exclusions.append((target, kind, shape))
    mapping = report.get("layers", {})
    require(set(mapping) <= set(layers), "unknown ground layer")
    stitches = stitch_exceptions(domains, plots, features, mapping, proof, emit)
    for layer, plot in plots.items():
        if isinstance(plot, str):
            emit(both, layer, "*", "HOLD", plot)
            continue
        pours, objects, pads = plot
        labels = mapping.get(layer)
        if not isinstance(labels, list) or len(labels) != len(pours):
            emit(both, layer, "*", "HOLD", "need one native label per Gerber region")
            continue
        groups = {net: [] for net in domains}
        for shape, (ident, net, role, area) in zip(pours, labels):
            require(text(ident) and text(net) and type(area) in (float, int) and area > 0 and
                    abs(area - shape.area) <= 1e-6, "ground region identity or area mismatch")
            side = domains.get(net, {}).get("side")
            if side == "primary":
                require(role in ("supplement", "other"), "classify primary ground")
            else:
                require(role == ("return" if side else "other"), "ground domain / role mismatch")
            if role != "other":
                groups[net].append(shape)
        skip = [(kind, shape) for key, kind, shape in exclusions if key in (layer, "*")]
        forbidden = unary_union([g for k, g in skip if k == "keepout"])
        available = board.difference(unary_union([holes] + [g for _, g in skip]))
        # Measure the visible void before *any* claimed exclusion, including AC.
        bare = board.difference(unary_union([holes, *objects, *pours]))
        inspect_windows(plan, report, layer, zones, labels, pours, holes, bare, proof, text, emit)
        unknown = available.difference(unary_union(list(zones.values())))
        if full and unknown.area > 0:
            emit(both, layer, "*", "HOLD", "unassigned board area",
                 unassigned_mm2=unknown.area, **example(unknown))
        for net, selected in groups.items():
            d = domains[net]
            primary = d["side"] == "primary"
            a, b = PRIMARY if primary else SECONDARY
            required = available.intersection(zones[net])
            copper = unary_union(selected).difference(holes)
            if primary and not ac.is_empty:
                # Node the AC boundary and keepouts in one overlay. Sequential
                # cuts can leave rounding slivers on shared diagonal edges.
                excluded = unary_union([holes, ac] + [g for _, g in skip])
                required = board.intersection(zones[net]).difference(excluded)
                # Include every supplemental G36 feed, even in occupied areas.
                hit = copper.intersection(ac)
                invaded = hit.area > 0
                emit([a], layer, net, "FAIL" if invaded else "PASS",
                     "supplement in AC front" if invaded else "AC front clear",
                     ac_overlap_mm2=hit.area, **(example(hit) if invaded else {}))
            gap = required.difference(copper)
            blank = bare.intersection(zones[net])
            metrics = dict(raw_blank_mm2=blank.area,
                           excluded_blank_mm2=blank.difference(required).area,
                           required_mm2=required.area, missing_mm2=gap.area,
                           missing_count=len(parts(gap)), regions=len(selected))
            if gap.area > 0:
                emit([a], layer, net, "FAIL", "uncovered ground", **metrics, **example(gap))
            elif required.area == 0:
                emit([a], layer, net, "HOLD", "empty required area", **metrics)
            else:
                emit([a], layer, net, "PASS", "covered", **metrics)
            excess = copper.intersection(forbidden)
            if full:
                excess = excess.union(copper.difference(zones[net]))
            if excess.area > 0:
                emit([a], layer, net, "FAIL", "ground outside domain or in keepout", **example(excess))
            selected_ids = {id(g) for g in selected}
            other = objects + [g for g in pours if id(g) not in selected_ids]
            state, why, info = connectivity(primary, d, copper, holes, pads, other, stitches.get((layer, net)))
            emit([b], layer, net, state, why, **info)
    audit_exclusions(plan, report, board, zones, proof, text, emit)


def evaluate(plan, report, path, proof, text):
    rows = []
    try:
        inspect(plan, report, path, proof, text, rows)
    except (BadZipFile, Unsupported, GEOSException, UnicodeError, NotImplementedError) as exc:
        rows.extend(dict(gate=g, layer="*", net="*", status="HOLD", reason=str(exc))
                    for g in PRIMARY + SECONDARY)
    return rows
