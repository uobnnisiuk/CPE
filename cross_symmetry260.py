"""One G1-only question per start. Seal hypotheses before applying transformations."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import crosscheck,links
from cross_e108 import trial
from cross_scope258 import source
from study_outcome import receipts

CASES = [(251,"q2"),(255,"q2"),(257,"q1"),(259,"q1"),(259,"q2")]


def product(n,k,b):
    if n in (251,257):
        return source(n,k,b)
    return receipts(Path(f"records/e{n}"),"basepairwork"+b,k)[1]["current"]


def pilot(folder,fixed=None,*,pairs=False):
    rows = {}
    for n,k in CASES:
        raw = read(Path(f"examples/e{n}/{k}.json"))
        order = decode(raw)
        options = crosscheck.changes(order)
        msg = crosscheck.unchanged(order,options) if pairs else crosscheck.symmetry(order)
        for b,seed in zip("ab",(71,83)):
            label = f"e{n}"+k+b
            body = product(n,k,b)
            old = fixed[label] if fixed is not None else None
            ticks = cpu()
            item = trial(raw,label,(msg,seed),old and old["trial"],arm="baseunit",
                         maximum=260,assemble=lambda _:body)
            cost = old["cpu_ns"] if old else cpu()-ticks
            call, = [e["details"] for e in item["events"] if e["event"]=="Inference"]
            data = dict(message=version(msg),cpu_ns=cost,trial=item,
                        proposal=links.read_reply(call["response"]["text"],msg["schema"]["properties"]))
            rows[label] = data
            if not old:
                save_new(folder/label,encode(data))
                print(label,flush=True)
    require(fixed is None or encode(fixed)==encode(rows),"different transcript")
    return rows


if __name__=="__main__":
    action,name,variant = sys.argv[1:]
    require(variant in ("pilot","pairs"),"variant")
    pairs = variant=="pairs"
    path = Path(name)
    if action=="run":
        path.mkdir(mode=0o700)
        save_new(path/(variant+".json"),encode(pilot(path,pairs=pairs)))
    else:
        require(action=="check","action")
        sys.stdout.buffer.write(encode(pilot(path.parent,decode(read(path)),pairs=pairs)))
