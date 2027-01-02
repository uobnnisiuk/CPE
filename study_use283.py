"""Use shipped library bytes on real comparison data, through the ordinary isolated worker."""
from contextlib import redirect_stdout
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.linked_worker import sample
from study_feedback282 import observations
from study_invest283 import commission
from study_paths274 import MODES
from studio_evidence import check


def cases():
    log = {(o,r,s):d for o,r,s,d,_ in observations()}
    for o in sorted({o for o,r,s in log}):
        observed = [{r for r in MODES if log[o,r,s]} for s in (71,83)]
        yield o, [log[o,r,s] for r in MODES for s in (71,83)], [
            set.intersection(*observed), set().union(*(x for x in observed if len(x)==1))]


def measure(source, names, cases):
    facts = {}
    counts = [Counter(), Counter()]
    for i in range(0, len(cases), 8):
        batch = cases[i:i+8]
        answers = sample(source, dict(names=names, probes=[xs for _,xs,_ in batch]))
        if not answers or len(answers)!=len(batch):
            return dict(status="unobserved")
        for (order, xs, expected), row in zip(batch, answers, strict=True):
            data = []
            for j, name in enumerate(names):
                ids = [n for n, route in enumerate(MODES, 1) if route in expected[j]]
                if encode(row.get(name)) != encode(ids):
                    return dict(status="conflict", order=order, report=name)
                routes = [MODES[n-1] for n in row[name]]
                data.append(routes)
                counts[j].update(routes)
            facts[order] = data
    return dict(status="matched", orders=facts, totals=[{r:c[r] for r in MODES} for c in counts])


def verify():
    src, root = Path("examples/e283"), Path("records/e283")
    decision = commission()
    require(encode(decision) == read(src/"decision.json") and
            decision["modes"] == decode(read(src/"manifest.json"))["modes"], "different investment")
    with redirect_stdout(sys.stderr):
        check(src,root)
    arms = decode(read(root/"results.json"))["arms"]
    names = [a["name"] for a in decode(read(src/"q1.json"))["api"]]
    batch = list(cases())
    runs, use = {}, {}
    for arm in decision["modes"]:
        r = arms[arm]["q1"]
        key = None
        if r["file"]:
            blob = read(root/"products"/arm/"q1/runs/dispatch/library.py.txt")
            key = digest(blob)
            require(key == r["grades"]["current"]["product"], "wrong delivery")
            if key not in use:
                use[key] = measure(blob.decode(), names, batch)
        runs[arm] = dict(product=key, usage=r["usage"], elapsed_ns=r["elapsed_ns"],
                         exam_ns=r["exam_ns"], cpu_ns=r["cpu_ns"])
    return dict(runs=runs, order=MODES, reports=names, inputs=version([xs for _,xs,_ in batch]), use=use)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(verify()))
