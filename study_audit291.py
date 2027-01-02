"""Post-seal analysis. Only actual deliveries can cause a historical batch audit."""
from collections import Counter, defaultdict
from itertools import takewhile
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import desk, field, tables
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
    active = {}
    for _,run,n,draft,calls in logs():
        require(type(draft["calls"]) is int and 0 < draft["calls"] <= len(calls) and
                draft["base"] == active.get(run) and type(draft["selected"]) is int and
                draft["selected"] in (n,active.get(run)), "invalid attempt attribution")
        active[run] = draft["selected"]
        route = draft["plan"]["route"]
        node = calls[draft["calls"]-1]["node"]
        types[route,node] += 1
    return [[r,n,count] for (r,n),count in sorted(types.items())]


def observations(root, mode, reference):
    """Include failures before a book exists. Never complete a truncated judgement."""
    with ZipFile(root/(mode+".zip")) as archive:
        events = archive.read("q1/runs/job/events.jsonl").splitlines()
        order = decode(archive.read("q1/input.json"))
    steps = []
    for event in map(decode, events):
        d = event["details"]
        if event["event"]=="Tool" and d["device"].startswith("measure-"):
            result = d["result"]
            require(result["columns"]==["batch","returns","words"], "unknown columns")
            steps.append(dict(device=d["device"], status=result["status"],
                              rows=result["rows"], correct=result["rows"]==reference,
                              review=None))
        if event["event"]=="Inference" and d["node"]=="scrutinize":
            step = steps[-1]
            require(step["review"] is None and step["status"]=="sensitive", "wrong review")
            def reply(node, role, message, limit):
                require(role=="L3" and (node,message,limit)==(d["node"],d["message"],d["maximum"]),
                        "different review request")
                return d["response"]["text"]
            text = d["message"]["text"]
            code = text.split("A proposed table came from this program:\n",1)[1].split("\nActual output:\n",1)[0]
            decision = field.review(desk.briefing(order), dict(program=code,result=result), reply)
            step["review"] = dict(action=decision["action"], tokens=d["response"]["output"],
                                  limit=d["maximum"], receipt=signature(d))
    return steps


def review_history():
    """Count actual issued checks, including repeated commissions. No accuracy inference."""
    history = []
    for n in range(282,292):
        for path in sorted((Path("records")/f"e{n}").rglob("*.zip")):
            with ZipFile(path) as archive:
                for name in sorted(archive.namelist()):
                    if not name.endswith("/runs/job/events.jsonl"):
                        continue
                    for event in map(decode,archive.read(name).splitlines()):
                        d = event["details"]
                        if event["event"]!="Inference" or d["node"]!="scrutinize":
                            continue
                        # Replay only the unchanged response decoder, without issuing a request.
                        result = field.review("", dict(program="",result={}),
                                              lambda *args: d["response"]["text"])
                        history.append(dict(path=path.as_posix(),order=name.split("/")[0],
                                            call=d["call"],receipt=signature(d),
                                            output=d["response"]["output"], limit=d["maximum"],
                                            action=result["action"]))
    return history


def study():
    scope = activity_scope()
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
        info["observations"] = observations(root,mode,reference)
        if mode=="measures":
            starts.append([(c["node"],signature(c)) for c in calls])
        info["membership_calls"] = sum(c["node"]=="membership" for c in calls)
        if book:
            csv = decode(book["current"].encode())["table.csv"]
            rows = tables.parse(csv)
            table = [[str(v) for v in r] for r in reference]
            info.update(header=bool(rows) and rows[0]==["batch","returns","words"],
                        values=sorted(rows[1:])==sorted(table), ordered=rows[1:]==table)
            if row["file"]:
                folder = root/"products"/mode/"q1/runs/dispatch"
                packet = read(folder/"packet.json")
                require(packet==book["current"].encode() and row["file"]=="packet.json"
                        and digest(packet)==row["grades"]["current"]["product"] and
                        read(folder/"table.csv")==csv.encode() and info["header"] and
                        info["ordered"], "unusable table")
                # QA judges wording. Bind the independently read recommendation to
                # the released paragraph before following its ranking.
                selected_row = int(rows[1][0])
                confirmations = decode(read(Path("records/e291/recommendations.json")))
                body = read(folder/"report.txt")
                require(confirmations[label]==dict(report=digest(body), batch=selected_row)
                        and body==decode(packet)["report.txt"].encode() and
                        row["grades"]["current"]["passed"],"unconfirmed recommendation")
                releases[label] = dict(packet=digest(packet), batch=selected_row)
        else:
            require(not row["file"], "missing delivered book")
        arms[label] = info
    selected = {v["batch"] for v in releases.values()}
    require(len(selected)<=1,"conflicting releases")
    audit = inspect(next(iter(selected))) if selected else None
    if audit:
        require(len(audit["returns"])==reference[0][1], "missing audit evidence")
    programs = [list(takewhile(lambda c:c[0]=="program", arm)) for arm in starts]
    prefix = sum(1 for _ in takewhile(lambda pair:pair[0]==pair[1], zip(*starts)))
    return dict(conditions=setup["conditions"], reference=reference, arms=arms, scope=scope,
                retrospective_reviews=review_history(),
                initial_programs=[len(s) for s in programs], common_calls=prefix,
                next_nodes=[arm[prefix][0] if prefix<len(arm) else None for arm in starts],
                matching_programs=bool(programs[0] and programs[0]==programs[1]), releases=releases, audit=audit)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
