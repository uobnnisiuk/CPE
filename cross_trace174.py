"""Paired diagnostic, from archived input only. No answers or repairs from later runs."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, save_new
from cpe.studio import branching, construct, contrast, instruments, lab_worker
from cross_e108 import trial
from study_outcome import receipts


def replay(root, saved=None, typed=False,local=False):
    base = Path("records/e170")
    require(digest(read(base/"renewlong.zip"))==decode(read(base/"results.json"))["archives"]["renewlong"],
            "unknown archive")
    order,data,_ = receipts(base,"renewlong","u1")
    draft = data["attempts"][12]
    name,examples,_ = construct.frontier(order,draft)
    if local:
        name,first = contrast.target(order,draft)
        examples = [first]
    sessions = {}
    def ask(tag,msg,seed,maximum):
        path = root/tag
        row = saved["sessions"][tag] if saved else decode(read(path)) if path.exists() else None
        item = trial(encode(order),tag,(msg,seed),row,maximum=maximum,assemble=lambda _:draft["text"])
        if row is None:
            save_new(path,encode(item))
            print(tag,item["output"],flush=True)
        else:
            require(item==row,"replay drift")
        sessions[tag] = item
        call, = [e["details"] for e in item["events"] if e["event"]=="Inference"]
        return call["response"]["text"]
    choose = contrast.focused if typed or local else contrast.question
    question = ask("select",choose(order,draft,name),71,320)
    plan = contrast.experiment(question,name,draft,examples[0])
    def measure(text):
        return lab_worker.run({"product.py":text},name,plan["input"])
    seen = measure(draft["text"])
    rows = {}
    for tag in ("output","trace"):
        actual = {k:v for k,v in seen.items() if tag=="trace" or k!="trace"}
        fix = contrast.local if local else contrast.correction
        answer = ask(tag,fix(order,draft,name,plan,actual),72,490)
        rows[tag] = {}
        for key,text in contrast.variants(order,draft,answer):
            trace = branching.trace(order,instruments.incident(order,text))
            rows[tag][key]=dict(product=digest(text.encode()),observed=measure(text),
                                public=trace["passed"],issue=trace["issue"])
    return dict(sessions=sessions,entry=name,plan=plan,base=seen,
                before=draft["trace"]["passed"],results=rows)


if __name__=="__main__":
    cmd,raw = sys.argv[1:]
    path = Path(raw)
    if cmd=="leaf":
        save_new(path/"leaf.json",encode(replay(path,local=True)))
    elif cmd=="typed":
        save_new(path/"focused.json",encode(replay(path,typed=True)))
    elif cmd=="generate":
        save_new(path/"pilot.json",encode(replay(path)))
    else:
        data = decode(read(path))
        require(cmd=="check" and data==replay(path.parent,data,path.name=="focused.json",path.name=="leaf.json"),"pilot drift")
        sys.stdout.buffer.write(encode(data))
