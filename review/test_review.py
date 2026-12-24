import csv
import io
import json
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from . import __main__ as app
from .footprints import compare


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.plan = self.base / "task.json"
        self.art = self.base / "final.pdf"
        self.art.write_bytes(b"version one")
        self.proof = self.base / "notes"
        self.proof.write_bytes(b"annotations")
        app.save(self.plan, dict(stage="writing", files=["final.pdf"]))

    def cmd(self, *args, code=0):
        out = io.StringIO()
        with patch("sys.argv", ["review", str(self.plan), *args]), redirect_stdout(out), redirect_stderr(out):
            self.assertEqual(app.main(), code, out.getvalue())
        return out.getvalue()

    def ready(self):
        self.cmd("init")
        for _ in range(100):
            page = self.cmd("next")
            if "END " not in page:
                return
            self.cmd("ack", page.split()[-1], "test impact")
        self.fail("pages not exhausted")

    def filled(self):
        self.ready()
        rows = json.loads(self.cmd("template"))
        for row in rows:
            row.update(status="PASS", note="test only", evidence="notes")
        app.save(self.base / "rows", rows)
        self.cmd("import", str(self.base / "rows"))
        self.cmd("check")
        return rows

    def test_skip(self):
        self.cmd("init")
        self.cmd("ack", "wrong", "test", code=1)
        self.cmd("check", code=1)
        self.cmd("init", code=1)

    def test_missing(self):
        self.ready()
        self.cmd("check", code=1)

    def test_stale(self):
        self.filled()
        self.art.write_bytes(b"changed")
        self.cmd("check", code=1)
        self.cmd("import", str(self.base / "rows"), code=1)

    def test_evidence(self):
        self.filled()
        self.proof.write_bytes(b"different")
        self.cmd("check", code=1)
        self.proof.unlink()
        self.cmd("check", code=1)

    def test_changed_plan(self):
        self.filled()
        app.save(self.plan, dict(stage="select", files=["final.pdf"]))
        self.cmd("check", code=1)

    def test_failure(self):
        key = self.filled()[0]["id"]
        self.cmd("record", key, "FAIL", "issue", "notes")
        self.cmd("check", code=2)

    def test_deleted_rule(self):
        self.filled()
        path = self.plan.with_suffix(".review.json")
        book = app.load(path)
        book["records"].popitem()
        app.save(path, book)
        self.cmd("check", code=1)

    def test_scope(self):
        plan = dict(eda="easyeda", topology=list(app.TOPO), basis="test")
        for stage in (*app.PCB, "select", "writing", "bom", "schematic"):
            rules, pages = app.catalog(dict(stage=stage, **plan))
            self.assertTrue(pages)
            if stage in app.PCB:
                self.assertTrue(all(f"PCB-FP-00{i}" in rules for i in range(1, 6)))
                self.assertIn("BOM-SEL-003", rules)
                self.assertEqual(any("## 10 " in r[1] for r in rules.values()), stage == "bench")
        with self.assertRaises(ValueError):
            app.catalog(dict(stage="layout", eda="easyeda", topology=[]))

    def fixture(self, change="", ref="J1"):
        def rec(k, **data):
            return json.dumps(dict(type=k, id="i")) + "||" + json.dumps(data) + "|\n"
        pad = dict(num="1", layerId=1, centerX=2, centerY=0, defaultPad=dict(width=5))
        fp = rec("DOCHEAD", docType="FOOTPRINT", uuid="fp")
        lib = "0819f05c4eef4c71ace90d822a990e87"
        app.save(self.base / "C123.json", dict(
            device=dict(footprintUuid="fp", otherProperty={"Supplier Part": "C123", "Manufacturer Part": "X"}),
            fp=dict(uuid="fp", libraryUuid=lib), source=fp + rec("PAD", **pad) * 2))
        design = fp + rec("META", source="" if change == "source" else "fp|" + lib)
        design += rec("PAD", **pad)
        if change != "lost":
            design += rec("PAD", **dict(pad, centerX=4 if change == "move" else 2))
        design += rec("DOCHEAD", docType="PCB") + rec("COMPONENT")
        design += rec("ATTR", key="Designator", value=ref, parentId="i")
        design += rec("ATTR", key="Footprint", value="fp", parentId="i")
        with zipfile.ZipFile(self.base / "board.epro2", "w") as z:
            z.writestr("board.epru", design)
        with (self.base / "parts.csv").open("w", newline="") as stream:
            csv.writer(stream).writerows([["ref", "code", "mpn"], ["J1", "C123", "X"]])
        return compare(self.base / "board.epro2", self.base / "parts.csv", self.base)

    def test_pads(self):
        self.assertEqual(self.fixture(), {})
        for change in ("lost", "move", "source"):
            self.assertIn("J1", self.fixture(change))
        self.assertEqual(set(self.fixture(ref="J2")), {"J1", "J2"})

    def test_gated(self):
        self.fixture("move")
        app.save(self.plan, dict(stage="fab", files=["board.epro2"], topology=["other"],
                                 basis="fixture", eda="easyeda", project="board.epro2",
                                 parts="parts.csv", library="."))
        self.ready()
        self.assertIn("J1", self.cmd("footprints", code=1))
        self.assertIn("J1", self.cmd("check", code=1))

    def test_manual_exception(self):
        self.fixture("source")
        waiver = dict(reason="test", reviewer="reviewer", drawing="final.pdf",
                      search="notes", comparison="parts.csv")
        app.save(self.plan, dict(stage="fab", files=["board.epro2"], topology=["other"],
                                 basis="fixture", eda="easyeda", project="board.epro2",
                                 parts="parts.csv", library=".", exceptions={"J1": waiver}))
        self.filled()
        self.assertIn("MANUAL J1", self.cmd("check"))
        self.cmd("record", "PCB-FP-001", "NA", "skip", "notes")
        self.cmd("check", code=1)
        self.proof.unlink()
        self.cmd("check", code=1)

    def test_guide_change(self):
        self.filled()
        folder = self.base / "writing"
        folder.mkdir()
        doc = folder / "README.md"
        source = (app.ROOT / "writing/README.md").read_text(encoding="utf-8")
        doc.write_text(source + "\nExtra check\n", encoding="utf-8")
        with patch.object(app, "ROOT", self.base):
            self.cmd("check", code=1)
            doc.write_text(source.replace("WR-CHK-001", "missing"), encoding="utf-8")
            self.assertIn("missing required rule", self.cmd("check", code=1))
