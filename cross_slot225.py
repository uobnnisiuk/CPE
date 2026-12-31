"""Withdraw only the observation packet, never the original order or local contract."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, instruments, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts


def context(era,mode):
    root = Path("records")/era
    if era=="e225":
        from study_allocation225 import replay
        row = decode(read(root/"known.json"))[mode]
        calls = [e["details"] for e in row["events"] if e["event"]=="Inference"]
        return decode(read(Path("examples/e222/q1.json"))),replay(mode,row),calls
    require(era=="e226","comparison")
    return receipts(root,mode,"q1")


def run(era,folder,prior=None,exam=None):
    rows,grades = {},{}
    if exam:
        from studio_evidence import snapshot
        from study_movement153 import outcomes
        origin = "e222" if era=="e225" else era
        criteria = decode(read(Path("records")/origin/"results.json"))["criteria"]
        tests = decode(snapshot(exam,criteria)["q1.exam.json"])
    for b in "ab":
        mode = "baseallocate"+b
        order,book,calls = context(era,mode)
        if not book:
            continue
        slot = next((i for i,c in enumerate(calls,1) if c["node"]=="retry" and
                     "\nBoth the previous version and its proposed replacement failed " in
                     c["message"]["text"] and c["state"]=="ok"),None)
        if slot is None:
            continue
        call = calls[slot-1]
        d = next(t for t in book["attempts"] if t["calls"]==slot)
        base = book["attempts"][d["base"]-1]
        # JSON sorts mapping keys. Live workshop.combine uses the source order
        # from the parser, so recover that order before assembling either arm.
        units = branching.files(base["text"],base["trace"]["calls"])
        require(units==base["units"],"installed definitions drift")
        base = dict(base,units=units)
        name = d["plan"]["target"]
        msg = branching.instructions(order,plan=dict(route="local",target=name))
        msg["text"] = msg["text"].replace("<|","< |")
        head = msg["start"] = "def "+name+"(xs):\n"
        suffix = "\nOnly the function body remains to be completed. No other definitions."
        require(call["message"]["text"].startswith(msg["text"]+"\nBoth the previous version")
                and call["message"]["text"].endswith(suffix) and call["message"]["start"]==head
                and call["maximum"]==1600,"prompt drift")
        msg["text"] += suffix

        def build(reply):
            raw = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
            return content(workshop.combine(base,name,content(raw,order)),order)

        require(build(call["response"]["text"])==d["text"],"wrong product")
        path = folder/mode
        old = prior[mode] if prior is not None else decode(read(path)) if path.exists() else None
        if prior is not None:
            require(type(old) is dict and type(old["call"]) is dict,"missing comparison")
        reused = None
        if era=="e226":
            arm = "baseunit"+mode[-1]
            original,_,ordinary = receipts(Path("records/e226"),arm,"q1")
            require(order==original,"order drift")
            reused = next((c for c in ordinary if c["state"]=="ok" and c["seed"]==call["seed"]
                           and c["maximum"]==call["maximum"] and c["message"]==msg),None)
        if reused:
            # One response, different possible installed siblings. Reapply the
            # reply to this exact live base, never carry the control's grade.
            from cpe.plant import Halt
            try:
                product = build(reused["response"]["text"])
            except Halt as exc:
                if str(exc)!="unusable draft":
                    raise
                product = ""
            control = dict(arm=arm,receipt=version(reused),product=product,
                           public=instruments.incident(order,product))
        else:
            if old is not None:
                require("events" in old["call"],"missing independent response")
            control = trial(encode(order),mode,(msg,call["seed"]),old["call"] if old else None,
                            arm="baseunit",maximum=1600,assemble=build,record_unusable=True)
        row = dict(call=control,slot=slot,seed=call["seed"],active=base["number"],target=name,
                   observed=version(d["text"]),same=control["product"]==d["text"],
                   with_public=d["trace"]["passed"],without_public=branching.trace(order,control["public"])["passed"])
        rows[mode] = row
        if not old:
            save_new(path,encode(row))
            print(mode,slot,row["same"],flush=True)
        if exam:
            a,both = [outcomes(order,text,tests) for text in (control["product"],d["text"])]
            grades[mode] = dict(without=len(a) if a is not None else None,
                                observed=len(both) if both is not None else None,
                                delta=None if a is None or both is None else
                                dict(gained=len(both-a),lost=len(a-both)))
    require(prior is None or encode(prior)==encode(rows),"replay")
    return grades if exam else rows


if __name__=="__main__":
    action,era,file,*args = sys.argv[1:]
    path = Path(file)
    if action=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"withdraw.json",encode(run(era,path)))
    else:
        require(action in ("check","assess"),"action")
        prior = decode(read(path))
        require(type(prior) is dict,"records")
        data = run(era,path.parent,prior,Path(args[0]) if action=="assess" else None)
        sys.stdout.buffer.write(encode(data))
