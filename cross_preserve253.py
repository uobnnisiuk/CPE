"""Re-run the only historical order/seed where E252 requested a missing call."""
from pathlib import Path
import sys
from time import monotonic_ns

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import runtime
from study_outcome import receipts
from study_preservation229 import describe,replay

ROOT = Path("records/e234")


def check(path, *, fresh=False, private=None):
    order,prior,events = receipts(ROOT,"basereclaimb","q1")
    raw = read(Path("examples/e234/q1.json"))
    require(decode(raw)==order, "source drift")
    if private:
        from studio_evidence import snapshot
        from study_movement153 import outcomes
        bank = snapshot(private/"e234"/"exam",decode(read(ROOT/"results.json"))["criteria"])
        cases = decode(bank["q1.exam.json"])
    rows = {}
    stored = {} if fresh else decode(read(path))
    for style in ("regroup","pairwork"):
        arm = "base"+style+"b"
        if fresh:
            room = path/arm
            start,ticks = monotonic_ns(),cpu()
            stats = runtime.produce(room,raw,arm)
            require(runtime.verify(room,raw,arm)==stats,"production mismatch")
            log = room/"runs/job"
            calls = [e["details"] for e in map(decode,read(log/"events.jsonl").splitlines())
                     if e["event"]=="Inference"]
            meter = dict(cpu_ns=cpu()-ticks,wall_ns=monotonic_ns()-start)
        else:
            calls = stored[style]["calls"]
            meter = stored[style]["meter"]
        book,trace = replay(raw,arm,calls)
        require(trace["omitted"]==0 and calls[0]["message"]==events[0]["message"] and
                calls[0]["seed"]==events[0]["seed"],"control conditions")
        if fresh:
            require(decode(read(log/"g3.json"))["material"]==book,"replay drift")
        rows[style] = dict(g1=version(order),calls=calls,meter=meter,trace=trace,
                           same_first=book["first"]==prior["first"],same_final=book["current"]==prior["current"],
                           revision=[r["value"] for r in book["trial_graph"]["nodes"].values()
                                     if r["kind"]=="regroup"],
                           terminal=describe(book),steps=[dict(slot=d["calls"],plan=d["plan"],
                           public=d["trace"]["passed"],selected=d["selected"]) for d in book["attempts"]])
        if not fresh:
            require(encode(rows[style])==encode(stored[style]),"altered run")
        if private:
            def count(text):
                hits = outcomes(order,text,cases)
                return len(hits) if hits is not None else None
            rows[style] = dict(steps=[count(d["text"]) for d in book["attempts"]],
                               final=count(book["current"]))
    require(fresh or rows.keys()==stored.keys(),"extra row")
    return encode(rows)


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    path = Path(path)
    if action=="run":
        path.mkdir(mode=0o700)
        save_new(path/"preserve.json",check(path,fresh=True))
    else:
        require(action in ("check","assess"),"action")
        sys.stdout.buffer.write(check(path,private=Path(args[0]) if action=="assess" else None))
