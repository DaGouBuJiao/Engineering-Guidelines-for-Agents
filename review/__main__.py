"""Offline, stage-specific guide reader and evidence ledger. Python 3.9+."""
import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path
from .footprints import compare, require

ROOT = Path(__file__).resolve().parents[1]
TOPO = dict(buck="同步降压", usb="USB快充协议与接口", tx="全桥谐振逆变", flyback="隔离反激")
PCB = ("placement", "layout", "fab", "assembly", "bench")


def digest(data):
    if not isinstance(data, bytes):
        data = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, obj):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def guides(plan):
    stage = plan["stage"]
    require(stage in (*PCB, "select", "schematic", "bom", "writing"), "unknown stage")
    if stage == "writing":
        yield "WR", "writing/README.md", None
        return
    yield "BOM", "bom/README.md", None if stage in ("bom", "assembly", "bench") else {1, 3, 5}
    if stage == "schematic" or stage in PCB:
        yield "SCH", "schematic/README.md", None if stage == "schematic" else {1, 3, 4, 5}
    if stage in PCB:
        topo = plan["topology"]
        require(isinstance(topo, list) and topo and
                (topo == ["other"] or set(topo) <= TOPO.keys()), "declare all topologies or other")
        require(plan["basis"].strip(), "explain topology coverage")
        require(plan["eda"] in ("easyeda", "other"), "unknown EDA")
        sections = set(range(11 if stage == "bench" else 10))
        if stage == "placement":
            sections.discard(6)
        yield "PCB", "pcb/common.md", sections
        for name in sorted(set(topo) - {"other"}):
            yield name.upper(), "pcb/" + TOPO[name] + "设计指南.md", sections


def catalog(plan):
    rules, pages = {}, []
    for prefix, file, sections in guides(plan):
        lines = (ROOT / file).read_text(encoding="utf-8").splitlines()
        page, heading, section, fence, seen = [], "", None, False, set()
        for n, line in enumerate(lines, 1):
            if not fence and line.startswith("## "):
                if page:
                    pages.append(page)
                    page = []
                heading = line
                match = re.match(r"## (\d+)\b", line)
                section = int(match[1]) if match else None
                seen.add(section)
            if line.startswith("```"):
                fence = not fence
            if sections and section is not None and section not in sections:
                continue
            if not line.strip() or line.startswith("<a id="):
                continue
            key = ""
            if not fence and not line.startswith(("#", "```", "|---", "[阶段]", "[选料]", "[按阶段选篇")):
                explicit = re.match(r"- (?:\[ \] )?\*\*([A-Z]+-[A-Z]+-\d{3})\*\*", line)
                key = explicit[1] if explicit else prefix + "-" + digest([heading, line])[:12]
                require(key not in rules, f"duplicate {key} at {file}:{n}")
                rules[key] = [file, heading, line]
            row = f"{file}:{n} {key} {line}"
            if page and sum(map(len, page)) + len(row) > 1900:
                pages.append(page)
                page = [heading]
            page.append(row)
        require(not fence and (not sections or sections <= seen), f"missing sections in {file}")
        if page:
            pages.append(page)
    critical = {"WR-CHK": 7} if plan["stage"] == "writing" else {"BOM-SEL": 5}
    if plan["stage"] in PCB:
        critical.update({"PCB-FP": 5, "PCB-RC": 1})
        if plan["stage"] != "placement":
            critical["PCB-CU"] = 2
    if plan["stage"] == "schematic":
        critical["SCH-CHK"] = 6
    if plan["stage"] in ("bom", "assembly", "bench"):
        critical["BOM-CHK"] = 4
    for group, count in critical.items():
        for i in range(1, count + 1):
            required = f"{group}-{i:03}"
            require(required in rules, "missing required rule " + required)
    require(rules, "no rules")
    return rules, pages


def fingerprint(base, name):
    require(isinstance(name, str) and name.strip(), "missing file name")
    path = base / name
    require(path.is_file() and path.stat().st_size, f"empty or missing {name}")
    return digest(path.read_bytes())


def snapshot(base, plan):
    files = plan["files"]
    require(isinstance(files, list) and files, "declare stage inputs and final files")
    if plan["stage"] == "schematic":
        require(any(str(n).lower().endswith(".pdf") for n in files), "missing final schematic PDF")
    items = {name: fingerprint(base, name) for name in files}
    if plan["stage"] in PCB and plan["eda"] == "other":
        require(plan["edaReason"].strip(), "explain EDA choice")
        items[plan["padReport"]] = fingerprint(base, plan["padReport"])
    if plan["stage"] in PCB and plan["eda"] == "easyeda":
        for k in ("project", "parts"):
            items[plan[k]] = fingerprint(base, plan[k])
        folder = base / plan["library"]
        for ref, waiver in plan.get("exceptions", {}).items():
            require(ref and all(waiver[k].strip() for k in ("reason", "reviewer", "drawing", "search", "comparison")),
                    f"incomplete exception {ref}")
            for name in ("drawing", "search", "comparison"):
                items[waiver[name]] = fingerprint(base, waiver[name])
        require(folder.is_dir(), "missing library folder")
        for p in sorted(folder.glob("C*.json")):
            items[p.name + "@library"] = fingerprint(folder, p.name)
    return items


def run(args):
    path = Path(args.plan).resolve()
    base = path.parent
    plan = load(path)
    rules, pages = catalog(plan)
    book = path.with_suffix(".review.json")
    version = digest([plan, pages, Path(__file__).read_bytes().hex(),
                      (ROOT / "review/footprints.py").read_bytes().hex()])
    if args.action == "init":
        require(not book.exists(), "keep prior review, use a new plan name")
        save(book, dict(version=version, read={}, records={}))
        print(book, len(pages), "pages", len(rules), "items")
        return 0
    state = load(book)
    require(state["version"] == version, "guide, tool or scope changed; start new review")
    read = state["read"]
    for i, page in enumerate(pages, 1):
        token = digest([version, i, page])[:16]
        if read.get(str(i), {}).get("token") == token and read[str(i)].get("impact", "").strip():
            continue
        if args.action == "next":
            print(f"{i}/{len(pages)}", *page, "END " + token, sep="\n")
            return 0
        if args.action == "ack":
            require(args.token == token and args.impact.strip(), "wrong page or missing impact")
            read[str(i)] = dict(token=token, impact=args.impact, source=page[0].split()[0])
            save(book, state)
            return 0
        if args.action != "list":
            raise ValueError(f"unread page {i}/{len(pages)}")
        break
    if args.action == "list":
        for key, (file, heading, line) in rules.items():
            print(key, file, heading, line)
        return 0
    if args.action == "next":
        print("Reading complete. Evidence still required.")
        return 0
    require(args.action != "ack", "no pending pages")
    files = snapshot(base, plan)
    baseline = digest([version, files])
    if args.action == "footprints":
        require(plan["stage"] in PCB and plan["eda"] == "easyeda", "expected EasyEDA PCB")
        diff = compare(*(base / plan[k] for k in ("project", "parts", "library")))
        print(json.dumps(diff, ensure_ascii=False, indent=2))
        return 1 if diff else 0
    records = state["records"]
    if args.action == "template":
        print(json.dumps([dict(id=k, item=v[2], status="HOLD", note="", evidence="",
                               baseline=baseline) for k, v in rules.items()],
                         ensure_ascii=False, indent=2))
        return 0
    if args.action in ("record", "import"):
        rows = [vars(args)] if args.action == "record" else load(Path(args.input))
        require(isinstance(rows, list) and rows, "empty record list")
        seen = set()
        for row in rows:
            if args.action == "import":
                require(row["baseline"] == baseline, "stale import")
            key = row["id"]
            require(key in rules and key not in seen and row["note"].strip(), "invalid or duplicate ID or missing finding")
            seen.add(key)
            status = row["status"]
            require(status in STATUSES, "invalid status")
            require(status != "DEFER" or row.get("until") in PCB, "specify later stage")
            records[key] = dict(status=status, note=row["note"], until=row.get("until"),
                                files=digest(files), evidence=row["evidence"],
                                sha=fingerprint(base, row["evidence"]))
        state["lastFiles"] = files
        save(book, state)
        return 0
    holds, fails = [], []
    proofs = {}
    file_hash = digest(files)
    for key in rules:
        row = records.get(key, {})
        status = row.get("status")
        if status == "FAIL":
            fails.append(key)
            continue
        if (status not in ("PASS", "NA", "EXCEPTION", "DEFER") or
                not row.get("note", "").strip() or row.get("files") != file_hash):
            holds.append(key)
            continue
        mandatory = ("PCB-FP-", "BOM-SEL-001", "BOM-SEL-003")
        if key.startswith(mandatory) and status != "PASS":
            holds.append(key)
        if status == "DEFER" and not (plan["stage"] in PCB and row.get("until") in PCB
                                       and PCB.index(row["until"]) > PCB.index(plan["stage"])):
            holds.append(key)
        try:
            name = row["evidence"]
            if name not in proofs:
                proofs[name] = fingerprint(base, name)
            if proofs[name] != row["sha"]:
                holds.append(key)
        except (ValueError, OSError, KeyError):
            holds.append(key)
    if plan["stage"] in PCB and plan["eda"] == "easyeda":
        diff = compare(*(base / plan[k] for k in ("project", "parts", "library")))
        for ref, reasons in diff.items():
            if "missing in PCB" in reasons or "missing in BOM" in reasons:
                fails.append(ref)
            elif ref not in plan.get("exceptions", {}):
                holds.append(f"{ref} {reasons}")
        for ref in plan.get("exceptions", {}):
            if ref not in diff:
                holds.append(f"{ref} stale exception")
            else:
                print("MANUAL", ref, diff[ref])
    for label, keys in (("FAIL", fails), ("HOLD", holds)):
        if keys:
            print(label, len(keys), *keys)
    if not fails and not holds:
        print("PASS", plan["stage"], len(rules), "records checked")
    return 2 if fails else int(bool(holds))


STATUSES = ("PASS", "FAIL", "HOLD", "NA", "EXCEPTION", "DEFER")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("plan")
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("init", "list", "next", "check", "footprints", "template"):
        sub.add_parser(action)
    ack = sub.add_parser("ack")
    ack.add_argument("token")
    ack.add_argument("impact")
    sub.add_parser("import").add_argument("input")
    record = sub.add_parser("record")
    record.add_argument("id")
    record.add_argument("status", choices=STATUSES)
    record.add_argument("note")
    record.add_argument("evidence")
    record.add_argument("--until", choices=PCB)
    try:
        return run(parser.parse_args())
    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError, zipfile.BadZipFile) as exc:
        print("HOLD", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
