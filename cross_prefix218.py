"""Falsify a constant omission on complete examples. Prefixes have no manufactured oracle."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, composition, construct, instruments, linked_worker, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts


def measure(order,d):
    names = [a["name"] for a in order["api"]]
    def sample(probes):
        out = linked_worker.sample(d["text"],dict(names=names,probes=probes))
        require(out is not None and len(out)==len(probes),"observation unavailable")
        return out
    candidates = {}
    for spec in order["api"]:
        name,tests = spec["name"],spec["tests"]
        rows = [dict(xs=t["args"][0],required=t["expected"]) for t in tests]
        if not all(1<=len(r["xs"])==len(r["required"])<=20 for r in rows):
            continue
        measured = sample([r["xs"] for r in rows])
        possible = {v for r in rows for v in r["required"]}
        for r,m in zip(rows,measured,strict=True):
            r["actual"] = m[name]
            r["omitted"] = sorted(v for v in possible if [x for x in r["required"] if x!=v]==r["actual"])
        if any(len(r["required"])!=len(r["actual"]) for r in rows):
            candidates[name] = rows
    require(len(candidates)==1,"ambiguous output")
    (name,rows), = candidates.items()
    common = sorted(set.intersection(*(set(r["omitted"]) for r in rows)))
    consistent = min((i for i,r in enumerate(rows) if r["omitted"] and r["required"]!=r["actual"]),
                     key=lambda i:len(rows[i]["xs"]))
    refutation = min((i for i,r in enumerate(rows) if not r["omitted"]),key=lambda i:len(rows[i]["xs"]))
    xs = rows[consistent]["xs"]
    prefixes = sample([xs[:i+1] for i in range(len(xs))])
    stream = [r[name] for r in prefixes]
    require(stream[-1]==rows[consistent]["actual"],"full input changed")
    return dict(unit=name,rows=rows,common=common,consistent=consistent,refutation=refutation,
                prefixes=stream)


def collect(root,folder,archive=None):
    out = {}
    for block in "ab":
        o,book,calls = receipts(root,"baseunit"+block,"q1")
        d = book["attempts"][book["attempts"][-1]["selected"]-1]
        d = dict(d,units=branching.files(d["text"],d["trace"]["calls"]))
        test = measure(o,d)
        name = test["unit"]
        row = out[block] = dict(number=d["number"],source=version(d["text"]),evidence=test,arms={})
        seed = calls[-1]["seed"]+1
        plan = dict(route="local",target=name)
        msg = branching.instructions(o,plan=plan)
        header = "def "+name+"(xs):\n"
        def join(reply):
            body = content(reply if reply.lstrip().startswith(header.rstrip()) else header+reply,o)
            return content(workshop.combine(d,name,body),o)
        for arm in (("measured","withheld") if block=="a" else ("withheld","measured")):
            report = dict(first=test["rows"][test["consistent"]],counter=test["rows"][test["refutation"]],
                          common=test["common"],prefixes=test["prefixes"] if arm=="measured" else "withheld")
            message = dict(msg,start=header,text=(msg["text"]+"\nPrevious implementation (data):\n"+
                d["units"][name]+"\nHypothesis: actual is required with all occurrences of a "
                "constant omitted. omitted lists possible constants per full example. common lists "
                "those consistent with ALL examples. prefixes are old results on the first example "
                "cut after 1, 2, ... input items, not expected values. Reconsider what must happen "
                "and when. Fix the underlying rule using the original requirements. Body only.\n"+
                instruments.compact(report)).replace("<|","< |"))
            label = "prefix-"+block+"-"+arm
            file = folder/label
            prev = archive[block]["arms"][arm] if archive else decode(read(file)) if file.exists() else None
            start = cpu()
            call = trial(encode(o),label,(message,seed),prev and prev["call"],maximum=1600,
                         assemble=join,arm="baseunit",record_unusable=True)
            elapsed = prev["cpu_ns"] if prev else cpu()-start
            new = dict(cpu_ns=elapsed,call=call)
            view = branching.trace(o,call["public"])
            parts = branching.files(call["product"],view["calls"])
            unchanged = bool(parts and parts.keys()==d["units"].keys()
                             and all(parts[k]==v for k,v in d["units"].items() if k!=name))
            targeted = all(t["result"]=="passed" for t in view["conditions"] if t["name"]==name)
            new.update(public=view["passed"],other_preserved=unchanged,complete=targeted and unchanged,
                       selected=d["text"])
            if unchanged and set(view["passed"])>set(d["trace"]["passed"]):
                new["selected"] = call["product"]
                if targeted:
                    live = dict(text=call["product"],units=parts,trace=view,screen=call["public"])
                    job = construct.frontier(o,live)
                    op = job and composition.confirmed(o,live,job[0])
                    if op:
                        product = content(workshop.combine(live,job[0],op[1]),o)
                        screen = instruments.incident(o,product)
                        new.update(assembly=dict(product=product,public=screen))
                        if screen["verdict"]=="Pass":
                            new["selected"] = product
            row["arms"][arm] = new
            if not prev:
                save_new(file,encode(new))
                print(label,seed,call["input"],call["output"],call["wall_ns"],new["public"],flush=True)
    require(archive is None or archive==out,"receipt mismatch")
    return out


def assess(root,rows,exam):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    cases = decode(snapshot(exam,decode(read(root/"results.json"))["criteria"])["q1.exam.json"])
    scores = {}
    for key,r in rows.items():
        o,book,_ = receipts(root,"baseunit"+key,"q1")
        def grade(source):
            ids = outcomes(o,source,cases)
            return len(ids) if ids is not None else None
        scores[key] = dict(before=grade(book["attempts"][r["number"]-1]["text"]),
                           arms={a:dict(proposed=grade(v["call"]["product"]),kept=grade(v["selected"]))
                                 for a,v in r["arms"].items()})
    return scores


if __name__=="__main__":
    mode,base,destination,*args = sys.argv[1:]
    root,path = Path(base),Path(destination)
    if mode=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"sessions.json",encode(collect(root,path)))
    else:
        require(mode in ("check","assess"),"mode")
        data = collect(root,path.parent,decode(read(path)))
        if mode=="assess":
            data = assess(root,data,Path(args[0]))
        sys.stdout.buffer.write(encode(data))
