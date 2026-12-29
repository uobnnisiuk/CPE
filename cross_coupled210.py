"""Supported, after sealing. Compare who supplies the width of a reduction."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import blocks, branching, bridge, instruments, links, projection, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts
from study_relations205 import material, selected

ROOT = Path("records/e210")


def source(s):
    order,book = material(210,"q1",s,None)
    _,_,calls = receipts(ROOT,"baseunit"+s,"q1")
    for i in range(1,len(book)):
        d = selected(book[:i])
        job = bridge.opportunity(order,d)
        if job:
            require(book[i]["base"]==d["number"] and book[i]["plan"]["target"]==job["target"]
                    and calls[i]["node"]=="retry","prefix drift")
            return order,d,job,calls[i],book[i]
    raise ValueError("no eligible position")


def run(root,archive=None):
    results = {}
    for suffix in ("a","b"):
        order,d,job,call,ordinary = source(suffix)
        target = job["target"]
        provider = job["provider"]
        counts = [(len(e["xs"]),len(e["needed"])) for e in job["examples"]]
        widths = [w for w in range(2,max(n for n,m in counts)+1)
                  if all((n+w-1)//w==m for n,m in counts)]
        def product(width,expr):
            if (type(width) is not int or not 1<=width<=1000
                    or not bridge.contained(expr) or len(expr)>640):
                return ""
            body = (f"def {target}(xs):\n    feed = {provider}(xs)\n    out = []\n"
                    f"    for i in range(0,len(feed),{width}):\n"
                    f"        window = feed[i:i+{width}]\n"
                    "        out.append(("+expr.strip()+"))\n    return out\n")
            return content(workshop.combine(d,target,body),order)
        def evaluate(width,expr):
            text = product(width,expr)
            check = instruments.incident(order,text)
            return dict(width=width,expr=expr,product=text,public=check["verdict"],
                        cases=branching.trace(order,check)["passed"])
        results[suffix] = row = dict(parent=d["number"],source=version(d["text"]),
                                    seed=call["seed"],widths=widths,ordinary=version(ordinary["text"]))
        for both in (True,False):
            mode = "both" if both else "expression"
            name = suffix+"-"+mode
            fields = dict(width=dict(type="integer")) if both else {}
            fields["emit"] = dict(type="string")
            msg = ("Complete the missing consumer "+target+". We call "+provider+"(xs) "
                   "once, then split its returned list into fixed-width nonoverlapping "
                   "consecutive blocks, including a shorter last block. "+
                   ("Choose a positive integer width. " if both else "The equipment chooses the width. ")+
                   "For each nonempty list named window supply ONE Python expression (emit) "
                   "for the integer to record for that block. Use only window, constants, "
                   "arithmetic, comparisons, iteration over window, min, max, sum or len. "
                   "No statements, imports, comments or example matching. JSON keys "+
                   ", ".join(fields)+". Order data:\n"+instruments.compact(order)+
                   "\nAligned public examples:\n"+instruments.compact(job["examples"]))
            request = dict(format="json",text=msg,schema=links.format_object(fields))
            dest = root/name
            past = archive[suffix][mode]["call"] if archive else decode(read(dest)) if dest.exists() else None
            def render(reply):
                data = links.read_reply(reply,fields) or {}
                return product(data.get("width",widths[0]),data.get("emit"))
            answer = trial(encode(order),name,(request,call["seed"]),past,arm="baseunit",
                           maximum=360,assemble=render,record_unusable=True)
            if past is None:
                save_new(dest,encode(answer))
                print(name,answer["input"],answer["output"],flush=True)
            reply, = [e["details"]["response"]["text"] for e in answer["events"] if e["event"]=="Inference"]
            data = links.read_reply(reply,fields) or {}
            # The receipt for the expression-only request executes the first width as a
            # probe. All compatible widths below are considered before any attribution.
            row[mode] = dict(call=answer,reply=data,alternatives=[
                evaluate(w,data.get("emit")) for w in widths])
        candidates = [r.replace("part","window") for r in blocks.REDUCERS]
        candidates.extend(f"sum(1 for x in window if x {op} 0)" for op,_ in projection.OPS)
        row["joint"] = [evaluate(w,expr) for w in widths for expr in candidates]
    require(archive is None or archive==results,"receipt drift")
    return results


def assess(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    bank = snapshot(private/"e210/exam",decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q1.exam.json"])
    result = {}
    for s,row in data.items():
        order,d,_,_,old = source(s)
        def hits(text):
            ids = outcomes(order,text,cases)
            return None if ids is None else len(ids)
        cache = {}
        def scores(choices):
            for c in choices:
                if c["product"] not in cache:
                    cache[c["product"]] = hits(c["product"])
            return [cache[c["product"]] for c in choices]
        result[s] = dict(held=hits(d["text"]),ordinary=hits(old["text"]),
            requested=hits(row["both"]["call"]["product"]),joint=scores(row["joint"]),
            both=scores(row["both"]["alternatives"]),expression=scores(row["expression"]["alternatives"]))
    return result


if __name__=="__main__":
    mode,f,*args = sys.argv[1:]
    path = Path(f)
    if mode=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"sessions.json",encode(run(path)))
    else:
        require(mode in ("check","assess"),"mode")
        data = run(path.parent,decode(read(path)))
        if mode=="assess":
            data = assess(data,Path(args[0]))
        sys.stdout.buffer.write(encode(data))
