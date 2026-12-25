"""Adverse replay checks on copies of a completed studio campaign."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bench_playbook import cohort, extract
from challenge_studio import exercise, reject
from cpe.plant import audit, decode, digest, encode, read, require
from cpe.studio.runtime import verify


def tamper_work(root, orders, mode):
    """Try substituting the retained premise, editing plan, or active measurement in sealed copies."""
    outcomes = {}
    for key, raw in orders.items():
        room = root/key
        job = room/"runs/job"
        snapshot = read(job/"g3.json")
        book = (decode(snapshot)["material"] or {}).get("attempts",[])
        if len(book)<2:
            continue
        seal = audit(job)
        changed = {}
        for field in ("state","narrow","fragment","sequence","added","questions","omitted","dependency","original","hypothesis","measurement","reconsider","binding","synthesis","frames"):
            index = next((i for i,row in enumerate(book)
                          if field in row.get("development",{}).get("finding",{})),None)
            if index is None:
                continue
            record = decode(snapshot)
            del record["material"]["attempts"][index]["development"]["finding"][field]
            altered = encode(record)
            (job/"g3.json").write_bytes(altered)
            (job/"manifest.json").write_bytes(encode({**seal,"g3.json":digest(altered)}))
            audit(job)
            changed[field] = reject(lambda:verify(room,raw,mode),"studio ledger drift")
            (job/"g3.json").write_bytes(snapshot)
            (job/"manifest.json").write_bytes(encode(seal))
        verify(room,raw,mode)
        outcomes[key] = changed
    return outcomes


def tamper_library(root,orders,mode):
    """Check changed historical hypotheses and exposure even if the final bytes are untouched."""
    outcomes = {}
    for key,raw in orders.items():
        room = root/key
        job = room/"runs/job"
        snapshot = read(job/"g3.json")
        seal = audit(job)
        material = decode(snapshot)["material"]
        if not material:
            continue
        changes = {}
        for label in ("forecast","withdrawal","composition","revision","relations","stages","probes","work_scope"):
            record = decode(snapshot)
            data = record["material"]
            graph, book = data["trial_graph"],data["attempts"]
            if label=="forecast":
                ref = book[0]["premise"]
                if not ref:
                    continue
                graph["nodes"][ref]["value"]["rule"] += " changed"
            elif label=="withdrawal":
                if not graph["withdrawals"]:
                    continue
                graph["withdrawals"].clear()
            elif label in ("relations","stages","probes"):
                trace = next((r for r in book if label in r),None)
                if not trace:
                    continue
                del trace[label]
            elif label=="revision":
                if len(book)<2 or "revision" not in book[1]:
                    continue
                del book[1]["revision"]
            elif label=="composition":
                book[-1]["parts"].pop(next(iter(book[-1]["parts"])))
            else:
                book[-1]["made"].clear()
            altered = encode(record)
            (job/"g3.json").write_bytes(altered)
            (job/"manifest.json").write_bytes(encode({**seal,"g3.json":digest(altered)}))
            audit(job)
            changes[label] = reject(lambda:verify(room,raw,mode),"studio ledger drift")
            (job/"g3.json").write_bytes(snapshot)
            (job/"manifest.json").write_bytes(encode(seal))
        verify(room,raw,mode)
        outcomes[key] = changes
    return outcomes


def exercise_workspace(source, records):
    modes = decode(read(source/"manifest.json"))["modes"]
    _, orders = cohort(source, modes)
    outcomes = exercise(source, records)
    for mode in (m for m in modes if m in ("module","common","retire","reframe","relink","roomier","foothold","sustain","wide", "supervised", "recast", "informed", "adaptive", "prospective", "rebuild", "fluid", "transfer", "workshop", "desk", "query", "field", "lens", "split", "prior", "bridge", "revisit", "redirect", "stress", "mirror", "splice", "loom", "compose", "pattern", "pickup", "refit", "make", "rehearse", "capture", "resample", "accumulate", "isolate", "discover", "occlude", "longtrial", "exhibit", "spacious", "pieces", "weave", "recover","frontier","amend","outline","relate","deduce","recount","align","ladder")):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            extract(read(records/(mode+".zip")), root, orders)
            key = next((k for k in orders if decode(read(root/k/"runs/job/g3.json"))["material"]), None)
            if not key:
                outcomes[mode] = dict(skipped="no candidate")
                continue
            room = root/key
            job = room/"runs/job"

            def confirm():
                return verify(room, orders[key], mode)

            normal = confirm()
            seal = audit(job)
            changed = {}
            snapshot = read(job/"g3.json")
            if "attempts" in decode(snapshot)["material"]:
                for label in ("trial_choice", "trial_measurement"):
                    record = decode(snapshot)
                    book = record["material"]["attempts"]
                    if label == "trial_choice":
                        book[-1]["selected"] = 2 if book[-1]["selected"] == 1 else 1
                    else:
                        book[0]["screen"]["checked"] += 1
                    forged = encode(record)
                    (job/"g3.json").write_bytes(forged)
                    (job/"manifest.json").write_bytes(encode({**seal, "g3.json": digest(forged)}))
                    audit(job)
                    changed[label] = reject(confirm, "studio ledger drift")
                    (job/"g3.json").write_bytes(snapshot)
                    (job/"manifest.json").write_bytes(encode(seal))
            for name in ("g3.json", "objective.json", "events.jsonl"):
                file = job/name
                raw = read(file)
                if name == "events.jsonl":
                    events = list(map(decode, raw.splitlines()))
                    event = next(row for row in events if row["event"] == "Route")
                    event["details"]["budget"]["calls"] += 1
                    test = b"".join(json.dumps(r, ensure_ascii=False, sort_keys=True).encode()+b"\n"
                                    for r in events)
                else:
                    doc = decode(raw)
                    if name == "g3.json":
                        doc["material"]["workspace"]["shelf"]["n999"] = "unverified"
                    else:
                        doc["limits"]["tokens"] += 1
                    test = encode(doc)
                file.write_bytes(test)
                (job/"manifest.json").write_bytes(encode({**seal, name: digest(test)}))
                audit(job)
                changed[name] = reject(confirm, "studio ledger drift")
                file.write_bytes(raw)
                (job/"manifest.json").write_bytes(encode(seal))
            require(confirm() == normal, "changed after restore")
            outcomes[mode] = dict(order=key, resealed=changed, restored=True)
            if mode in ("frontier","amend","outline","relate","deduce","recount","align","ladder"):
                outcomes[mode]["development"] = tamper_work(root,orders,mode)
            if mode in ("common","retire","reframe","relink","roomier","foothold","sustain"):
                outcomes[mode]["library"] = tamper_library(root,orders,mode)
    return outcomes


if __name__ == "__main__":
    import sys
    era = sys.argv[1] if len(sys.argv) > 1 else "e50"
    require(era in ("e50", "e51", "e52", "e53", "e54", "e54x", "e55", "e55x", "e56", "e57", "e58", "e58x", "e59", "e60", "e61", "e61x", "e62", "e62x", "e63", "e64", "e65", "e66", "e67", "e67x", "e68", "e68x", "e69", "e69x", "e70", "e70x", "e71", "e71x", "e72", "e73", "e73x", "e73y", "e74", "e74x", "e75", "e76", "e77", "e78", "e78x", "e79", "e80", "e80x", "e81", "e82", "e83", "e84", "e85", "e86", "e86x", "e87", "e87x", "e88", "e88x", "e89", "e89x", "e90", "e91", "e92", "e93", "e94", "e95", "e96", "e97", "e98", "e99"), "cohort")
    print(json.dumps(exercise_workspace(Path("examples")/era, Path("records")/era), indent=2, sort_keys=True))
