"""Sealed research only. Repeat the original plain retest on the existing station."""
from pathlib import Path
import sys
import time
from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import runtime
from study_location263 import fingerprint
from study_omit266 import recount,score
from study_preservation229 import replay,receipts


def run(root):
    root.mkdir(mode=0o700)
    raw = read(Path("examples/e267/q2.json"))
    for b in "ab":
        p,mode = root/b,"baseunitfirst"+b
        t,u = time.monotonic_ns(),cpu()
        stats = runtime.produce(p,raw,mode)
        require(runtime.verify(p,raw,mode)==stats,"verification")
        meter = dict(elapsed_ns=time.monotonic_ns()-t,cpu_ns=cpu()-u)
        book = decode(read(p/"runs/job/g3.json"))["material"]
        calls = [e["details"] for e in map(decode,read(p/"runs/job/events.jsonl").splitlines())
                 if e["event"]=="Inference"]
        save_new(root/(b+".json"),encode(dict(meter=meter,material=version(book),calls=calls)))
    return {b:decode(read(root/(b+".json"))) for b in "ab"}


def measure(data,exam=None):
    raw = read(Path("examples/e267/q2.json"))
    records = Path("records/e267")
    result = {}
    if exam:
        from studio_evidence import snapshot
        tests = decode(snapshot(exam,decode(read(records/"results.json"))["criteria"])["q2.exam.json"])
    for b in "ab":
        o,prior,old = receipts(records,"baseretune"+b,"q2")
        mode = "baseunitfirst"+b
        require(o==decode(raw) and runtime.allocation(mode)==runtime.allocation("baseretune"+b),
                "different budget")
        fresh = data[b]["calls"]
        m,detail = replay(raw,mode,fresh)
        require(version(m)==data[b]["material"],"different result")
        n = next((i for i,(x,y) in enumerate(zip(old,fresh)) if fingerprint(x)!=fingerprint(y)),
                 min(len(old),len(fresh)))
        row = dict(matched=n,details=detail,product=recount(m))
        if b=="a":
            _,_,other = receipts(records,"basepairworka","q2")
            subset = old[:2]+other[2:3]
            second,match = replay(raw,mode,subset)
            require(n==2 and old[2]["message"]!=other[2]["message"] and
                    old[2]["message"]["start"]==other[2]["message"]["start"]
                    and old[2]["maximum"]==other[2]["maximum"]==900 and
                    old[2]["seed"]==other[2]["seed"]==73,"changed comparison")
            row["earlier"] = dict(details=match,product=recount(second),
                    same_calls=list(map(fingerprint,fresh))==list(map(fingerprint,subset)),
                    same_product=m["current"]==second["current"])
        if exam:
            row = dict(control=score(o,prior,tests),fresh=score(o,m,tests))
            if b=="a":
                row["earlier"] = score(o,second,tests)
        result[b] = row
    return result


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    p = Path(path)
    if action=="run":
        save_new(p/"plain.json",encode(run(p)))
    else:
        require(action in ("check","assess"),"action")
        sys.stdout.buffer.write(encode(measure(decode(read(p)),Path(args[0]) if args else None)))
