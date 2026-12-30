"""Assisted diagnosis only. Two time representations, no labels from an exam.

Find the first depth where a booking flag cleared only by a release can differ
from an absolute expiry deadline. Replay a solver witness against both generated
*checks*. This is not a translation proof for generated programs.
"""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import lab_worker, smt
from study_states221 import reports


def query(length):
    # At the beginning of minute t a deadline <= t is inactive.
    clauses = []
    def bind(name, expression):
        clauses.append(f"(declare-const {name} Int)")
        if expression:
            clauses.append(f"(assert (= {name} {expression}))")
        return name
    expires = ["0"]*3
    flags = ["0"]*3
    for t in range(length):
        x = bind(f"x{t}",None)
        clauses.append(f"(assert (and (>= {x} -3) (<= {x} 3)))")
        active = []
        for i in range(3):
            old = expires[i]
            new = f"(ite (> {old} {t}) (+ {old} 3) {t+3})"
            cap = f"(ite (> {new} {t+5}) {t+5} {new})"
            def update(before, after):
                return f"(ite (= {x} {i+1}) {after} (ite (= {x} {-i-1}) 0 {before}))"
            expires[i] = bind(f"d{t}_{i}",update(old,cap))
            flags[i] = bind(f"b{t}_{i}",update(flags[i],1))
            active.append(f"(ite (> {expires[i]} {t}) 1 0)")
        clauses.append(f"(assert ({'distinct' if t+1==length else '='} "
                       f"(+ {' '.join(active)}) (+ {' '.join(flags)})))")
    return "\n".join(clauses)


def analyze(sessions):
    checks = []
    for depth in range(1,5):
        source = query(depth)
        r = smt.run(source, "simple")
        require(r["status"]==("sat" if depth==4 else "unsat"),"expiry bound or solver changed")
        checks.append(dict(depth=depth,query=version(source),status=r["status"],calls=r["executions"]))
    xs = [r["model"][f"x{i}"] for i in range(depth)]
    name = "booked_counts"
    target = reports(xs)[0][name]
    installed = {}
    for label in ("base71A","base71B"):
        spec = sessions[label]["spec"]
        out = lab_worker.run({"model.py":spec},name,xs,trace=False)
        require(out["ok"] and out["value"][:-1]==target[:-1] and out["value"][-1]!=target[-1],
                "model counterexample not reproduced on the generated check")
        installed[label] = dict(spec=version(spec),result=out)
    return dict(strategy="simple",engine=r["engine"],queries=checks,xs=xs,required=target,checks=installed)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(analyze(decode(read(Path(sys.argv[1]))))))
