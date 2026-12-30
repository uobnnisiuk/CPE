"""Matched direct components. No products or examples in the commissioning input."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import reference
from cross_reference221 import paired
from cross_early222 import skipped, score

ROOT = Path("records/e222")


def compare(folder, previous=None):
    o,seed = skipped(ROOT)
    checks = decode(read(ROOT/"early.json"))
    models = {}
    for i,api in enumerate(o["api"]):
        name = api["name"]
        prior = None if previous is None else previous["models"][name]
        rows = paired(encode(o),i,(("base",seed+i+1),),folder,prior,direct=True)
        for key,r in rows.items():
            other = checks["models"][name][key]
            def call(x):
                event, = [e["details"] for e in x["call"]["events"] if e["event"]=="Inference"]
                return event
            c,d = call(r),call(other)
            require(c["message"]["start"]==d["message"]["start"] and
                    c["maximum"]==d["maximum"]==900 and c["seed"]==d["seed"] and
                    r["order"]==other["order"],"unmatched conditions")
            for item,expected in ((c,True),(d,False)):
                request = reference.question(o,name,direct=expected)
                prefix = (r["advice"]["advice"]+"\n") if r["advice"] else ""
                require(item["message"]["text"]==prefix+request["text"],"different input")
        models[name] = rows
    result = dict(models=models,products={},seed=seed)
    require(previous is None or encode(previous)==encode(result),"changed diagnosis")
    return result


if __name__=="__main__":
    action,path,*extra = sys.argv[1:]
    p = Path(path)
    if action=="run":
        p.mkdir(exist_ok=True)
        save_new(p/"direct.json",encode(compare(p)))
    else:
        require(action in ("check","assess"),"mode")
        raw = compare(p.parent,decode(read(p)))
        if action=="assess":
            raw = score(ROOT,raw,Path(extra[0]))
        sys.stdout.buffer.write(encode(raw))
