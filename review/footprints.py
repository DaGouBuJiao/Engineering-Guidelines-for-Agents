"""Compare one EasyEDA Pro board against independently archived system footprints."""
import csv
import json
import re
import zipfile
from collections import Counter
from pathlib import Path


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def documents(text):
    doc = None
    for line in text.splitlines():
        if not line.strip():
            continue
        h, payload = line.split("||", 1)
        head = json.loads(h)
        data = json.loads(payload.removesuffix("|"))
        kind = head["type"]
        if kind == "DOCHEAD":
            if doc:
                yield doc
            doc = (data["docType"], data.get("uuid"), [])
        else:
            require(doc and data is not None, "unsupported document or deletion")
            doc[2].append((kind, head.get("id"), data))
    if doc:
        yield doc


def pads(records):
    result = Counter()
    for kind, _, body in records:
        if kind != "PAD":
            continue
        for key in ("num", "layerId", "centerX", "centerY", "defaultPad"):
            require(key in body, "missing PAD." + key)
        # Retain repeated numbers, empty mechanical numbers and all process fields.
        item = {k: v for k, v in body.items()
                if k not in ("zIndex", "locked", "partitionId", "groupId", "netName")}
        result[json.dumps(item, sort_keys=True, allow_nan=False)] += 1
    require(result, "no physical pads")
    return result


def board(path):
    with zipfile.ZipFile(path) as z:
        files = [f for f in z.namelist() if f.endswith(".epru")]
        require(len(files) == 1, "expected one .epru")
        docs = list(documents(z.read(files[0]).decode("utf-8-sig")))
    boards = [rows for kind, _, rows in docs if kind == "PCB"]
    require(len(boards) == 1, "expected one PCB")
    library, attrs, ids, refs = {}, {}, set(), {}
    for kind, uid, rows in docs:
        if kind == "FOOTPRINT":
            require(uid and uid not in library, "duplicate or blank footprint UUID")
            meta = [data for k, _, data in rows if k == "META"]
            require(len(meta) <= 1, "ambiguous footprint metadata")
            library[uid] = (meta[0].get("source") if meta else None, rows)
    for kind, uid, data in boards[0]:
        if kind == "COMPONENT":
            require(uid and uid not in ids, "invalid component ID")
            ids.add(uid)
        if kind == "ATTR" and data["key"] in ("Designator", "Footprint") and data["parentId"]:
            record = attrs.setdefault(data["parentId"], {})
            require(data["key"] not in record, "duplicate component attribute")
            record[data["key"]] = data["value"]
    require(ids and ids == attrs.keys(), "missing component or attributes")
    for uid in ids:
        ref = attrs[uid]["Designator"]
        fp = attrs[uid]["Footprint"]
        require(ref and ref not in refs and fp in library, f"{ref}: invalid ref or footprint")
        refs[ref] = library[fp]
    return refs


def compare(project, bom, folder):
    refs = board(project)
    expected = {}
    with Path(bom).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            ref = row["ref"]
            require(ref and ref not in expected, f"duplicate or blank ref {ref}")
            expected[ref] = row
    require(expected, "empty BOM")
    findings = {}
    for ref in sorted(set(refs) | set(expected)):
        if ref not in refs or ref not in expected:
            findings[ref] = ["missing in PCB" if ref not in refs else "missing in BOM"]
            continue
        row = expected[ref]
        code = row["code"]
        if not re.fullmatch(r"C[0-9]+", code or "") or not row["mpn"]:
            findings[ref] = ["missing code or MPN"]
            continue
        path = Path(folder) / (code + ".json")
        if not path.is_file():
            findings[ref] = ["missing library snapshot"]
            continue
        lib = json.loads(path.read_text(encoding="utf-8"))
        dev, fp = lib["device"], lib["fp"]
        props = dev["otherProperty"]
        source, actual = refs[ref]
        problems = []
        if (props.get("Supplier Part") != code or props.get("Manufacturer Part") != row["mpn"]
                or not fp["uuid"] or dev["footprintUuid"] != fp["uuid"]
                or fp["libraryUuid"] != "0819f05c4eef4c71ace90d822a990e87"):
            problems.append("library identity")
        if source != fp["uuid"] + "|" + fp["libraryUuid"]:
            problems.append("source")
        [(kind, uid, rows)] = [d for d in documents(lib["source"]) if d[0] == "FOOTPRINT"]
        require(kind == "FOOTPRINT" and uid == fp["uuid"], f"{ref}: wrong library document")
        a, b = pads(actual), pads(rows)
        if a != b:
            problems.append(f"PAD actual={sum(a.values())} library={sum(b.values())}")
        if problems:
            findings[ref] = problems
    return findings
