"""Frozen workshop replay on known work, stopping at a changed model request."""
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import sys

from cpe.plant import encode, require, version
from cpe.studio import blocks, composition, construct, instruments, lab_worker, retention, workshop
from cpe.studio.runtime import allocation
from study_coverage212 import ERAS
from study_outcome import receipts
from study_relations205 import material


def replay(block,*,products=False,era="e216",style="falsify"):
    o,old,calls = receipts(Path("records")/era,"baseunit"+block,"q1")
    meter = Counter()
    cell = SimpleNamespace(style=style,mode="isolateunit",
        inference_limits=allocation("base"+style+block),totals=meter)
    def infer(node,role,msg,maximum):
        i = meter["calls"]
        c = calls[i]
        require((node,role,msg,maximum)==(c["node"],"L1",c["message"],c["maximum"]),
                "different request")
        r = c["response"]
        meter.update(calls=1,input_tokens=r["input"],output_tokens=r["output"])
        return r["text"]
    def tool(role,spec,*args):
        require(role=="L1" and spec==workshop.DEVICE.spec,"only the isolated workbench")
        meter.update(tools=1)
        return lab_worker.run(*args)
    def exercise(text):
        meter.update(tools=1)
        return instruments.incident(o,text)
    cell.tool = tool
    book = workshop.run(cell,o,infer,lambda node,role,perform,details:perform(),exercise)
    require(meter["tools"]<cell.inference_limits["tools"] and len(book["attempts"])<=8,"budget")
    for i in range(meter["calls"]):
        require(book["attempts"][i]["text"]==old["attempts"][i]["text"],"different draft")
    if products:
        return [d['text'] for d in book['attempts']]
    return dict(stop=book["stop"],usage=dict(meter),previous_calls=len(calls),
                events=[dict(kind=n["kind"],value=n["value"]) for n in book["trial_graph"]["nodes"].values()
                        if n["kind"] in ("persistence","retest","automatic","dependency-order","scope-test")],
                trials=[dict(n=d["number"],source=version(d["text"]),plan=d["plan"],selected=d["selected"],
                             public=d["trace"]["passed"]) for d in book["attempts"]])


def coverage(o,d):
    if d["screen"]["verdict"]=="Pass":
        return "complete"
    task = construct.frontier(o,d)
    if not task:
        return "no repair target"
    name = (composition.direction(o,d) or {}).get("provider",task[0])
    tests = next(a["tests"] for a in o["api"] if a["name"]==name)
    if not all(type(t["expected"]) is list and len(t["args"][0])==len(t["expected"])<=30
                and all(type(x) is int for x in t["args"][0]+t["expected"]) for t in tests):
        return "other output shape"
    columns = blocks.existing(tests,name,d["trace"])
    if not columns:
        return "no complete integer measurements"
    if not any(out and out==t["expected"] for out,t in zip(columns,tests)):
        return "no passing nonempty history"
    if not any(out and out!=t["expected"] and out[0]==t["expected"][0] for out,t in zip(columns,tests)):
        return "no delayed discrepancy"
    job = retention.opportunity(o,d,name)
    if not job:
        return "no supported state site"
    refs = []
    def measure(*args):
        if len(refs)>=12:
            return {"ok":False}
        result = lab_worker.run(*args)
        refs.append(version(result))
        return result
    evidence,body = retention.experiment(job,d,name,measure,behavior=True)
    return dict(report=evidence,operations=len(refs),proposed=body is not None)


def collect():
    eras = dict(ERAS)
    eras.update({212:1,213:1,215:2,216:1})
    rows,counts = {},Counter()
    for era,total in eras.items():
        for i in range(1,total+1):
            for block in "ab":
                o,drafts = material(era,"q"+str(i),block,None)
                key = f"e{era}-q{i}-{block}"
                rows[key] = [coverage(o,d) for d in drafts]
                counts.update(r if type(r) is str else r["report"]["outcome"] for r in rows[key])
    return dict(totals=dict(counts),history=rows,replay={s:replay(s) for s in "ab"})


if __name__=="__main__":
    sys.stdout.buffer.write(encode(collect()))
