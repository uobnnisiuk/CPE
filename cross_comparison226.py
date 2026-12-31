"""Post-seal only. Reuse the existing comparison at the first rejected local edit."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, construct, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e226")


def comparison(mode, folder, previous=None):
    order, book, calls = receipts(ROOT,mode,"q1")
    drafts = book["attempts"]
    earlier, current = next((a,b) for a,b in zip(drafts,drafts[1:])
                            if a["plan"]["target"]!="all" and a["selected"]!=a["number"]
                            and a["plan"]==b["plan"])
    base = drafts[earlier["base"]-1]
    require(current["base"]==earlier["selected"]==base["number"],"wrong base")
    units = branching.files(base["text"],base["trace"]["calls"])
    require(units==base["units"],"source drift")
    base = dict(base,units=units)
    slot = current["calls"]
    call = calls[slot-1]
    name = current["plan"]["target"]
    head = "def "+name+"(xs):\n"
    suffix = "\nOnly the function body remains to be completed. No other definitions."
    msg = dict(call["message"])
    require(call["node"]=="retry" and call["state"]=="ok" and msg["start"]==head
            and msg["text"].endswith(suffix) and call["maximum"]==1600,"local call")
    packet = construct.comparison_prompt(base,base,earlier)
    msg["text"] = msg["text"].removesuffix(suffix)+packet+suffix

    def build(reply):
        raw = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
        return content(workshop.combine(base,name,content(raw,order)),order)

    require(build(call["response"]["text"])==current["text"],"wrong product")
    output = folder/mode
    if previous is None and output.exists():
        previous = decode(read(output))
    result = trial(encode(order),mode,(msg,call["seed"]),previous["call"] if previous else None,
                   arm="baseunit",maximum=1600,assemble=build,record_unusable=True)
    view = branching.trace(order,result["public"])
    row = dict(slot=slot,base=base["number"],target=name,call=result,
               prior=version(earlier["text"]),ordinary=version(current["text"]),
               active_code="\nActive code:" in packet,patch="\nLast change" in packet,
               public=view["passed"],same=current["text"]==result["product"])
    if previous is None:
        save_new(output,encode(row))
    else:
        require(previous==row,"replay")
    return row


def assess(rows, exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    tests = decode(snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])["q1.exam.json"])
    scores = {}
    for mode,row in rows.items():
        order, book, _ = receipts(ROOT,mode,"q1")
        results = outcomes(order,row["call"]["product"],tests)
        scores[mode] = dict(passed=len(results) if results is not None else None)
        if results is not None:
            for key,i in (("held",row["base"]),("ordinary",row["slot"])):
                draft = book["attempts"][i-1]
                require(draft["calls"]==i,"unexpected non-inference draft")
                old = outcomes(order,draft["text"],tests)
                scores[mode][key] = dict(passed=len(old),gained=len(results-old),lost=len(old-results))
    return scores


if __name__=="__main__":
    action,file,*more = sys.argv[1:]
    path = Path(file)
    modes = ("baseunita","baseunitb")
    if action=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"comparison.json",encode({m:comparison(m,path) for m in modes}))
    else:
        require(action in ("check","assess"),"action")
        rows = decode(read(path))
        require(set(rows)==set(modes) and all(type(r.get("call")) is dict
                for r in rows.values()),"coverage")
        for mode in modes:
            comparison(mode,path,rows[mode])
        sys.stdout.buffer.write(encode(assess(rows,Path(more[0])) if action=="assess" else rows))
