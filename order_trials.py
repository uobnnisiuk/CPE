"""Offline IMP measurements. Freeze trusted source revisions, never a path from a ledger."""
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

from bench_e12 import release
from cpe.plant import Plant, audit, decode, digest, encode, read, require, save_new, version
from recheck_e7 import unpack

BASE = {"objective.json", "events.jsonl", "decision.json", "instance.json", "summary.json"}
DELIVERED = BASE | {"g1.json", "g2.json", "g3.json", "gate.json", "evidence.json",
                    "permit.json", "delivery.zip"}


@dataclass(frozen=True)
class Case:
    key: str
    source: Path
    request: str
    revision: str
    unavailable: tuple = ()

    def stamp(self):
        return dict(key=self.key, revision=self.revision, request=version(self.request),
                    attachment=digest(read(self.source)), unavailable=list(self.unavailable))


def run(dest, cases, *, after_seal=None):
    """Run the entire schedule before any external grading. Store every disposition."""
    schedule = list(cases)
    dest.mkdir()
    with TemporaryDirectory() as tmp:
        lines = {r: release(Path(tmp), r) for r in sorted({c.revision for c in schedule})}
        store = Plant(dest)
        results = []
        for case in schedule:
            line = lines[case.revision]
            config = line.engine.Controls(offline=frozenset(case.unavailable))
            start = monotonic_ns()
            stat = line.submit(store, case.key, case.request, case.source, controls=config)
            wall = monotonic_ns()-start
            path = store.lookup(case.key)
            manifest = audit(path)
            results.append(dict(case.stamp(), wall_ns=wall, manifest=version(manifest)))
            print(case.key, stat["status"], stat["reason"], stat["calls"], round(wall/1e6, 2))
            if after_seal:
                after_seal(case, path)
        save_new(dest/"times.json", encode(results))


def inspect(line, path, src, request, wall):
    manifest = audit(path)
    stat = decode(read(path/"summary.json"))
    require(type(wall) is int and wall >= stat["elapsed_ns"] > 0, "timing")
    rows = [decode(b) for b in read(path/"events.jsonl").splitlines()]
    require(rows[0]["details"]["request"] == version(request)
            and rows[0]["details"]["attachment"] == digest(read(src)), "intake binding")
    delivered = stat["status"] == "Delivered"
    item = {k: stat[k] for k in ("status", "reason", "calls", "inferences", "attempts", "first_pass",
                                  "cpu_ms", "defects", "recoveries", "rework")}
    item.update(wall_ns=wall, package=manifest.get("delivery.zip"), manifest=version(manifest),
                qa_ns=sum(e["details"]["elapsed_ns"] for e in rows
                          if e["sender"] == "XRI" and e["to"] == "QA"))
    if delivered:
        require(manifest.keys() == DELIVERED, "delivery inventory")
        proof = line.verify(path, src, request)
        require(proof["status"] == "Verified" and proof["package"] == item["package"], "verification")
        graph = decode(read(path/"g2.json"))
        item.update(method=graph.get("selection", {}).get("selected", "base"),
                    nodes=len(graph["steps"])-1,
                    edges=sum(len(step["deps"]) for step in graph["steps"].values()))
    else:
        require(stat["status"] in ("Blocked", "Exhausted") and
                not manifest.keys() & {"permit.json", "delivery.zip", "gate.json"}, "failed delivery")
    return item


def review(root, cases, tmp):
    lines, results = {}, {}
    rows = decode(read(root/"times.json"))
    for case, row in zip(cases, rows, strict=True):
        require(row.keys() == case.stamp().keys() | {"wall_ns", "manifest"}
                and all(row[k] == v for k, v in case.stamp().items()), "order or version drift")
        if case.revision not in lines:
            lines[case.revision] = release(tmp, case.revision)
        path = root/"runs"/case.key
        require(case.key not in results, "duplicate run")
        item = inspect(lines[case.revision], path, case.source, case.request, row["wall_ns"])
        require(item["manifest"] == row["manifest"], "ledger drift")
        if item["status"] == "Delivered":
            inventory = decode(read(path/"g2.json"))["equipment"]
            require(sorted(d["id"] for d in inventory if not d["available"]) ==
                    sorted(case.unavailable), "equipment drift")
        results[case.key] = item
    require({p.name for p in (root/"runs").iterdir()} == results.keys(), "run inventory")
    return results, lines


def cost(rows, good):
    rows = list(rows)
    data = {key: sum(row[key] for row in rows)
            for key in ("calls", "inferences", "attempts", "wall_ns", "qa_ns",
                        "cpu_ms", "recoveries", "rework", "defects", "first_pass")}
    data["cpu_ms"] = round(data["cpu_ms"], 3)
    return dict(data, orders=len(rows), delivered=sum(r["status"] == "Delivered" for r in rows),
                good=good, good_per_hour=round(3.6e12*good/data["wall_ns"], 2))


def ledger_files(path):
    manifest = audit(path)
    require(manifest.keys() <= DELIVERED, "unknown artifact")
    return [path/k for k in sorted(manifest.keys() | {"manifest.json"})]


def archive(source, cases, extra=()):
    root = source/"final"
    files = [root/"times.json", *extra]
    for case in cases:
        files.extend(ledger_files(root/"runs"/case.key))
    buffer = BytesIO()
    with ZipFile(buffer, "w") as z:
        for path in files:
            require(path.resolve().is_relative_to(source.resolve()), "archive source")
            z.writestr(ZipInfo(path.relative_to(source).as_posix()), read(path), compress_type=ZIP_DEFLATED)
    return buffer.getvalue()


def preserve(dest, source, cases, evaluate, extra=()):
    blob = archive(source, cases, extra) if source else read(dest/"traces.zip")
    with TemporaryDirectory() as tmp:
        area = Path(tmp)
        unpack(BytesIO(blob), area/"ledger")
        data, products = evaluate(area/"ledger", area)
    summary = encode(dict(data, traces=digest(blob)))
    items = dest/"products"
    if source:
        items.mkdir(parents=True)
        save_new(dest/"traces.zip", blob)
        save_new(dest/"results.json", summary)
        for k, v in products.items():
            save_new(items/(k+".zip"), v)
    require(read(dest/"results.json") == summary and
            {p.stem: read(p) for p in items.glob("*.zip")} == products, "changed results or products")
    print("PASS", dest, "all runs, controls and products. Criteria met:", data["eligible"])
