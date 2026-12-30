"""Known, blind specification synthesis. Validate independently of the products."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import experience, lab_worker, reference
from cross_e108 import trial


def collect(folder, archive=None):
    raw = read(Path("examples/e220/q1.json"))
    o = decode(raw)
    a = o["api"][0]
    question = reference.question(o, a["name"])
    results = {}
    for size, seed in (("base",71), ("base",83), ("large",71)):
        for arm in ("AB" if seed==71 else "BA"):
            label = size+str(seed)+arm
            path = folder/label
            old = archive[label] if archive else decode(read(path)) if path.exists() else None
            advice = experience.verification(o) if arm=="B" else None
            msg = experience.advise(advice,question)
            start = cpu()
            # A standalone oracle does not implement the whole product.
            call = trial(raw,label,(msg,seed),old and old["call"],arm=size+"unit",
                         maximum=900,assemble=lambda _: "")
            reply, = [e["details"]["response"]["text"] for e in call["events"] if e["event"]=="Inference"]
            spec = msg["start"]+reply
            checks = []
            for case in a["tests"]:
                outcome = lab_worker.run({"model.py":spec},a["name"],case["args"][0],trace=False)
                checks.append(dict(outcome=outcome, match=outcome["ok"] and
                                   encode(outcome["value"])==encode(case["expected"])))
            row = dict(call=call,spec=spec,checks=checks,order=version(o),advice=advice,
                       cpu_ns=old["cpu_ns"] if old else cpu()-start)
            if not old:
                save_new(path,encode(row))
                print(label,call["input"],call["output"],call["wall_ns"],
                      sum(x["match"] for x in checks),flush=True)
            results[label] = row
    require(archive is None or results==archive,"diagnostic drift")
    return results


if __name__=="__main__":
    mode, path = sys.argv[1:]
    dest = Path(path)
    if mode=="run":
        dest.mkdir(exist_ok=True)
        save_new(dest/"sessions.json",encode(collect(dest)))
    else:
        require(mode=="check","mode")
        sys.stdout.buffer.write(encode(collect(dest.parent,decode(read(dest)))))
