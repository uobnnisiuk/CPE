"""Known, blind specification synthesis. Validate independently of the products."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import experience, lab_worker, reference
from cross_e108 import trial


def collect(folder, archive=None):
    return paired(read(Path("examples/e220/q1.json")),0,(("base",71),("base",83),("large",71)),
                  folder,archive)


def paired(raw, index, blocks, folder, archive=None, *, direct=False):
    o = decode(raw)
    a = o["api"][index]
    question = reference.question(o, a["name"],direct=direct)
    if archive is not None:
        require(type(archive) is dict and len(archive)==2*len(blocks),"incomplete comparison")
    results = {}
    for size, seed in blocks:
        for arm in ("AB" if seed==71 else "BA"):
            label = size+str(seed)+arm
            path = folder/label
            old = None
            if archive is not None or path.exists():
                old = archive[label] if archive is not None else decode(read(path))
                require(type(old) is dict and type(old.get("call")) is dict,"missing recording")
            advice = (experience.rechecked(o) if direct else experience.verification(o)) if arm=="B" else None
            msg = experience.advise(advice,question)
            start = cpu()
            # A standalone oracle does not implement the whole product.
            call = trial(raw,label,(msg,seed),old["call"] if old is not None else None,arm=size+"unit",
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
    require(archive is None or encode(results)==encode(archive),"diagnostic drift")
    return results


if __name__=="__main__":
    mode, path = sys.argv[1:]
    dest = Path(path)
    if mode=="run":
        dest.mkdir(exist_ok=True)
        save_new(dest/"sessions.json",encode(collect(dest)))
    else:
        require(mode=="check","mode")
        archive = decode(read(dest))
        require(type(archive) is dict,"invalid archive")
        sys.stdout.buffer.write(encode(collect(dest.parent,archive)))
