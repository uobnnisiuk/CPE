"""Exposure control for archived requests. No subsequent calls or release."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, instruments, lab_worker, retention, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts


def opportunities():
    history = decode(read(Path("records/e217/replay.json")))["history"]
    for key,attempts in history.items():
        for i,item in enumerate(attempts):
            if type(item)!=dict or item["report"]["outcome"]!="reset insufficient":
                continue
            era,q,block = key.split("-")
            o,book,calls = receipts(Path("records")/era,"baseunit"+block,q)
            if i+1>=len(calls):
                continue
            d,control = book["attempts"][i:i+2]
            name = item["report"]["unit"]
            if (d["selected"]!=i+1 or control["base"]!=i+1 or control["plan"]["target"]!=name):
                continue
            source = branching.files(d["text"],d["trace"]["calls"])
            require(d["units"]==source,"source")
            yield key,o,dict(d,units=source),calls[i+1],control,item["report"]
            break


def request(o,d,c,report):
    name = report["unit"]
    def observe(files,entry,xs,private):
        require(private,"measurement scope")
        return lab_worker.run(files,entry,xs),version([files,entry,xs])
    def put(kind,data,*parents):
        require(kind=="persistence" and dict(report,base=d["number"],measurements=data["measurements"])==data,
                "different intervention")
        return version(data)
    success,note,_ = retention.investigate(o,d,name,put,observe,None)
    msg = c["message"]
    suffix = "\nOnly the function body remains to be completed. No other definitions."
    require(not success and note and c["maximum"]==1600 and msg["text"].endswith(suffix)
            and msg["start"]=="def "+name+"(xs):\n","scope")
    text = msg["text"][:-len(suffix)]+note+suffix
    test = next(r for r in reversed(report["attempts"]) if r["first"] and r["first"]>r["after"])
    payload = instruments.compact(test)
    require(text.count(payload)==1,"missing measurement")
    return dict(active=dict(msg,text=text),withheld=dict(msg,text=text.replace(payload,'"withheld"')))


def collect(root,archive=None):
    rows = {}
    for i,(k,o,d,c,control,report) in enumerate(opportunities()):
        messages = request(o,d,c,report)
        name = report["unit"]
        def join(raw):
            head = c["message"]["start"]
            body = content(raw if raw.lstrip().startswith(head.rstrip()) else head+raw,o)
            return content(workshop.combine(d,name,body),o)
        require(join(c["response"]["text"])==control["text"],"archived join")
        row = rows[k] = dict(base=d["number"],unit=name,source=version(d["text"]),
                             standard=version(control["text"]),seed=c["seed"],arms={})
        for mode in (list(messages) if not i%2 else reversed(messages)):
            label = k+"-"+mode
            out = root/label
            old = archive[k]["arms"][mode] if archive else decode(read(out)) if out.exists() else None
            start = cpu()
            r = trial(encode(o),label,(messages[mode],c["seed"]),old and old["call"],
                      maximum=c["maximum"],record_unusable=True,assemble=join,arm="baseunit")
            elapsed = old["cpu_ns"] if old else cpu()-start
            screen = r["public"]
            view = branching.trace(o,screen)
            parts = branching.files(r["product"],view["calls"])
            keep = (not parts or not set(d["trace"]["passed"])<=set(view["passed"]) or
                    any(parts.get(x)!=d["units"].get(x) for x in parts.keys()|d["units"].keys() if x!=name))
            result = row["arms"][mode] = dict(cpu_ns=elapsed,call=r,public=view["passed"],
                                               selected=version(d["text"] if keep else r["product"]))
            if not old:
                save_new(out,encode(result))
                print(label,r["input"],r["output"],r["wall_ns"],flush=True)
    require(len(rows)==4 and (archive is None or rows==archive),"comparison drift")
    return rows


def score(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    scores = {}
    for k,o,d,c,control,report in opportunities():
        era,q,_ = k.split("-")
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        cases = decode(snapshot(private/era/"exam",pins)[q+".exam.json"])
        results = scores[k] = {}
        for mode,text,selected in [("parent",d["text"],True),("standard",control["text"],
            control["number"]==control["selected"]),*((m,r["call"]["product"],r["selected"]==version(r["call"]["product"]))
                                               for m,r in rows[k]["arms"].items())]:
            ids = outcomes(o,text,cases)
            grade = len(ids) if ids is not None else None
            results[mode] = dict(proposed=grade,active=grade if selected else results["parent"]["active"],
                                 product=version(text))
    return scores


if __name__=="__main__":
    mode,file,*args = sys.argv[1:]
    path = Path(file)
    if mode=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"sessions.json",encode(collect(path)))
    else:
        require(mode in ("check","assess"),"mode")
        data = collect(path.parent,decode(read(path)))
        if mode=="assess":
            data = score(data,Path(args[0]))
        sys.stdout.buffer.write(encode(data))
