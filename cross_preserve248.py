"""A full, non-shipping rerun of the one prior success with changed instructions."""
from pathlib import Path
from time import monotonic_ns
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import runtime
from study_preservation229 import describe, receipts, replay
from study_routes240 import record

ROOT = Path("records/e234")
MODE = "basebriefingb"


def history(path):
    return [e["details"] for e in map(decode,read(path/"events.jsonl").splitlines())
            if e["event"]=="Inference"]


def probe(folder,previous=None):
    order,old,original = receipts(ROOT,"basereclaimb","q1")
    raw = read(Path("examples/e234/q1.json"))
    plan = record(ROOT,"q1","b","briefing",controls=("reclaim",))
    require(decode(raw)==order and plan["slot"]==2,"different baseline")
    if previous is None:
        room = folder/"actual"
        t,ticks = monotonic_ns(),cpu()
        stats = runtime.produce(room,raw,MODE)
        wall,cost = monotonic_ns()-t,cpu()-ticks
        require(runtime.verify(room,raw,MODE)==stats,"not reproducible")
        job = room/"runs/job"
        calls = history(job)
        original_book = decode(read(job/"g3.json"))["material"]
    else:
        require(isinstance(previous,dict) and previous.get("calls"),"no archive")
        calls = previous["calls"]
        wall,cost = previous["wall_ns"],previous["cpu_ns"]
    book,trace = replay(raw,MODE,calls)
    if previous is None:
        require(book==original_book and trace["status"]==stats["status"],"different production")
    match = [dict(slot=i+1,seed=c["seed"],message=c["message"]==o["message"],
                  text=c["response"]["text"]==o["response"]["text"])
             for i,(c,o) in enumerate(zip(calls,original))]
    require(calls[0]["seed"]==original[0]["seed"] and match[0]["message"],"changed first request")
    if match[0]["text"]:
        require(len(calls)>1 and version(calls[1]["message"])==plan["missing"],"unmatched local slot")
    result = dict(known=describe(old),initial_match=match[0]["text"],pairs=match,
                  terminal=describe(book),product=book["current"],trace=trace,calls=calls,
                  wall_ns=wall,cpu_ns=cost)
    require(previous is None or encode(result)==encode(previous),"preservation drift")
    return result,book


def assess(book,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    pins = decode(read(ROOT/"results.json"))["criteria"]
    cases = decode(snapshot(private/"e234"/"exam",pins)["q1.exam.json"])
    order = decode(read(Path("examples/e234/q1.json")))
    def score(body):
        observed = outcomes(order,body,cases)
        return len(observed) if observed is not None else None
    return dict(trials=[score(d["text"]) for d in book["attempts"]],kept=score(book["current"]))


if __name__=="__main__":
    action,p,*args = sys.argv[1:]
    path = Path(p)
    if action=="run":
        path.mkdir()
        data,_ = probe(path)
        save_new(path/"preserve.json",encode(data))
    else:
        prior = decode(read(path))
        require(action in ("check","assess") and isinstance(prior,dict),"invalid request")
        data,book = probe(path.parent,prior)
        sys.stdout.buffer.write(encode(data if action=="check" else assess(book,Path(args[0]))))
