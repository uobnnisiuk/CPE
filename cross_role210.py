"""Repeat only the public provider contract at the boundary of the two activities."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import bridge, links, workshop
from cpe.studio.work import content
from cross_coupled210 import ROOT, source
from cross_e108 import trial


def run(root,archive=None):
    previous = decode(read(ROOT/"coupled.json"))
    result = {}
    for suffix in ("a","b"):
        order,d,job,call,_ = source(suffix)
        target,provider = job["target"],job["provider"]
        purpose = next(a["purpose"] for a in order["api"] if a["name"]==provider)
        original = previous[suffix]["both"]["call"]
        inference, = [e["details"] for e in original["events"] if e["event"]=="Inference"]
        message = inference["message"]
        marker = "For each nonempty list named window"
        require(message["text"].count(marker)==1 and call["seed"]==inference["seed"],"prefix")
        boundary = ("The elements of window are OUTPUTS of "+provider+
                    ", not raw inputs. Its exact output contract is: "+purpose+" ")
        prompt = dict(message,text=message["text"].replace(marker,boundary+marker))
        def render(answer):
            data = links.read_reply(answer,["width","emit"]) or {}
            width,expr = data.get("width"),data.get("emit")
            if (type(width) is not int or not 1<=width<=1000
                    or not bridge.contained(expr) or len(expr)>640):
                return ""
            body = (f"def {target}(xs):\n    feed = {provider}(xs)\n    out = []\n"
                    f"    for i in range(0,len(feed),{width}):\n"
                    f"        window = feed[i:i+{width}]\n"
                    "        out.append(("+expr.strip()+"))\n    return out\n")
            return content(workshop.combine(d,target,body),order)
        require(render(inference["response"]["text"])==original["product"],"changed renderer")
        path = root/suffix
        saved = archive[suffix] if archive is not None else decode(read(path)) if path.exists() else None
        row = trial(encode(order),suffix+"-role",(prompt,call["seed"]),saved,arm="baseunit",
                    maximum=inference["maximum"],assemble=render,record_unusable=True)
        if saved is None:
            save_new(path,encode(row))
            print(suffix,row["input"],row["output"],flush=True)
        result[suffix] = row
    require(archive is None or archive==result,"changed evidence")
    return result


def score(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    bank = snapshot(private/"e210/exam",decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q1.exam.json"])
    hits = {s:outcomes(source(s)[0],r["product"],cases) for s,r in rows.items()}
    return {s:len(ids) if ids is not None else None for s,ids in hits.items()}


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
            data = score(data,Path(args[0]))
        sys.stdout.buffer.write(encode(data))
