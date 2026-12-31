"""Known diagnostic only. Each comparison forks a real recorded prefix once."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, construct, instruments, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts
from study_prefix223 import assemble


def opportunities(book):
    seen = set()
    for i,d in enumerate(book["attempts"][:-1],1):
        history = book["attempts"][:i]
        live = history[d["selected"]-1]
        choice = construct.next_subject(live,history,set())
        if choice and choice["reason"] not in seen:
            seen.add(choice["reason"])
            yield choice,live,history[choice["source"]-1],d["calls"]+1


def run(folder,existing=None,exam=None):
    if exam:
        from studio_evidence import snapshot
        from study_movement153 import outcomes
        criteria = decode(read(Path("records/e226/results.json")))["criteria"]
        cases = decode(snapshot(exam,criteria)["q1.exam.json"])
    report,grades = {},{}
    for block in "ab":
        mode = "baseunit"+block
        order,old,calls = receipts(Path("records/e224"),mode,"q1")
        restored = {}
        for style in ("redirect","evidence"):
            replay = assemble(order,"base"+style+block,
                              [dict(event="Inference",details=c) for c in calls])
            require(replay["product"]==version(old["current"]),"lost incumbent")
            restored[style] = replay
        order,book,calls = receipts(Path("records/e226"),mode,"q1")
        report[mode] = dict(preserved=restored,branches={})
        for choice,live,other,slot in opportunities(book):
            target = choice["target"]
            ordinary = calls[slot-1]
            original = book["attempts"][slot-1]
            require(ordinary["state"]=="ok" and ordinary["maximum"]==1600
                    and original["calls"]==slot and original["base"]==live["number"],"prefix")
            ordered = branching.files(live["text"],live["trace"]["calls"])
            require(ordered==live["units"],"layout")
            head = "def "+target+"(xs):\n"

            def build(reply):
                raw = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
                joined = workshop.combine(dict(live,units=ordered),target,content(raw,order))
                return content(joined,order)

            arms = ("redirect","evidence") if choice["reason"]=="complement" else ("redirect",)
            for style in arms:
                key = mode+"-"+choice["reason"]+"-"+style
                message = branching.instructions(order,plan=dict(route="local",target=target))
                shown,packet = "none",""
                if style=="evidence":
                    shown,packet = construct.excerpts(live,other,choice,message)
                message["text"] = (message["text"]+packet).replace("<|","< |")
                message["text"] += "\nOnly the function body remains to be completed. No other definitions."
                message["start"] = head
                if message==ordinary["message"]:
                    text = build(ordinary["response"]["text"])
                    require(original["text"]==text,"product mismatch")
                    call = dict(receipt=version(ordinary),product=text,public=instruments.incident(order,text))
                else:
                    path = folder/key
                    prev = existing[mode]["branches"][key]["call"] if existing is not None else None
                    if existing is not None:
                        require(type(prev) is dict and "events" in prev,"no diagnostic")
                    elif path.exists():
                        prev = decode(read(path))
                    call = trial(encode(order),key,(message,ordinary["seed"]),prev,
                                 arm="baseunit",maximum=1600,assemble=build,record_unusable=True)
                    if not prev:
                        save_new(path,encode(call))
                        print(key,slot,shown,call["input"],call["output"],flush=True)
                public = branching.trace(order,call["public"])
                result = dict(choice=choice,shown=shown,slot=slot,seed=ordinary["seed"],
                              active=live["number"],message=version(message),packet=version(packet),
                              ordinary=version(original["text"]),call=call,passed=public["passed"],
                              held=live["trace"]["passed"],prior=other["trace"]["passed"])
                report[mode]["branches"][key] = result
                if exam:
                    past = [outcomes(order,d["text"],cases) for d in book["attempts"][:slot]]
                    new = outcomes(order,call["product"],cases)
                    before = past[live["number"]-1]
                    donor = past[other["number"]-1]
                    scores = dict(held=len(before),prior=len(donor),ordinary=len(past[-1]),
                                  proposal=None if new is None else len(new))
                    if new is not None:
                        scores.update(gained=len(new-before),lost=len(before-new),
                                      shared_with_other=len((new-before)&donor),
                                      beyond_pair=len(new-before-donor),
                                      beyond_history=len(new-set().union(*past[:-1])))
                    grades[key] = scores
    require(existing is None or encode(existing)==encode(report),"diagnostic mismatch")
    return grades if exam else report


if __name__=="__main__":
    action,file,*args = sys.argv[1:]
    root = Path(file)
    if action=="run":
        root.mkdir(exist_ok=True)
        save_new(root/"known.json",encode(run(root)))
    else:
        require(action in ("check","assess"),"action")
        old = decode(read(root))
        require(type(old) is dict,"records")
        sys.stdout.buffer.write(encode(run(root.parent,old,Path(args[0]) if action=="assess" else None)))
