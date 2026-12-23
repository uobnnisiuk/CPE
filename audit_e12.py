"""Archive and audit the two pilot batches, four unseen orders and five paired cycles."""
import argparse
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

import bench_e12 as bench
import grade_e12 as exam
from cpe.plant import audit, decode, digest, encode, read, require, save_new, version


DEST = Path("records/e12")
PILOT = {"separate": "2ee577141d3661ec2486644a677a35e14c5401d6",
         "shared": "e874c9b2a726fd71b7809e3e48d18ee866e5b522"}
CASES = {
    "small": ("件数", "a0489d1b07f84bab9c58adf7d13343cfbc245cac813d8db606d2713c727a71c2"),
    "wide": ("件数、作者の種類数、頁の合計、頁の最大値、頁の最小値、頁の最大値の件数、単価の合計、単価の最大値",
             "7ce96e80405b704e010f0d4988c4d90e770bafc776a3eb87ab0446ea7b3e0c29"),
}


def inventory():
    """Exact public allowlist for these completed runs. No private source traversal."""
    common = {"manifest.json", "events.jsonl", "decision.json", "objective.json", "instance.json", "summary.json"}
    full = common | {"g1.json", "g2.json", "g3.json", "gate.json", "permit.json", "delivery.zip", "evidence.json"}
    names = {"final/times.json", "final/old/grade.json", "final/new/grade.json"}
    for batch in PILOT:
        names.add(batch + "/measure.json")
        for case in CASES:
            names.add(f"{batch}/{case}.csv")
            for i in range(3):
                names.update(f"{batch}/runs/{case}{i}/{file}" for file in full)
    for arm, name, _, _ in bench.instructions():
        place = bench.area(arm, name)
        names.update(f"final/{place}/runs/{name}/{file}" for file in (common if place == "old" else full))
    return names


def archive(root):
    with io.BytesIO() as target:
        with ZipFile(target, "w") as z:
            for name in sorted(inventory()):
                path = root/name
                require(not any(p.is_symlink() for p in path.parents), "linked source")
                z.writestr(ZipInfo(name), read(path), compress_type=ZIP_DEFLATED)
        return target.getvalue()


def unpack(blob, root):
    with ZipFile(io.BytesIO(blob)) as z:
        allowed = inventory()
        require(len(z.infolist()) == len(allowed) and set(z.namelist()) == allowed, "archive inventory")
        for entry in z.infolist():
            require(entry.orig_filename == entry.filename and entry.file_size <= 2_000_000, "archive member")
            dest = root/entry.filename
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as f:
                f.write(z.read(entry))


def refusal(line, source, query, path, events, summary):
    # The legacy worker did not recognize any of the four composite orders.
    try:
        line.resolve(query, line.unpack(read(source), source.name))
    except line.Halt as error:
        require(summary["reason"] == str(error), "different rejection")
    else:
        require(False, "order supported by the old line")
    require(summary["phase"] == "planning" and summary["status"] == "Blocked"
            and not summary["first_pass"] and summary["attempts"] == 0 and summary["calls"] == 1
            and decode(read(path/"instance.json")) == dict(g2=None, id=path.name, nodes={})
            and decode(read(path/"decision.json")) == dict(next="Hold", value=0, summary=version(summary)),
            "legacy disposition")
    require([e["event"] for e in events] == [
        "intake", "objective", "infer", "infer", "Start", "interlock", "escalate",
        "instance", "summary", "performance", "outcome", "decision", "Hold"]
        and events[5]["sender"] == "GOV" and events[5]["details"] == dict(phase="planning", reason=summary["reason"])
        and events[9]["details"] == dict(summary=version(summary), **summary), "legacy interlock")


def record(line, path, source, query, clock, *, blocked=False):
    manifest = audit(path)
    summary = decode(read(path/"summary.json"))
    events = [decode(row) for row in read(path/"events.jsonl").splitlines()]
    require(events[0]["details"] == dict(attachment=digest(read(source)), policy="auto",
                                        request=version(query)), "intake")
    if blocked:
        refusal(line, source, query, path, events, summary)
    else:
        check = line.verify(path, source, query)
        require(check["status"] == "Verified" and check["package"] == manifest["delivery.zip"], "replay")
    operations = [e for e in events if e["sender"] == "XRI"]
    qa_ns = sum(e["details"]["elapsed_ns"] for e in operations if e["to"] == "QA")
    used = sum(e["details"]["elapsed_ns"] for e in operations)
    require(summary["calls"] == len(operations) and summary["inferences"] ==
            sum(e["event"] == "infer" for e in operations) and
            all(type(e["details"]["elapsed_ns"]) is int and e["details"]["elapsed_ns"] >= 0 for e in operations)
            and type(clock["wall_ns"]) is int and 0 < used <= summary["elapsed_ns"] <= clock["wall_ns"]
            and summary["cpu_ms"] >= 0, "accounting")
    return dict(summary, wall_ns=clock["wall_ns"], replay_ns=clock.get("replay_ns"),
                equipment_ns=used, qa_ns=qa_ns, product=manifest.get("delivery.zip"))


def total(rows, good):
    rows = list(rows)
    costs = {k: sum(row[k] for row in rows) for k in (
        "wall_ns", "elapsed_ns", "equipment_ns", "qa_ns", "calls", "inferences", "attempts",
        "defects", "recoveries", "rework", "first_pass")}
    costs["cpu_ms"] = round(sum(row["cpu_ms"] for row in rows), 3)
    costs["replay_ns"] = (sum(row["replay_ns"] for row in rows)
                          if all(row["replay_ns"] is not None for row in rows) else None)
    return dict(costs, orders=len(rows), delivered=sum(r["status"] == "Delivered" for r in rows),
                good=good, good_per_hour=round(good * 3.6e12 / costs["wall_ns"], 4))


def pilot(root, work):
    results = {}
    for group, ref in PILOT.items():
        line, folder = bench.release(work, ref), root/group
        doc = decode(read(folder/"measure.json"))
        required = [case + str(i) for case in CASES for i in range(3)]
        require(doc["revision"] == ref and [r["name"] for r in doc["samples"]] == required, "pilot")
        runs = {}
        for sample in doc["samples"]:
            name = sample["name"]
            case = name[:-1]
            src = folder/(case+".csv")
            labels, stamp = CASES[case]
            require(digest(read(src)) == stamp, "pilot source")
            row = record(line, folder/"runs"/name, src, "棚別に" + labels + "を集計してください。", sample)
            stats = {k: v for k, v in row.items() if k not in ("qa_ns", "equipment_ns", "replay_ns")}
            require(sample == dict(stats, name=name, verified="Verified"), "pilot measurement")
            runs[name] = row
        results[group] = dict(revision=ref, runs=runs, total=total(runs.values(), len(runs)))
    for case in CASES:
        require(len({r["product"] for result in results.values()
                     for name, r in result["runs"].items() if name[:-1] == case}) == 1, "pilot product")
    return results


def join_old(runs, i):
    """Read the three independently released totals. The join is assessment only."""
    columns = []
    for j in range(len(bench.COLUMNS)):
        with ZipFile(runs/f"part{i}-{j}"/"delivery.zip") as z:
            table = list(csv.reader(io.StringIO(z.read("totals.csv").decode(), newline=""), strict=True))
        require(table[0] == ["路線", "total"] and all(len(row) == 2 for row in table), "split columns")
        columns.append(table[1:])
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["路線"] + [k + "の合計" for k in bench.COLUMNS])
    for rows in zip(*columns, strict=True):
        require(len({r[0] for r in rows}) == 1, "split keys")
        writer.writerow([rows[0][0]] + [r[1] for r in rows])
    return output.getvalue().encode()


def comparison(root, work):
    lines, grades = {}, {}
    for arm, ref in (("old", bench.OLD), ("new", bench.NEW)):
        lines[arm] = bench.release(work, ref)
        grades[arm] = exam.main(root/arm/"runs", work/(arm+".json"))
        require(encode(grades[arm]) == read(root/arm/"grade.json"), "independent grading")
    runs = {key: {} for key in ("old", "new", "repeat-old", "repeat-new")}
    for command, clock in zip(bench.instructions(), decode(read(root/"times.json")), strict=True):
        arm, name, query, src = command
        place = bench.area(arm, name)
        require((clock["area"], clock["name"]) == (place, name) and type(clock["replay_ns"]) is int
                and clock["replay_ns"] >= 0 and name not in runs[place], "timing sequence")
        path = root/place/"runs"/name
        runs[place][name] = record(lines[arm], path, bench.DATA/(src+".csv"), query, clock, blocked=place == "old")
    main, paired, products = {}, {}, {}
    for arm in grades:
        good = sum(g["accepted"] for g in grades[arm].values())
        main[arm] = dict(revision=bench.OLD if arm == "old" else bench.NEW, grades=grades[arm],
                         runs=runs[arm], total=total(runs[arm].values(), good))
        for name, g in grades[arm].items():
            if g["accepted"]:
                products[name+".zip"] = read(root/arm/"runs"/name/"delivery.zip")
    for i in range(5):
        merged = join_old(root/"repeat-old"/"runs", i)
        with ZipFile(root/"repeat-new"/"runs"/f"all{i}"/"delivery.zip") as z:
            require(merged == z.read("metrics.csv") and digest(merged) == exam.EXPECTED["transit"],
                    "combined reference")
        paired[str(i)] = dict(csv_sha256=digest(merged), old=total(
            (runs["repeat-old"][f"part{i}-{j}"] for j in range(3)), 1),
            new=total([runs["repeat-new"][f"all{i}"]], 1))
    repeat = dict(cycles=paired)
    for arm in grades:
        rows = runs["repeat-"+arm]
        repeat[arm] = dict(runs=rows, total=total(rows.values(), len(paired)))
    return main, repeat, products


def main(source=None):
    blob = archive(source) if source else read(DEST/"traces.zip")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        root = work/"ledger"
        unpack(blob, root)
        pilots = pilot(root, work)
        final, repeat, products = comparison(root/"final", work)
        result = encode(dict(traces=digest(blob), pilot=pilots, final=final, repeat=repeat))
    if source:
        (DEST/"products").mkdir(parents=True)
        save_new(DEST/"traces.zip", blob)
        save_new(DEST/"results.json", result)
        for name, data in products.items():
            save_new(DEST/"products"/name, data)
    require(read(DEST/"results.json") == result and set(products) == {p.name for p in (DEST/"products").iterdir()}
            and all(read(DEST/"products"/k) == v for k, v in products.items()), "archive drift")
    print("PASS E12: 12 pilot orders, 8 independently regraded orders, 5 matched cycles (20 orders)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path)
    main(parser.parse_args().pack)
