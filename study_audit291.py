"""Post-seal analysis. Only actual deliveries can cause a historical batch audit."""
from collections import Counter, defaultdict
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import tables
from study_count289 import signature
from study_intake291 import logs, produce
from study_outcome import receipts
from study_review282 import summarize


def evidence():
    seen = defaultdict(set)
    totals = defaultdict(lambda: [0,0])
    for batch,run,_,draft,_ in logs():
        text = draft["text"]
        repeated = text in seen[run]
        seen[run].add(text)
        totals[batch][0] += int(repeated and draft["plan"]["route"]=="fresh")
        totals[batch][1] += len(text.split())
    return sorted(([k,*v] for k,v in totals.items()),key=lambda row:(-row[1],row[2],row[0]))


def inspect(batch):
    # Include the cost of the rewrite call, not all operations before the next draft.
    earlier = defaultdict(list)
    repeats = []
    n = 0
    for k,run,number,d,calls in logs():
        if k!=batch:
            continue
        n += 1
        history = earlier[run]
        text = d["text"]
        if d["repeat"] and d["plan"]["route"]=="fresh":
            call = calls[d["calls"]-1]
            require(call["node"]=="fresh" and d["base"] and d["base"]<number,"unknown production path")
            base = history[d["base"]-1]
            selected = (history+[text])[d["selected"]-1]
            repeats.append(dict(run=run, draft=number, text=version(text),
                                prior=history.index(text)+1, base=d["base"],
                                changed_from_base=text!=base,
                                changed_retained_text=selected!=base, call=signature(call),
                                input_tokens=call["response"]["input"], output_tokens=call["response"]["output"],
                                elapsed_ns=call["elapsed_ns"]))
        history.append(text)
    return dict(batch=batch, drafts=n, runs=len(earlier), returns=repeats)


def activity_scope():
    # The run-level route is part of G1. The name of a nested model call may differ.
    types = Counter()
    for _,_,_,draft,calls in logs():
        route = draft["plan"]["route"]
        node = calls[draft["calls"]-1]["node"]
        types[route,node] += 1
    return [[r,n,count] for (r,n),count in sorted(types.items())]


def study():
    reference = evidence()
    src = Path("examples/e291")
    request = decode(read(src/"q1.json"))["request"]
    expected = produce(request)
    setup, arms, releases, starts = {}, {}, {}, []
    for sub, mode, label in (("baseline","prior","prior"), ("baseline","measures","E288"),
                             ("","measures","E290")):
        root = Path("records/e291")/sub
        record = decode(read(root/"results.json"))
        require(encode(expected)==read(src/sub/"q1.json") and
                record["criteria"]==decode(read(src/"criteria.json")), "changed task")
        row = record["arms"][mode]["q1"]
        order, book, calls = receipts(root,mode,"q1")
        require(order==expected, "order")
        info = summarize(root,mode,"q1",row,setup)
        if mode=="measures":
            starts.append([signature(c) for c in calls[:2] if c["node"]=="program"])
        info["membership_calls"] = sum(c["node"]=="membership" for c in calls)
        if book:
            csv = decode(book["current"].encode())["table.csv"]
            rows = tables.parse(csv)
            table = [[str(v) for v in r] for r in reference]
            info.update(header=rows[0]==["batch","returns","words"],
                        values=sorted(rows[1:])==sorted(table), ordered=rows[1:]==table)
            if row["file"]:
                folder = root/"products"/mode/"q1/runs/dispatch"
                packet = read(folder/"packet.json")
                require(packet==book["current"].encode() and row["file"]=="packet.json"
                        and digest(packet)==row["grades"]["current"]["product"] and
                        read(folder/"table.csv")==csv.encode() and info["header"] and
                        info["ordered"], "unusable table")
                releases[label] = dict(packet=digest(packet), batch=int(rows[1][0]))
        arms[label] = info
    selected = {v["batch"] for v in releases.values()}
    require(len(selected)<=1,"conflicting releases")
    audit = inspect(next(iter(selected))) if selected else None
    if audit:
        require(len(audit["returns"])==reference[0][1], "missing audit evidence")
    return dict(conditions=setup["conditions"], reference=reference, arms=arms, scope=activity_scope(),
                initial_programs=[len(s) for s in starts],
                matching_programs=bool(starts[0] and starts[0]==starts[1]), releases=releases, audit=audit)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
