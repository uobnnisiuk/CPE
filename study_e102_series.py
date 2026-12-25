"""Read sealed public receipts after replay with each production version."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version


def audit_order(root, key, pin, mode, record, expected):
    with ZipFile(root/(mode+".zip")) as z:
        require(digest(z.read(key+"/input.json")) == pin, "order mismatch")
        prefix = key+"/runs/job/"
        manifest = z.read(prefix+"manifest.json")
        require(record["manifest"] == digest(manifest), "wrong run")

        def checked(name):
            raw = z.read(prefix+name)
            require(digest(raw) == decode(manifest)[name], "ledger drift")
            return raw

        objective = decode(checked("objective.json"))
        require(objective.pop("mode")==mode, "arm")
        calls = [e["details"] for line in checked("events.jsonl").splitlines()
                 if (e:=decode(line))["event"]=="Inference"]
        require(calls and calls[0]["state"]=="ok", "no initial call")
        history = [{k:v for k,v in c.items() if k!="elapsed_ns"} for c in calls]
        require(record["usage"]==decode(checked("summary.json")), "production cost")
        require(expected["delivered"]==bool(record["file"]), "dispatch")
        require(record["grades"]["first"]==record["grades"]["trial1"], "initial decision")
        return objective,version(history[0]),version(history)


def series(last="e102"):
    costs, outcomes = Counter(), Counter()
    prior = {o["sha256"] for i in range(75,100)
             for f in Path("examples").glob(f"e{i}*/manifest.json")
             for o in decode(read(f))["orders"]}
    rows, machines, repeats = [], set(), {}
    require(last in ("e102","e103"), "unsupported end")
    for n in range(100,int(last[1:])+1):
        era = f"e{n}"
        root = Path("records")/era
        source = Path("examples")/era
        plan = decode(read(source/"manifest.json"))
        grades = decode(read(root/"results.json"))
        curve = decode(read(root/"curve.json"))["arms"]
        compare = decode(read(root/"comparison.json"))
        for mode in plan["modes"]:
            require(digest(read(root/(mode+".zip"))) == grades["archives"][mode],"archive")
        for task in plan["orders"]:
            pin, key = task["sha256"], task["key"]
            require(digest(read(source/(key+".json"))) == pin, "manifest")
            fresh = pin not in prior
            prior.add(pin)
            pair, signature = {}, []
            for mode in plan["modes"]:
                g = grades["arms"][mode][key]
                d = compare["orders"][key][mode]
                config, first, all_calls = audit_order(root,key,pin,mode,g,d)
                machines.add(version(config["installation"]))
                signature.append((config, first, g["grades"]["first"]["product"]))
                repeats.setdefault((pin,mode), []).append(all_calls)
                trials = curve[mode][key]["trials"]
                hits = [t["step"] for t in trials if t["passed"]]
                require([g["grades"]["trial"+str(t["step"])]["passed"] for t in trials]
                        == [t["passed"] for t in trials], "acceptance")
                require(trials[-1]["selected_pass"]==d["current"],"selection")
                pair[mode] = dict(first=d["first"], qualified=hits, selected=trials[-1]["selected"],
                                  shipped=d["delivered"], calls=d["used"]["calls"],
                                  tokens=d["used"]["tokens"], context=d["used"]["context"])
                for field in ("calls","tools","input_tokens","output_tokens","intervention","wall_ns"):
                    costs[field] += d["resources"][field]
            a, b = pair.values()
            require(signature[0]==signature[1], "unequal settings or first generation")
            require(a["first"] is b["first"] and a["first"] is not None,"initial assessment")
            if fresh:
                outcomes.update(pairs=1, first=int(a["first"]), both=int(a["shipped"] and b["shipped"]),
                                neither=int(not (a["shipped"] or b["shipped"])),
                                control_only=int(a["shipped"] and not b["shipped"]),
                                proposal_only=int(b["shipped"] and not a["shipped"]))
            rows.append(dict(era=era, order=key, input=pin, fresh_since_e75=fresh, arms=pair))
    require(len(machines)==1, "changed model or settings")
    replicated = [dict(input=k,arm=m,records=len(h),identical_inference=len(set(h))==1)
                  for (k,m),h in repeats.items() if len(h)>1]
    return dict(installation=machines.pop(), fresh_pairs=outcomes,
                repeated=replicated, all_runs=costs, pairs=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(series(*sys.argv[1:])))
