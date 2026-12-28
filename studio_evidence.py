"""Keep blinded work, technical acceptance and final release in separate trust domains."""
import argparse
import re
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
import time

from bench_playbook import cohort, extract, pack, schedule
from bench_studio import PROTOCOL
from cpe.studio import packet
from cpe.studio.work import content
from cpe.plant import (Halt, Guard, Ledger, Plant, audit, decode, digest, encode, read, require,
                       save_new, version, sync_dir)
from cpe.studio.runtime import Sources, allocation, verify
from exam_studio import evaluate


def opinions(exam, *, close=False, display=None):
    """The trusted assessment operator closes a batch after both reviewers finish."""
    root = exam.parent
    seal = root/"reviews.sealed.json"
    packets = decode(read(root/"blind.json"))
    votes = [decode(read(root/("review-"+k+".json"))) for k in ("a", "b")]
    require(type(packets) is dict and all(type(v) is dict and v.keys() == packets.keys()
            for v in votes), "incomplete review")
    for batch in votes:
        for item in batch.values():
            require(type(item) is dict and item.keys() == {"accept", "reason"}
                    and type(item["accept"]) is bool and type(item["reason"]) is str
                    and item["reason"].strip(), "incomplete opinion")
    receipt = encode(dict(packets=version(packets), opinions=[version(v) for v in votes]))
    if close:
        require(not seal.exists() and not seal.is_symlink(), "review already sealed")
        save_new(seal, receipt)
        sync_dir(root)
    require(read(seal) == receipt, "unconfirmed review revision")
    if display is not None:
        display.update(packets)
    return votes


def minimum_cases(order):
    if order["kind"]=="design":
        return len(order["fields"])+1
    if order["kind"]=="library":
        return sum(len(a["tests"])+5 for a in order["api"])
    return len(order["examples"])+1


def criteria(source, orders):
    pins = decode(read(source/"criteria.json"))
    expected = {key+(".exam.json" if decode(raw)["kind"] in ("maintenance","library","design") else ".exam.md")
                for key, raw in orders.items()}
    require(type(pins) is dict and pins.keys() == expected and
            all(type(h) is str and re.fullmatch("[a-f0-9]{64}", h) for h in pins.values()),
            "exam coverage")
    return pins


def snapshot(exam, pins):
    files = {name: read(exam/name) for name in pins}
    require(all(digest(v) == pins[k] for k, v in files.items()), "unfixed exam")
    return files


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
            require(all(type(ticket[k]) is int for k in ("production_ns","verification_ns","cpu_ns","elapsed_ns","sequence"))
                    and ticket["production_ns"] <= allocation(mode)["seconds"]*10**9, "resource limit")
            require(elapsed == ticket["production_ns"]+ticket["verification_ns"] and
                    min(ticket["production_ns"], ticket["verification_ns"], cpu) > 0, "timer")
            require(len(raw) <= 32000, "oversize order")
            stats = verify(room, raw, mode)
            require(ticket["production_ns"] >= stats["inference_ns"] + stats["test_ns"], "resource accounting")
            require(encode(stats) == read(job/"summary.json"), "stats")
            data = decode(read(job/"g3.json"))["material"]
            # A failed later operation cannot erase an already observed first attempt.
            # Recover it for measurement only. It is never a substitute for "current".
            if not data and stats["status"] == "Blocked":
                for event in map(decode, read(job/"events.jsonl").splitlines()):
                    row = event["details"]
                    if event["event"] == "Inference" and row["node"] == "draft" and row["state"] == "ok":
                        try:
                            from cpe.studio.use import initial_text
                            unpack = initial_text if mode=="deliveronly" else content
                            data = dict(first=unpack(row["response"]["text"],decode(raw)))
                        except Halt:
                            pass
                        break
            sealed[mode, key] = (room, ticket, stats, data)
    return orders, archives


def product_name(raw):
    return {"writing":"article.txt", "argument":"argument.txt", "maintenance":"module.py.txt", "library":"library.py.txt",
            "investigation":"packet.json","design":"design.json"}[decode(raw)["kind"]]


def _deliverables(filename, candidate):
    files = {filename: candidate}
    if filename == "packet.json":
        require(packet.check(candidate.decode())["verdict"] == "Pass", "invalid packet")
        files.update({name: value.encode() for name, value in decode(candidate).items()})
    return files


def label(key, raw, product, pins):
    return version(dict(task=key, order=digest(raw), content=digest(product.encode()),
                        criteria=pins[key+".exam.md"]))


def candidates(data, mode=None):
    from cpe.studio.comparison import policy
    mode = policy(mode)
    """The grading side may examine earlier proposals but only current can ship."""
    if not data:
        return {}
    result = {k:data[k] for k in ("first","current") if k in data}
    if "attempts" in data:
        book = data["attempts"]
        require(type(book) is list and 1<=len(book)<=(allocation(mode)["tools"]-1 if mode in ("recombine","omittrial") else allocation(mode)["calls"] if mode in ("renewlong","comparelong","learnlong","planonly","observedpair","replan","rebasefacts","testinput") else 8 if mode in ("openlab","retrywhole","isolateunit","tracepair","comparetrial","assembleunits","reprobe","exemplify","keepunit","sharedrule","usecurrent","construct","toolroom","derive","atelier","synthesize","translate","effective","refine","groundcase","constructive","compactcase","progressive","reconstruct","shortcircuit","factor","sharedcase","pivot","relay","fullview","steer","graft","bound","reinvest","varylab","catalog","modeling","relational","carry","composefacts","recompose","purpose","respond","outcome","retaintext","sharedtext","redirectuse","audiencefirst","readback","deliveronly") else 5 if mode in ("whole","fork","crosscheck","anticipate","parallelview","module","common","retire","reframe","relink","roomier","foothold","sustain","spacious","pieces","weave","recover","frontier","amend","outline","relate") else 3), "trial count")
        selected = 1
        for i,item in enumerate(book,1):
            require(item["number"]==i and type(item["selected"]) is int
                    and item["selected"] in (selected, i), "trial order")
            selected = item["selected"]
            result["trial"+str(i)] = item["text"]
        require(data["first"]==book[0]["text"] and
                data["current"]==book[selected-1]["text"], "trial versions")
    return result


def blind(source, root, exam, destination):
    """Two independent opinion files can be collected after production. Deduplicate by content."""
    runs, cases = {}, {}
    orders, _ = campaigns(source, root, runs)
    pins = criteria(source, orders)
    files = snapshot(exam, pins)
    for (mode, key), (_, _, _, data) in runs.items():
        raw = orders[key]
        if not data or decode(raw)["kind"] in ("maintenance","library","design"):
            continue
        for product in candidates(data,mode).values():
            code = label(key, raw, product, pins)
            cases[code] = dict(input=decode(raw), product=product,
                               rubric=files[key+".exam.md"].decode())
    save_new(destination, encode(cases))
    print(len(cases), "unique review packets")


def decide(order, key, product, exam, pins, votes, raw, display):
    tests = decode(exam[key+".exam.json"]) if order["kind"] in ("maintenance","library","design") else None
    result = evaluate(order, product, tests)
    observations = []
    if order["kind"] not in ("maintenance","library","design"):
        identity = label(key, raw, product, pins)
        require(encode(display.get(identity)) == encode(dict(input=decode(raw), product=product,
                rubric=exam[key+".exam.md"].decode())), "reviewed content mismatch")
        for opinion in votes:
            verdict = opinion[identity]
            require(type(verdict["accept"]) is bool and type(verdict["reason"]) is str
                    and verdict["reason"].strip(), "invalid opinion")
            observations.append(verdict["accept"])
        success = result["verdict"] == "Review" and len(observations) == 2 and all(observations)
    else:
        success = result["verdict"] == "Pass"
    return dict(product=digest(product.encode()), technical=result, votes=observations, passed=success)


def release(room, source, raw, mode, key, proof, destination, exam):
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
        modes = decode(read(source/"manifest.json"))["modes"]
        _, orders = cohort(source, modes)
        require(mode in modes and orders[key] == raw == read(room/"input.json"), "wrong order")
        pins = criteria(source, orders)
        display = {}
        votes = opinions(exam, display=display)
        current = decide(decode(raw), key, candidate.decode(), snapshot(exam, pins), pins, votes, raw, display)
        attested = dict(**current, registry=version(pins), source=digest(raw), reviews=[version(v) for v in votes],
                        manifest=digest(read(job/"manifest.json")), mode=mode, key=key)
        require(current["passed"] is True and encode(proof) == encode(attested), "receipt mismatch")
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
            file = product_name(raw)
            for name, data in _deliverables(file, candidate).items():
                if name != "packet.json":
                    guard.db.send("data", "Dispatch", "Client", "Delivered", permit=permit,
                                  file=name, product=digest(data))
                save_new(guard.db.path/name, data)
            guard.db.seal()
            sync_dir(guard.db.path)
            seal = audit(guard.db.path)
            if file == "packet.json":
                require(seal[file] == digest(candidate), "changed packet")
                check_dispatch(guard.db.path, seal, file)
            guard.check()
            plant.check()
            (staging/"boundary").unlink()
            staging.rename(destination)
            sync_dir(destination.parent)
            return file


def grade(source, root, exam, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    require(not destination.exists() and not destination.is_symlink(), "destination in use")
    with TemporaryDirectory(dir=destination.parent, prefix=".staged-") as tmp:
        work = Path(tmp)/"report"
        report = _grade(source, root, exam, work)
        check(source, work, exam)
        for mode, rows in report["arms"].items():
            for key in rows:
                Plant(root/mode/key).check()
        require(report["reviews"] == [version(v) for v in opinions(exam)], "late review change")
        work.rename(destination)
        sync_dir(destination.parent)
        return report


def _grade(source, root, exam, destination):
    display = {}
    votes = opinions(exam, display=display)
    runs = {}
    orders, archives = campaigns(source, root, runs)
    pins = criteria(source, orders)
    files = snapshot(exam, pins)
    destination.mkdir(mode=0o700, parents=True)
    save_new(destination/"campaign.json", read(root/"campaign.json"))
    rows = {}
    for mode, blob in archives.items():
        save_new(destination/(mode+".zip"), blob)
    for (mode, key), (room, meter, stats, material) in runs.items():
        start = time.monotonic_ns()
        raw = orders[key]
        order = decode(raw)
        grades = {}
        graded = {}
        for k, product in candidates(material,mode).items():
            if product not in grades:
                grades[product] = decide(order, key, product, files, pins, votes, raw, display)
            graded[k] = grades[product]
        delivered = None
        if stats["status"] == "Review" and graded["current"]["passed"]:
            proof = dict(**graded["current"], registry=version(pins), source=digest(raw),
                         manifest=meter["manifest"], mode=mode, key=key)
            proof["reviews"] = [version(v) for v in votes]
            delivered = release(room, source, raw, mode, key, proof, destination/"products"/mode/key, exam)
        row = dict(manifest=meter["manifest"], elapsed_ns=meter["elapsed_ns"], cpu_ns=meter["cpu_ns"],
                   usage=stats, grades=graded, file=delivered, exam_ns=time.monotonic_ns()-start)
        rows.setdefault(mode, {})[key] = row
    report = dict(arms=rows, criteria=pins, reviews=[version(v) for v in votes],
                  archives={k: digest(v) for k, v in archives.items()})
    save_new(destination/"results.json", encode(report))
    return report


def check_dispatch(path, seal, filename):
    """Check the order of QA, authority and dispatch even if a manifest was resealed."""
    expected = []

    def add(channel, sender, to, event, **details):
        expected.append(dict(run="dispatch", seq=len(expected)+1, channel=channel, sender=sender,
                             to=to, event=event, details=details))

    def written(actor, kind):
        add("data", actor, "DB", kind, sha256=seal[kind+".json"])

    written("QA", "evidence")
    add("governance", "GOV", "QA", "authorized", action="independent acceptance")
    written("QA", "gate")
    add("governance", "GOV", "Release", "authorized", action="authorize")
    written("Release", "permit")
    written("L3", "summary")
    written("L4", "decision")
    delivered = {filename: seal[filename]}
    if filename == "packet.json":
        parts = _deliverables(filename, read(path/filename))
        delivered = {name: digest(data) for name, data in parts.items()}
        require(all(seal.get(name) == value for name, value in delivered.items()), "changed packet files")
    require(set(seal) == {*delivered, "events.jsonl", "gate.json", "permit.json",
                          "evidence.json", "summary.json", "decision.json"}, "dispatch files")
    for name, value in delivered.items():
        if name != "packet.json":
            add("data", "Dispatch", "Client", "Delivered", permit=seal["permit.json"],
                file=name, product=value)
    actual = [decode(line) for line in read(path/"events.jsonl").splitlines()]
    require(encode(actual) == encode(expected), "dispatch event mismatch")


def check(source, destination, exam=None):
    results = decode(read(destination/"results.json"))
    modes = decode(read(source/"manifest.json"))["modes"]
    pin, originals = cohort(source, modes)
    pins = criteria(source, originals)
    reviews = results["reviews"]
    require(type(reviews) is list and len(reviews) == 2 and all(
        type(h) is str and re.fullmatch("[a-f0-9]{64}", h) for h in reviews), "opinion identifiers")
    if exam:
        files = snapshot(exam, pins)
        display = {}
        votes = opinions(exam, display=display)
        require(results["reviews"] == [version(v) for v in votes], "review revision")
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
            items = candidates(material,mode)
            require(row["grades"].keys()==items.keys(), "attempts")
            decisions = {}
            for k, result in row["grades"].items():
                require(result["product"] == digest(items[k].encode()), "candidate")
                require(decisions.setdefault(items[k],result)==result, "inconsistent duplicate grade")
                if exam:
                    require(encode(result) == encode(decide(decode(raw), key, items[k], files, pins, votes, raw, display)),
                            "independent score")
                if decode(raw)["kind"] not in ("maintenance","library","design"):
                    tech = evaluate(decode(raw), items[k])
                    require(tech == result["technical"] and len(result["votes"]) == 2
                            and all(type(v) is bool for v in result["votes"]) and
                            result["passed"] is (tech["verdict"] == "Review" and result["votes"] == [True, True]),
                            "review decision")
                else:
                    technical = result["technical"]
                    require(type(technical["checked"]) is int and
                            (technical["verdict"] != "Pass" or (technical["errors"] == []
                             and technical["checked"] >= minimum_cases(decode(raw)))), "maintenance receipt")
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
                proof["reviews"] = reviews
                filename = product_name(raw)
                require(row["file"] == filename and read(out/"evidence.json") == encode(proof)
                        and read(out/"gate.json") == encode(dict(evidence=version(proof), product=proof["product"]))
                        and read(out/"permit.json") == encode(dict(gate=seal["gate.json"], product=proof["product"]))
                        and read(out/"summary.json") == encode(dict(accept=seal["gate.json"]))
                        and read(out/"decision.json") == encode(dict(summary=seal["summary.json"], permit=seal["permit.json"]))
                        and seal[filename] == proof["product"], "permit")
                check_dispatch(out, seal, filename)
    products = destination/"products"
    require(not products.is_symlink(), "invalid product root")
    allowed = set()
    for out in deliveries:
        allowed.update([out, out.parent, out.parents[1], out.parents[2], *out.iterdir()])
    require(allowed == set(products.rglob("*")) and all(not path.is_symlink() for path in allowed),
            "outside release")
    print("Verified", len(runs), "orders,", len(deliveries), "deliveries")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["blind","grade","check","seal"])
    parser.add_argument("source", type=Path)
    parser.add_argument("paths", nargs="*", type=Path)
    cli = parser.parse_args()
    if cli.command == "seal":
        require(not cli.paths, "seal requires exam directory only")
        opinions(cli.source, close=True)
    else:
        {"blind":blind,"grade":grade,"check":check}[cli.command](cli.source, *cli.paths)
