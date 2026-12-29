"""Supported, post-seal diagnosis. Give the 4B model a partition operation, not its arguments."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import bridge, instruments, links, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts
from study_relations205 import material, selected

ROOT = Path("records/e209")


def experiment(root,archive=None):
    results = {}
    for suffix in ("a","b"):
        order,book = material(209,"q1",suffix,None)
        d = selected(book[:2])
        job = bridge.opportunity(order,d)
        _,_,calls = receipts(ROOT,"baseunit"+suffix,"q1")
        target = job["target"]
        provider = job["provider"]
        require(book[2]["base"]==d["number"]==2 and book[2]["plan"]["target"]==target
                and calls[2]["node"]=="retry","prefix mismatch")
        msg = ("Complete the missing consumer "+target+" for this order. The equipment calls "
               +provider+"(xs) and breaks the returned history into consecutive nonoverlapping "
               "windows, including the last shorter window. Choose a positive integer width, "
               "then give ONE Python expression to return one integer for each nonempty "
               "list named window. Use only window, integer constants, arithmetic, min, max, "
               "sum or len. No imports, statements, comments or example matching. JSON keys "
               "width and emit. Order data:\n"+instruments.compact(order)+
               "\nAligned public examples:\n"+instruments.compact(job["examples"]))
        fields = dict(width=dict(type="integer"),emit=dict(type="string"))
        template = dict(format="json",text=msg,schema=links.format_object(fields))
        def render(answer,active=True):
            data = links.read_reply(answer,["width","emit"])
            if not data or not bridge.contained(data["emit"]) or len(data["emit"])>640:
                return ""
            w = data["width"]
            if type(w) is not int or not 1<=w<=1000:
                return ""
            source = provider+"(xs)" if active else "xs"
            body = (f"def {target}(xs):\n    history = {source}\n    out = []\n"
                    f"    for i in range(0,len(history),{w}):\n"
                    f"        window = history[i:i+{w}]\n"
                    "        out.append(("+data["emit"].strip()+"))\n    return out\n")
            return content(workshop.combine(d,target,body),order)
        path = root/suffix
        saved = archive[suffix]["call"] if archive is not None else decode(read(path)) if path.exists() else None
        row = trial(encode(order),suffix,(template,calls[2]["seed"]),saved,arm="baseunit",
                    maximum=360,assemble=render,record_unusable=True)
        if saved is None:
            save_new(path,encode(row))
            print(suffix,row["input"],row["output"],flush=True)
        reply, = [e["details"]["response"]["text"] for e in row["events"] if e["event"]=="Inference"]
        direct = render(reply,False)
        results[suffix] = dict(parent=version(d["text"]),target=target,provider=provider,
             original=version(book[2]["text"]),call=row,raw_input=direct,
             raw_public=instruments.incident(order,direct))
    require(archive is None or archive==results,"trial drift")
    return results


def assess(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    tests = snapshot(private/"e209/exam",decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(tests["q1.exam.json"])
    output = {}
    for suffix,row in rows.items():
        order,book = material(209,"q1",suffix,None)
        def score(text):
            hits = outcomes(order,text,cases)
            return len(hits) if hits is not None else None
        output[suffix] = dict(total=sum(map(len,cases.values())),base=score(book[1]["text"]),
             ordinary=score(book[2]["text"]),window=score(row["call"]["product"]),
             raw_input=score(row["raw_input"]))
    return output


if __name__=="__main__":
    op,f,*args = sys.argv[1:]
    path = Path(f)
    if op=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"sessions.json",encode(experiment(path)))
    else:
        require(op in ("check","assess"),"mode")
        data = experiment(path.parent,decode(read(path)))
        if op=="assess":
            data = assess(data,Path(args[0]))
        sys.stdout.buffer.write(encode(data))
