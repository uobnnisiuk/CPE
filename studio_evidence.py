"""Keep blinded work, technical acceptance and final release in separate trust domains."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
import time

from bench_playbook import cohort, extract, pack, schedule
from bench_studio import PROTOCOL
from cpe.plant import (Guard, Ledger, Plant, audit, decode, digest, encode, read, require,
                       save_new, version, sync_dir)
from cpe.studio.runtime import Sources, verify
from exam_studio import evaluate


def reviewers(source, exam):
    pins = decode(read(source/"criteria.json"))
    for name, sha in pins.items():
        require(Path(name).name == name and name.endswith((".exam.md", ".exam.json"))
                and digest(read(exam/name)) == sha, "unfixed exam")
    return pins


def campaigns(source, root, sealed):
    modes = decode(read(source/"manifest.json"))["modes"]
    pin, orders = cohort(source, modes)
    expected = dict(protocol=PROTOCOL, cohort=pin, modes=modes)
    require(decode(read(root/"campaign.json")) == expected, "not sealed")
    sequence = schedule(modes, orders)
    archives = {}
    for mode in modes:
        blob = pack(root/mode, orders)
        archives[mode] = blob
        for key, raw in orders.items():
            room = root/mode/key
            job = room/"runs/job"
            ticket = decode(read(root/mode/(key+".json")))
            require(ticket["manifest"] == digest(read(job/"manifest.json")) and
                    ticket["cohort"] == pin and ticket["attachment"] == digest(raw)
                    and ticket["mode"] == mode and ticket["key"] == key
                    and ticket["sequence"] == sequence[mode, key], "job binding")
            elapsed, cpu = ticket["elapsed_ns"], ticket["cpu_ns"]
            require(elapsed == ticket["production_ns"]+ticket["verification_ns"] and
                    min(ticket["production_ns"], ticket["verification_ns"], cpu) > 0, "timer")
            stats = verify(room, raw, mode)
            require(encode(stats) == read(job/"summary.json"), "stats")
            data = decode(read(job/"g3.json"))["material"]
            sealed[mode, key] = (room, ticket, stats, data)
    return orders, archives


def label(key, raw, product, pins):
    return version(dict(task=key, order=digest(raw), content=digest(product.encode()),
                        criteria=pins[key+".exam.md"]))


def blind(source, root, exam, destination):
    """Two independent opinion files can be collected after production. Deduplicate by content."""
    pins = reviewers(source, exam)
    runs, cases = {}, {}
    orders, _ = campaigns(source, root, runs)
    for (_, key), (_, _, _, data) in runs.items():
        raw = orders[key]
        if not data or decode(raw)["kind"] != "writing":
            continue
        for phase in ("first", "current"):
            product = data[phase]
            code = label(key, raw, product, pins)
            cases[code] = dict(input=decode(raw), product=product,
                               rubric=read(exam/(key+".exam.md")).decode())
    save_new(destination, encode(cases))
    print(len(cases), "unique review packets")


def decide(order, key, product, exam, pins, votes, raw):
    tests = decode(read(exam/(key+".exam.json"))) if order["kind"] == "maintenance" else None
    result = evaluate(order, product, tests)
    observations = []
    if order["kind"] == "writing":
        identity = label(key, raw, product, pins)
        for opinion in votes:
            verdict = opinion[identity]
            require(type(verdict["accept"]) is bool and type(verdict["reason"]) is str
                    and verdict["reason"].strip(), "invalid opinion")
            observations.append(verdict["accept"])
        success = result["verdict"] == "Review" and len(observations) == 2 and all(observations)
    else:
        success = result["verdict"] == "Pass"
    return dict(product=digest(product.encode()), technical=result, votes=observations, passed=success)


def release(room, source, raw, mode, proof, destination):
    """Trusted research adjudication only; the producer never sees the exam or this decision."""
    plant = Plant(room)
    with plant.lock("worker", False):
        require(verify(room, raw, mode)["status"] == "Review", "technical refusal")
        destination.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        require(not destination.exists() and not destination.is_symlink(), "duplicate publication")
        staging = Path(mkdtemp(prefix=".pending-", dir=destination.parent))
        guard = Guard(Ledger(Plant(staging), "dispatch"), Sources(room))
        job = room/"runs/job"
        check = audit(job)
        candidate = decode(read(job/"g3.json"))["material"]["current"].encode()
        require(proof["manifest"] == digest(read(job/"manifest.json"))
                and proof["product"] == digest(candidate) and proof["passed"] is True
                and proof["source"] == digest(raw) and raw == read(room/"input.json"), "receipt mismatch")
        evidence = guard.db.put("QA", "evidence", proof)
        with guard.commit("QA", "independent acceptance"):
            gate = guard.db.put("QA", "gate", dict(evidence=evidence, product=digest(candidate)))
        with guard.commit("Release", "authorize"):
            permit = guard.db.put("Release", "permit", dict(gate=gate, product=digest(candidate)))
        with plant.lock("boundary"):
            plant.check()
            require(check == audit(job), "changed job")
            summary = guard.db.put("L3", "summary", dict(accept=gate))
            guard.db.put("L4", "decision", dict(summary=summary, permit=permit))
            guard.check()
            guard.db.verify()
            file = "module.py.txt" if decode(raw)["kind"] == "maintenance" else "article.txt"
            guard.db.send("data", "Dispatch", "Client", "Delivered", permit=permit,
                          file=file, product=digest(candidate))
            save_new(guard.db.path/file, candidate)
            guard.db.seal()
            sync_dir(guard.db.path)
            audit(guard.db.path)
            guard.check()
            plant.check()
            staging.rename(destination)
            sync_dir(destination.parent)
            return file


def grade(source, root, exam, destination):
    pins = reviewers(source, exam)
    votes = [decode(read(exam.parent/("review-"+k+".json"))) for k in ("a", "b")]
    runs = {}
    orders, archives = campaigns(source, root, runs)
    destination.mkdir(mode=0o700, parents=True)
    save_new(destination/"campaign.json", read(root/"campaign.json"))
    rows = {}
    for mode, blob in archives.items():
        save_new(destination/(mode+".zip"), blob)
    for (mode, key), (room, meter, stats, material) in runs.items():
        start = time.monotonic_ns()
        raw = orders[key]
        order = decode(raw)
        graded = {k: decide(order, key, material[k], exam, pins, votes, raw)
                  for k in ("first", "current")} if material else {}
        delivered = None
        if stats["status"] == "Review" and graded["current"]["passed"]:
            proof = dict(**graded["current"], registry=version(pins), source=digest(raw),
                         manifest=meter["manifest"], mode=mode, key=key)
            delivered = release(room, source, raw, mode, proof, destination/"products"/mode/key)
        row = dict(manifest=meter["manifest"], elapsed_ns=meter["elapsed_ns"], cpu_ns=meter["cpu_ns"],
                   usage=stats, grades=graded, file=delivered, exam_ns=time.monotonic_ns()-start)
        rows.setdefault(mode, {})[key] = row
    report = dict(arms=rows, criteria=pins, reviews=[version(v) for v in votes],
                  archives={k: digest(v) for k, v in archives.items()})
    save_new(destination/"results.json", encode(report))
    return report


def check(source, destination, exam=None):
    results = decode(read(destination/"results.json"))
    pins = decode(read(source/"criteria.json"))
    if exam:
        reviewers(source, exam)
        votes = [decode(read(exam.parent/("review-"+k+".json"))) for k in ("a","b")]
        require(results["reviews"] == [version(v) for v in votes], "review revision")
    modes = decode(read(source/"manifest.json"))["modes"]
    pin, originals = cohort(source, modes)
    require(results["criteria"] == pins and set(modes) == results["archives"].keys() == results["arms"].keys(),
            "report versions")
    deliveries = set()
    with TemporaryDirectory() as temp:
        root = Path(temp)
        save_new(root/"campaign.json", read(destination/"campaign.json"))
        for mode in modes:
            blob = read(destination/(mode+".zip"))
            require(digest(blob) == results["archives"][mode], "archive")
            extract(blob, root/mode, originals)
        runs = {}
        orders, _ = campaigns(source, root, runs)
        for (mode, key), (room, meter, stats, material) in runs.items():
            row = results["arms"][mode][key]
            require(results["arms"][mode].keys() == orders.keys()
                    and all(row[k] == meter[k] for k in ("manifest", "elapsed_ns", "cpu_ns"))
                    and row["usage"] == stats and row["exam_ns"] > 0, "results")
            raw = orders[key]
            require(set(row["grades"]) == ({"first","current"} if material else set()), "attempts")
            for k, result in row["grades"].items():
                require(result["product"] == digest(material[k].encode()), "candidate")
                if exam:
                    require(encode(result) == encode(decide(decode(raw), key, material[k], exam, pins, votes, raw)),
                            "independent score")
                if decode(raw)["kind"] == "writing":
                    tech = evaluate(decode(raw), material[k])
                    require(tech == result["technical"] and len(result["votes"]) == 2 and
                            result["passed"] is (tech["verdict"] == "Review" and result["votes"] == [True, True]),
                            "review decision")
                else:
                    require(result["passed"] is (result["technical"]["verdict"] == "Pass")
                            and not result["votes"], "code decision")
            success = stats["status"] == "Review" and row["grades"]["current"]["passed"]
            require(success is bool(row["file"]), "dispatch")
            if success:
                out = destination/"products"/mode/key/"runs/dispatch"
                deliveries.add(out)
                seal = audit(out)
                proof = dict(**row["grades"]["current"], registry=version(pins), source=digest(raw),
                             manifest=meter["manifest"], mode=mode, key=key)
                filename = "module.py.txt" if decode(raw)["kind"] == "maintenance" else "article.txt"
                require(row["file"] == filename and set(seal) == {filename,"events.jsonl","gate.json",
                        "permit.json","evidence.json","summary.json","decision.json"} and read(out/"evidence.json") == encode(proof)
                        and read(out/"gate.json") == encode(dict(evidence=version(proof), product=proof["product"]))
                        and read(out/"permit.json") == encode(dict(gate=seal["gate.json"], product=proof["product"]))
                        and read(out/"summary.json") == encode(dict(accept=seal["gate.json"]))
                        and read(out/"decision.json") == encode(dict(summary=seal["summary.json"], permit=seal["permit.json"]))
                        and seal[filename] == proof["product"], "permit")
    require(deliveries == set((destination/"products").glob("*/*/runs/dispatch")), "outside release")
    print("Verified", len(runs), "orders,", len(deliveries), "deliveries")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["blind","grade","check"])
    parser.add_argument("source", type=Path)
    parser.add_argument("paths", nargs="+", type=Path)
    cli = parser.parse_args()
    {"blind":blind,"grade":grade,"check":check}[cli.command](cli.source, *cli.paths)
