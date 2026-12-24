"""Synthetic fixtures only. The distances and angles here are not design rules."""
import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from flyback_check import GATES, main, sha


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def row(s):
    return dict(key=[s, "pulse", "B", "B"], gap_mm=2.0, run_mm=0.0,
                overlap_mm2=0.0, nearest_xy=[0, 0, 2, 0], evidence="map.txt")


LAYERS = {"T": "Gerber_TopLayer.GTL", "B": "Gerber_BottomLayer.GBL"}
P = ("PGND", "supplement", [1, 0, 14, 10])
S = ("SGND", "return", [16, 0, 30, 10])
VIA = "G04 Via Start*\nG54D10*\nG01X800000Y-500000D03*\nG04 Via End*"
TRACE = "G04 Track Start*\nG54D10*\nG01X2100000Y-500000D02*\nG01X2800000Y-500000D01*\nG04 Track End*"


def rectangle(bounds):
    a, b, c, d = bounds
    return "\n".join(f"G01X{round(x*1e5)}Y{round(-y*1e5)}D0{op}*"
                     for x, y, op in [(a,b,2), (c,b,1), (c,d,1), (a,d,1), (a,b,1)])


def artwork(path, top=(P, S), bottom=(P, S), extra="", drill=""):
    header = "%FSLAX45Y45*%\n%MOMM*%\n%ADD10C,1.200*%\n"
    labels = {}
    with ZipFile(path, "w") as z:
        z.writestr("Gerber_BoardOutlineLayer.GKO", header + rectangle([0, 0, 30, 10]) + "\nM02*")
        z.writestr("Drill_PTH_Through.DRL", "M48\nMETRIC,LZ,0000.00000\nT01C0.80\n%\nT01\n"
                   "X2.0Y-5.0\nX20.0Y-5.0\n" + drill + "\nM30")
        for key, regions in [("T", top), ("B", bottom)]:
            lines = [header, "G04 Pad Start*", "G54D10*", "G01X200000Y-500000D03*",
                     "G01X2000000Y-500000D03*", "G04 Pad End*", extra if key == "B" else "",
                     f"G04 Copper Areas: {len(regions)}*", "G04 Copper Start*"]
            labels[key] = []
            for i, (net, role, bounds) in enumerate(regions):
                lines.extend(["G36*", rectangle(bounds), "G37*"])
                a, b, c, d = bounds
                labels[key].append([key + str(i), net, role, (c-a)*(d-b)])
            z.writestr(LAYERS[key], "\n".join(lines + ["G04 Copper End*", "M02*"]))
    return dict(layers=labels, artwork_sha256=sha(path), source="map.txt")


class TestReview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        for f in ("map.txt", "old.txt", "split.txt"):
            (self.d / f).write_text("synthetic " + f, encoding="utf-8")
        src = {s: dict(pins=[s + ".1", s + ".2"], layers=["B"], trace="map.txt",
                       role=s, channel="OC") for s in ("FB_GO", "FB_RETURN", "LED_A", "LED_K")}
        src["FB_RETURN"].update(join="STAR.1", split="split.txt")
        rule = dict(min_gap_mm=1, max_run_mm=1, max_overlap_mm2=0, basis="synthetic test")
        self.p = dict(rev="b", mode="EDIT", opto=True, channels=["OC"], near_mm=3, angle_deg=0,
                      sensitive=src, aggressors=dict(pulse=dict(pins=["S.1"], role="SW",
                      layers=["B"], trace="map.txt")),
                      limits={s: {"pulse": {"same": rule}} for s in src})
        self.b = dict(rev="a", artwork="old.txt", near_mm=3, angle_deg=0, rows=[row(s) for s in src])
        self.r = dict(rev="b", artwork="new.zip", baseline="base.json", rows=[row(s) for s in src],
                      gates={g: dict(status="PASS", reason="synthetic", evidence="map.txt") for g in GATES})
        self.p["ground"] = dict(scope="full", evidence="map.txt", layers=LAYERS.copy(),
            ac_front=dict(area=[0, 0, 1, 10], evidence="map.txt",
                          entry_xy=[[.1,2],[.1,8]], rectifier_xy=[[.9,2],[.9,8]]),
            domains=dict(PGND=dict(side="primary", zone=[0,0,14,10], anchor="C1.2", xy=[2,5]),
                         SGND=dict(side="secondary", zone=S[2], anchor="C2.2", xy=[20,5], min_neck_mm=.2)),
            exclude=[dict(layer="*", kind="keepout", basis="structure", area=[14,0,16,10], reason="gap", evidence="map.txt")])
        self.plot()
        self.write()

    def plot(self, **kwargs):
        self.r["ground"] = artwork(self.d / "new.zip", **kwargs)

    def write(self):
        dump(self.d / "plan.json", self.p)
        dump(self.d / "base.json", self.b)
        self.r["plan_sha256"] = sha(self.d / "plan.json")
        self.r["sha256"] = {f: sha(self.d / f) for f in
                            ("map.txt", "old.txt", "new.zip", "base.json", "split.txt")}
        dump(self.d / "report.json", self.r)

    def run_case(self, code, save=True):
        if save:
            self.write()
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            rc = main(["check", self.d / "plan.json", self.d / "report.json"])
        self.assertEqual(rc, code, stream.getvalue())
        return json.loads(stream.getvalue())

    def test_complete(self):
        self.run_case(0)

    def test_only_switch_edge_moved(self):
        self.r["rows"][1].update(gap_mm=0.5, nearest_xy=[0, 0, .5, 0])
        data = self.run_case(1)
        self.assertIn("FB_RETURN", data["fail"][0])

    def test_parallel_without_overlap(self):
        self.r["rows"][0].update(run_mm=2, run_gap_mm=2, run_xy=[0, 0, 0, 2])
        self.run_case(1)

    def test_regression_inside_limit(self):
        self.r["rows"][1].update(gap_mm=1.5, nearest_xy=[0, 0, 1.5, 0])
        change, = self.run_case(2)["changes"]
        self.r["reviews"] = [dict(change, cause="test edge change", decision="test review",
                                  verify="test scope", evidence="map.txt")]
        self.run_case(0)
        self.r["rows"][1].update(gap_mm=1.4, nearest_xy=[0, 0, 1.4, 0])
        self.run_case(2)

    def test_missing_return(self):
        del self.p["sensitive"]["FB_RETURN"]
        del self.r["rows"][1]
        self.assertIn("FB_RETURN", self.run_case(2)["hold"][0])

    def test_no_ground_split(self):
        del self.p["sensitive"]["FB_RETURN"]["split"]
        self.run_case(2)

    def test_second_channel(self):
        self.p["channels"].append("OC2")
        self.run_case(2)

    def test_empty(self):
        self.r["rows"] = []
        self.run_case(2)

    def test_missing_layer(self):
        self.p["aggressors"]["pulse"]["layers"].append("T")
        self.assertEqual(self.run_case(2)["expected"], 8)

    def test_duplicate(self):
        self.r["rows"][-1] = self.r["rows"][0]
        self.run_case(3)

    def test_stale_file(self):
        (self.d / "new.zip").write_text("new photoplot", encoding="utf-8")
        self.run_case(3, False)

    def test_hold_not_pass(self):
        self.r["gates"]["03"]["status"] = "HOLD"
        self.run_case(2)

    def test_nan(self):
        self.r["rows"][0]["gap_mm"] = float("nan")
        self.run_case(3)

    def test_missing_limit(self):
        del self.p["limits"]["FB_GO"]
        self.run_case(2)

    def test_gate_set(self):
        del self.r["gates"]["09"]
        self.run_case(3)

    def test_mismatched_plan(self):
        (self.d / "plan.json").write_bytes((self.d / "plan.json").read_bytes() + b" ")
        self.run_case(3, False)

    def test_new(self):
        self.p["mode"] = "NEW"
        del self.r["baseline"]
        self.run_case(0)

    def test_cross(self):
        self.p["mode"] = "NEW"
        self.p["aggressors"]["pulse"]["layers"] = ["T"]
        for r in self.r["rows"]:
            r["key"][3] = "T"
            self.p["limits"][r["key"][0]]["pulse"]["cross"] = dict(
                min_gap_mm=0, max_run_mm=1, max_overlap_mm2=.05, basis="synthetic test")
        self.r["rows"][0].update(gap_mm=0, nearest_xy=[0, 0, 0, 0],
                                 overlap_mm2=.06, overlap_xy=[0, 0])
        self.run_case(1)

    def test_confirmed_omission_beats_manual_gates(self):
        self.plot(top=(("PGND", "other", P[2]), ("SGND", "return", [16, 0, 29, 10]),
                       ("VOUT", "other", [29, 0, 30, 10])))
        for status in ("PASS", "HOLD", "NA"):
            self.r["gates"]["10"]["status"] = self.r["gates"]["13"]["status"] = status
            data = self.run_case(1)
            self.assertEqual(data["effective_gates"], {"10": "FAIL", "13": "FAIL"})
            bad = {r["gate"]: r for r in data["ground_checks"] if r["status"] == "FAIL"}
            self.assertEqual(set(bad), {"10a", "13a", "13b"})
            self.assertEqual(bad["10a"]["bbox_mm"], [29, 0, 30, 10])
            self.assertAlmostEqual(bad["10a"]["missing_mm2"], 10)
            self.assertEqual(bad["13a"]["regions"], 0)

    def test_split_return_even_with_trace_and_intact_other_layer(self):
        self.plot(bottom=(P, ("SGND", "return", [16, 0, 23, 10]),
                         ("SGND", "return", [24, 0, 30, 10])), extra=TRACE)
        self.p["ground"]["exclude"].append(dict(layer="B", area=[23, 0, 24, 10], kind="occupied", basis="local",
                                                reason="routing", evidence="map.txt"))
        fail, = self.run_case(1)["fail"]
        self.assertIn("10b B SGND", fail)

    def test_via_bypass(self):
        self.plot(extra=VIA)
        fail, = self.run_case(1)["fail"]
        self.assertIn("13b B PGND", fail)

    def test_drill_wall(self):
        self.plot(drill="X8.0Y-5.0")
        self.assertEqual(len(self.run_case(1)["fail"]), 2)

    def test_touch_at_corner(self):
        self.plot(bottom=(P, S, ("PGND", "other", [14, 10, 15, 11])))
        self.assertIn("13b B", self.run_case(1)["fail"][0])

    def test_disconnected_primary(self):
        self.plot(top=(("PGND", "supplement", [3, 0, 14, 10]), S))
        self.assertTrue(any("13b T" in s for s in self.run_case(1)["fail"]))

    def test_no_regions(self):
        self.plot(bottom=())
        self.assertEqual(len(self.run_case(1)["fail"]), 4)

    def test_ac_front_both_layers_and_feed(self):
        # An occupied mask cannot hide a narrow supplemental feed in the AC area.
        feed = ("PGND", "supplement", [.25, 3, 1, 3.1])
        self.plot(top=(P, feed, S), bottom=(("PGND", "supplement", [0,0,14,10]), S))
        self.p["ground"]["exclude"].append(dict(layer="T", kind="occupied", basis="local",
            area=[0,0,1,10], reason="routing", evidence="map.txt"))
        data = self.run_case(1)
        errors = {r["layer"]: r for r in data["ground_checks"] if r["status"] == "FAIL"}
        self.assertEqual(set(errors), {"T", "B"})
        self.assertAlmostEqual(errors["T"]["ac_overlap_mm2"], .075)
        self.assertEqual(errors["B"]["ac_overlap_mm2"], 10)
        self.assertIn("xy_mm", errors["T"])
        self.assertEqual(data["effective_gates"], {"10":"PASS", "13":"FAIL"})

    def test_ac_front_inner_layer(self):
        self.plot(bottom=(("PGND", "supplement", [0,0,14,10]), S))
        report = self.r["ground"]
        with ZipFile(self.d / "new.zip") as z:
            inner = z.read(LAYERS["B"])
        labels = report["layers"]["B"]
        self.plot()
        name = "Gerber_Inner1.G1"
        self.p["ground"]["layers"]["I1"] = name
        with ZipFile(self.d / "new.zip", "a") as z:
            z.writestr(name, inner)
        report = self.r["ground"]
        report["artwork_sha256"] = sha(self.d / "new.zip")
        report["layers"]["I1"] = [["I" + key, *rest] for key, *rest in labels]
        bad, = [r for r in self.run_case(1)["ground_checks"] if r["status"] == "FAIL"]
        self.assertEqual((bad["layer"], bad["ac_overlap_mm2"]), ("I1", 10))

    def test_functional_return_not_supplement(self):
        self.plot(top=(P, S, ("PGND", "other", [.2, 4, .5, 6])))
        data = self.run_case(0)
        self.assertEqual([r["ac_overlap_mm2"] for r in data["ground_checks"]
                          if "ac_overlap_mm2" in r], [0, 0])

    def test_ac_front_basis(self):
        ac = self.p["ground"].pop("ac_front")
        self.p["ground"]["exclude"].append(dict(layer="*", kind="keepout", basis="structure",
            area=ac["area"], reason="entry", evidence="map.txt"))
        self.assertEqual(self.run_case(2)["effective_gates"]["13"], "HOLD")
        self.p["ground"]["ac_front"] = ac
        ac["entry_xy"][0] = [2, 2]
        self.run_case(2)
        ac["entry_xy"][0] = [.1, 2]
        ac["area"] = "POLYGON ((0 0,1 0,1 10,0 10,0 0),(.2 2,.8 2,.8 3,.2 3,.2 2))"
        self.run_case(2)
        ac["area"] = [0,0,1,10]
        del ac["evidence"]
        self.run_case(2)
        self.plot(top=(("PGND", "supplement", [0,0,14,10]), S))
        self.assertEqual(self.run_case(1)["effective_gates"]["13"], "FAIL")

    def audit(self, i, limit):
        entry = self.p["ground"]["exclude"][i]
        record = dict(basis=entry["basis"], layer=entry["layer"], limit=limit,
                      evidence="split.txt", alternative="narrower routing checked against mask")
        if entry["basis"] == "projection":
            record.update(net=entry["net"], source_layer=entry["source_layer"])
        self.r["ground"].setdefault("exclusion_checks", {})[str(i)] = record
        return record

    def test_reviewed_projection_cannot_hide_oversized_window(self):
        cut = ("PGND", "supplement", [1,0,12,10])
        self.plot(top=(cut,S))
        item = dict(layer="T", basis="projection", net="HV", source_layer="B",
                    kind="keepout", decision="keep", area=[12,0,14,10], reason="startup",
                    evidence="map.txt", review="split.txt")
        self.p["ground"]["exclude"].append(item)
        self.assertEqual(self.run_case(2)["effective_gates"]["13"], "HOLD")
        review = self.audit(1, [13,0,14,10])
        fail, = [r for r in self.run_case(1)["ground_checks"] if r["status"] == "FAIL"]
        self.assertEqual((fail["exclude_index"], fail["excess_mm2"], fail["layer"]), (1,10,"T"))
        review["limit"] = [12,0,14,10]
        rows = self.run_case(0)["ground_checks"]
        summary, = [r for r in rows if r["net"] == "PGND" and r["layer"] == "T" and "raw_blank_mm2" in r]
        self.assertEqual((summary["raw_blank_mm2"], summary["excluded_blank_mm2"],
                          summary["missing_mm2"]), (30, 30, 0))
        for key, value in (("layer","B"),("net","CL_1"),("source_layer","T"),
                           ("evidence","map.txt"),("alternative","TODO"),("evidence","absent.txt")):
            old = review[key]
            review[key] = value
            self.run_case(2)
            review[key] = old

    def test_grid_and_body_overlap_audit(self):
        self.plot(top=(P, ("SGND","return",[18,0,30,10])))
        for basis, name in (("structure","controller"), ("local","grid")):
            self.p["ground"]["exclude"].append(dict(layer="T", kind="occupied", basis=basis,
                area=[16,0,18,10], reason=name, evidence="map.txt"))
        self.audit(1, [16,0,17,10])
        self.audit(2, [16,0,18,10])
        result = self.run_case(1)
        self.assertEqual(result["effective_gates"], {"10":"FAIL","13":"PASS"})
        self.assertTrue(any(r.get("excess_mm2")==10 for r in result["ground_checks"]))
        self.r["ground"]["exclusion_checks"]["1"]["limit"] = [16,0,18,10]
        self.run_case(0)
        self.r["ground"]["exclusion_checks"]["3"] = {}
        self.run_case(3)

    def test_reverse_side_resistor_window(self):
        # The bottom resistor occupies its own layer. Removing a rejected
        # projection must expose the missing TOP ground only.
        cut = ("PGND", "supplement", [1,0,13,10])
        self.plot(top=(cut,S), bottom=(cut,S))
        local = dict(kind="occupied", layer="B", basis="local", area=[13,0,14,10],
                     reason="resistor", evidence="map.txt")
        projection = dict(local, kind="keepout", basis="projection", layer="T",
                          source_layer="B", net="CL_1", reason="coupling review")
        self.p["ground"]["exclude"].extend([local, projection])
        self.assertIn("unreviewed", self.run_case(2)["hold"][0])
        self.plot(bottom=(cut,S))
        self.run_case(2)
        projection.update(review="split.txt", decision="keep")
        self.audit(1, [13,0,14,10])
        self.audit(2, [13,0,14,10])
        self.assertIn("keepout", self.run_case(1)["fail"][0])
        self.plot(top=(cut,S), bottom=(cut,S))
        self.audit(1, [13,0,14,10])
        self.audit(2, [13,0,14,10])
        self.run_case(0)
        projection["decision"] = "remove"
        data = self.run_case(1)
        bad, = [r for r in data["ground_checks"] if r["status"] == "FAIL"]
        self.assertEqual((bad["gate"], bad["layer"], bad["missing_mm2"]), ("13a","T",10))
        self.plot(bottom=(cut,S))
        self.audit(1, [13,0,14,10])
        self.run_case(0)

    def test_exclusion_scope(self):
        item = dict(layer="*", kind="keepout", area=[.2,3,.8,4],
                    reason="clamp", evidence="map.txt")
        self.p["ground"]["exclude"].append(item)
        self.run_case(2)
        item.update(basis="local")
        self.run_case(2)
        item.update(basis="projection", source_layer="B", net="CL_2",
                    review="split.txt", decision="keep")
        self.run_case(2)
        item["layer"] = "B"
        self.run_case(2)
        item.update(layer="T", review="map.txt")
        self.run_case(2)
        item.update(review="split.txt", net="")
        self.run_case(2)

    def test_keepout(self):
        self.p["ground"]["exclude"][0]["area"][2] = 17
        self.assertIn("keepout", self.run_case(1)["fail"][0])

    def test_unassigned_area(self):
        self.p["ground"]["exclude"] = []
        self.assertIn("unassigned", self.run_case(2)["hold"][0])

    def test_missing_basis_or_blanket_exemption(self):
        self.p["ground"]["exclude"][0]["reason"] = ""
        self.run_case(2)
        self.p["ground"]["exclude"] = [dict(layer="*", kind="occupied", basis="local", area=[0, 0, 30, 10],
                                             reason="test", evidence="map.txt")]
        self.run_case(2)

    def test_probe_only(self):
        self.p["ground"]["scope"] = "probe"
        self.assertEqual(self.run_case(2)["effective_gates"], {"10": "HOLD", "13": "HOLD"})

    def test_legacy(self):
        del self.p["ground"], self.r["ground"]
        self.assertEqual(self.run_case(2)["effective_gates"], {"10": "HOLD", "13": "HOLD"})

    def test_missing_label_does_not_hide_other_layer_failure(self):
        self.plot(bottom=(P,))
        del self.r["ground"]["layers"]["T"]
        self.assertEqual(self.run_case(1)["effective_gates"], {"10": "FAIL", "13": "HOLD"})

    def test_neck(self):
        self.plot(top=(P, ("SGND", "return", [16, 0, 22, 10]),
                       ("SGND", "return", [22, 4.95, 24, 5.05]), ("SGND", "return", [24, 0, 30, 10])))
        for a, b in ((0, 4.95), (5.05, 10)):
            self.p["ground"]["exclude"].append(dict(layer="T", kind="occupied", basis="local", area=[22,a,24,b],
                                                    reason="synthetic", evidence="map.txt"))
        self.assertIn("bottleneck", self.run_case(2)["hold"][0])

    def test_unsupported_plot(self):
        self.plot(extra="G02X0Y0I100J100D01*")
        self.assertIn("unsupported", self.run_case(2)["hold"][0])

    def test_manual_finding_survives_missing_plot_support(self):
        self.plot(extra="G02X0Y0I100J100D01*")
        self.r["ground_faults"] = [dict(gate="13a", net="PGND", layer="B", xy_mm=[4,6],
                                        reason="observed void", evidence="map.txt")]
        self.assertEqual(self.run_case(1)["effective_gates"], {"10": "HOLD", "13": "FAIL"})

    def test_two_isolated_outputs(self):
        self.p["ground"]["domains"]["SGND"]["zone"] = [16, 0, 23, 10]
        self.p["ground"]["domains"]["G2"] = dict(side="secondary", zone=[24,0,30,10],
                                                anchor="C3.2", xy=[27,5], min_neck_mm=.2)
        self.p["ground"]["exclude"].append(dict(layer="*", kind="keepout", basis="structure", area=[23,0,24,10],
                                                reason="gap", evidence="map.txt"))
        data = self.run_case(1)
        self.assertTrue(any("G2" in s for s in data["fail"]))
        self.assertTrue(any("SGND" in s for s in data["fail"]))

    def test_other_layer_still_checked_on_unsupported_command(self):
        self.plot(top=(S,), extra="G02X0Y0I100J100D01*")
        data = self.run_case(1)
        self.assertTrue(any("13a T" in s for s in data["fail"]))
        self.assertTrue(any("unsupported" in s for s in data["hold"]))

    def test_guide_examples(self):
        guide = Path(__file__).with_name("隔离反激设计指南.md").read_text(encoding="utf-8")
        section = guide.split('<a id="ground-data">')[1].split("### 6.2")[0]
        plan, report = [json.loads(block)["ground"] for block in
                        re.findall(r"```json\n(.*?)\n```", section, re.S)]
        report["artwork_sha256"] = sha(self.d / "new.zip")
        self.p["ground"], self.r["ground"] = plan, report
        self.assertEqual(self.run_case(0)["effective_gates"], {"10": "PASS", "13": "PASS"})

    def test_wrong_mapping(self):
        self.r["ground"]["layers"]["B"][0][-1] += 1
        self.run_case(3)

    def test_stale_ground(self):
        self.r["ground"]["artwork_sha256"] = "a"*64
        self.run_case(3)

    def test_missing_source(self):
        del self.r["ground"]["source"]
        self.run_case(2)

    def test_incomplete_layer_plan(self):
        del self.p["ground"]["layers"]["B"]
        self.run_case(2)


if __name__ == "__main__":
    unittest.main()
