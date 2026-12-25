"""Read only the research records. Run the per-tag verification first."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import encode, decode, digest, require, version


def analyze(last=95):
    require(last in (95,96),"unknown series")
    seen = {}
    serial = []
    costs = Counter()
    repeats = {}
    for epoch in range(92,last+1):
        base = Path("records",f"e{epoch}")
        comparison = decode((base/"comparison.json").read_bytes())
        result = decode((base/"results.json").read_bytes())
        for key,arms in comparison["orders"].items():
            previous,prior,previous_experiment = None,[],None
            earlier_delivery = False
            for mode,x in arms.items():
                archive = base/(mode+".zip")
                require(digest(archive.read_bytes())==result["archives"][mode],"archive")
                with ZipFile(archive) as z:
                    raw = z.read(key+"/input.json")
                    kind = decode(raw)["kind"]
                    pin = result["criteria"][key+(".exam.json" if kind=="library" else ".exam.md")]
                    origin = seen.setdefault(digest(raw),(epoch,pin))
                    require(origin[1]==pin,"exam changed on repeated order")
                    require(x["limits"]==next(iter(arms.values()))["limits"],"budget mismatch")
                    work = decode(z.read(key+"/runs/job/g3.json"))["material"]
                    events = list(map(decode,z.read(key+"/runs/job/events.jsonl").splitlines()))
                    experiments = [e["details"] for e in events if e["event"]=="Tool" and
                                   e["details"]["device"]=="prototype/1"]
                    tested = [{k:t[k] for k in ("inputs","device","result")} for t in experiments]
                    require(len(tested)<=1,"unexpected repeated experiment")
                    calls = [version({k:e["details"].get(k) for k in
                                     ("node","seed","device","message","maximum","response")})
                             for e in events if e["event"]=="Inference"]
                    first = repeats.setdefault((digest(raw),mode),calls)
                grades = result["arms"][mode][key]["grades"]
                steps = (work or {}).get("attempts",[])
                chosen = steps[-1]["selected"] if steps else None
                verdicts = [grades["trial"+str(i+1)]["passed"] for i in range(len(steps))]
                if chosen:
                    require(verdicts[chosen-1]==x["current"],"wrong selected trial")
                rec = dict(epoch=epoch,order=key,first_use=origin[0],mode=mode,
                           repeated_control_equal=(first==calls if epoch!=origin[0] and
                                                   mode in ("common","recount") else None),
                           compared_to=previous,common_prefix=None,passed=verdicts,selected=chosen,delivered=x["delivered"])
                if prior:
                    rec["common_prefix"] = next((i for i,(a,b) in enumerate(zip(calls,prior)) if a!=b),
                                                 min(len(calls),len(prior)))
                experiment = None
                if tested:
                    challenge = next(i for i,e in enumerate(events) if e["event"]=="Tool" and
                                     e["details"]["device"]=="prototype/1")
                    prefix = sum(e["event"]=="Inference" for e in events[:challenge])
                    require(prefix and tested[0]["result"]["contract"]==version(decode(raw)),
                            "wrong experiment contract")
                    experiment = version([calls[:prefix],tested])
                    rec.update(experiment=experiment,status=tested[0]["result"]["status"],
                               measured_runs=tested[0]["result"]["runs"],
                               matches_prior_experiment=previous_experiment==experiment if previous else None)
                rec["lost_after_other_delivery"] = earlier_delivery and not x["delivered"]
                earlier_delivery |= x["delivered"]
                previous,prior,previous_experiment = mode,calls,experiment
                for k in ("calls","tools","input_tokens","output_tokens","intervention","wall_ns",
                          "production_ns","verification_ns","exam_ns"):
                    rec[k] = x["resources"][k]
                    costs[k] += rec[k]
                serial.append(rec)
    return dict(unique_orders=len(seen),runs=len(serial),usage=costs,details=serial)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(analyze(int(sys.argv[1]) if len(sys.argv)>1 else 95)))
