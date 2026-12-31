"""Retrospective only. Run with no args, then with the frozen report and exams root.

Only E190–228 basealone jobs and old baseunit deliveries are replayed. Consume
the original calls in order. No new inference, model selection or dispatch.
Public IDs belong to the order. Independent results are aggregate counts only.
"""
from collections import Counter
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from cpe.plant import Guard, Ledger, Plant, audit, decode, digest, encode, read, require, save_new, version
from cpe.studio import runtime
from cpe.studio.lineage import Lineage
from study_outcome import receipts


def sha(text):
    return digest(text.encode())


class Playback(runtime.Studio):
    def complete(self, role, node, message, maximum):
        rows = self.model.rows
        require(rows and rows[0]["node"]==node and role=="L1", "unrecorded operation")
        return super().complete(role,node,message,maximum)


def replay(raw, mode, calls):
    device = runtime.adapter(mode)
    rows = [dict(event="Inference",details=c) for c in calls]
    tape = runtime.Transcript(device.profile,rows,adapter=device)
    with TemporaryDirectory() as tmp:
        p = Path(tmp)
        save_new(p/"input.json",raw)
        log = Ledger(Plant(p),"job")
        stats = runtime.execute(Playback(Guard(log,runtime.Sources(p)),tape,mode),decode(raw))
        log.seal()
        audit(log.path)
        book = decode(read(log.path/"g3.json"))["material"]
        require(book and stats["calls"]+len(tape.rows)==len(calls),"unreplayable request")
        Lineage(**book["trial_graph"]).check()
        tech = decode(read(log.path/"evidence.json"))
        require(tech["product"]==sha(book["current"]) and (not tape.rows or
                (book["diagnostic"]["verdict"]=="Pass" and stats["status"]=="Review")),
                "lost opportunity")
        fresh = [e["details"] for e in map(decode,read(log.path/"events.jsonl").splitlines())
                 if e["event"]=="Inference"]
        def identity(c):
            # An additional screen can change the global operation index.
            return version({k:v for k,v in c.items() if k not in ("elapsed_ns","call")})
        matched = []
        for c,prior in zip(fresh,calls[:stats["calls"]],strict=True):
            require(identity(c)==identity(prior),"different inference")
            matched.append(dict(seed=c["seed"],node=c["node"],maximum=c["maximum"],
                                format=c["message"]["format"],identity=identity(c)))
        return book,dict(mode=mode,matched=matched,omitted=len(tape.rows),status=stats["status"],
                         technical=tech["result"]["verdict"],costs={k:stats[k] for k in
                         ("calls","input_tokens","output_tokens","tools")})


def describe(book):
    selected = book["attempts"][-1]["selected"]
    d = book["attempts"][selected-1]
    require(book["current"]==d["text"],"selection drift")
    return dict(selected=selected,product=sha(d["text"]),public=d["trace"]["passed"],
                unobserved=sum(t["result"]=="unobserved" for t in d["trace"]["conditions"]))


def study():
    rows, sources = {}, {}
    totals = {kind:Counter(skipped=0) for kind in ("alone","unit")}
    for block in "ab":
        require("basecollect"+block in runtime.OPERATING,"collect not installed")
    for n in range(190,229):
        root = Path("records")/f"e{n}"
        if not (root/"results.json").is_file():
            continue
        data = decode(read(root/"results.json"))
        for kind,counts in totals.items():
            for block in "ab":
                mode = "base"+kind+block
                if mode not in data["arms"]:
                    continue
                target = "basecollect"+block if kind=="alone" else mode
                path = root/(mode+".zip")
                require(digest(read(path))==data["archives"][mode],"archive drift")
                for key,grade in data["arms"][mode].items():
                    name = f"e{n}/{mode}/{key}"
                    counts["inventory"] += 1
                    delivered = grade["file"] is not None
                    if kind=="unit" and not delivered:
                        counts["outside_delivery_check"] += 1
                        continue
                    order,old,calls = receipts(root,mode,key)
                    with ZipFile(path) as z:
                        raw = z.read(key+"/input.json")
                        obj = decode(z.read(key+"/runs/job/objective.json"))
                    reason = None
                    if order["kind"]!="library" or order.get("linkage")!="dag/1":
                        reason = "different task"
                    elif obj["limits"]!=runtime.allocation(target) or obj["limits"]["calls"]!=5:
                        reason = "different limits"
                    elif obj["installation"]!=runtime.adapter(target).profile or obj["seed"]!=runtime.OPERATING[target][2]:
                        reason = "different equipment or seed"
                    elif not old or not calls or any(c["state"]!="ok" for c in calls):
                        reason = "incomplete transcript"
                    if reason:
                        counts["skipped"] += 1
                        rows[name] = dict(skipped=reason,old_delivered=delivered)
                        continue
                    require(obj["mode"]==mode and sha(old["current"])==grade["grades"]["current"]["product"],
                            "old product drift")
                    counts["eligible"] += 1
                    book,row = replay(raw,target,calls)
                    normal = [d for d in book["attempts"] if d["plan"]["route"]!="collect"]
                    require(all(d["calls"]==prev["calls"] and d["text"]==prev["text"]
                            and d["screen"]==prev["screen"] for d,prev in zip(normal,
                            [v for v in old["attempts"] if v["calls"]<=len(row["matched"])],strict=True)),
                            "ordinary production drift")
                    grafts = [d for d in book["attempts"] if d["plan"]["route"]=="collect"]
                    same = None
                    if delivered:
                        shipped = read(root/"products"/mode/key/"runs/dispatch"/grade["file"])
                        require(old["current"].encode()==shipped and grade["grades"]["current"]["passed"],
                                "original dispatch drift")
                        same = book["current"].encode()==shipped
                    row.update(original=describe(old),retained=describe(book),old_delivered=delivered,
                               old_costs={k:grade["usage"][k] for k in row["costs"]},
                               same_dispatch=same,grafts=[dict(step=d["number"],slot=d["calls"],
                               product=sha(d["text"]),selected=d["selected"],public=d["trace"]["passed"])
                               for d in grafts])
                    counts.update(delivered_before=int(delivered),preserved=int(same is True),
                                  runs_with_graft=int(bool(grafts)),
                                  matches=len(row["matched"]),omitted=row["omitted"],grafts=len(grafts),
                                  used=sum(d["number"]==d["selected"] for d in grafts),
                                  changed=int(old["current"]!=book["current"]),review=int(row["status"]=="Review"))
                    rows[name] = row
                    sources[name] = (order,[old["current"],book["current"],*[d["text"] for d in grafts]])
    return dict(totals=totals,rows=rows),sources


def assess(sources, exams):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    report = {}
    for name,(order,texts) in sources.items():
        era,_,key = name.split("/")
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        cases = decode(snapshot(exams/era/"exam",pins)[key+".exam.json"])
        hits = {text:outcomes(order,text,cases) for text in dict.fromkeys(texts)}
        before,after,*extra = [None if hits[t] is None else len(hits[t]) for t in texts]
        report[name] = dict(total=sum(map(len,cases.values())), original=before, retained=after, grafts=extra)
    return report


if __name__=="__main__":
    result,sources = study()
    if sys.argv[1:]:
        pin,exams = map(Path,sys.argv[1:])
        require(read(pin)==encode(result),"public report changed")
        result = assess(sources,exams)
    sys.stdout.buffer.write(encode(result))
