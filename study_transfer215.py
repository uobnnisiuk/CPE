"""Retrospective only. Reuse sealed inferences strictly on their original requests."""
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import sys

from cpe.plant import encode, require, version
from cpe.studio import bridge, composition, construct, instruments, linked_worker, workshop
from cpe.studio.runtime import allocation
from cpe.studio.work import content
from cross_expect214 import inputs
from study_coverage212 import ERAS
from study_outcome import receipts
from study_relations205 import material


def shared():
    order,book,calls = receipts(Path("records/e213"),"baseadapta","q1")
    meter = Counter()
    cell = SimpleNamespace(style="compose",mode="isolateunit",
                           inference_limits=allocation("basecomposea"),totals=meter)
    checks = []

    def exercise(text):
        n = meter["tools"]
        check = instruments.incident(order,text)
        prev = book["attempts"][n]
        require(prev["text"]==text and prev["screen"]==check,"product or public outcome")
        meter.update(tools=1)
        checks.append(dict(product=version(text),calls=meter["calls"],verdict=check["verdict"]))
        return check

    def infer(node,role,msg,maximum):
        i = meter["calls"]
        require(i<2 and role=="L1","unexpected inference")
        c = calls[i]
        require((node,msg,maximum,71+i)==(c["node"],c["message"],c["maximum"],c["seed"]),
                "different input")
        r = c["response"]
        meter.update(calls=1,input_tokens=r["input"],output_tokens=r["output"])
        return r["text"]

    out = workshop.run(cell,order,infer,None,exercise)
    require(out["current"]==book["current"] and meter["calls"]==2 and len(checks)==4,
            "not the same finished product")
    decision, = [n["value"] for n in out["trial_graph"]["nodes"].values() if n["kind"]=="automatic"]
    skip, = calls[2:]
    require(skip["node"]=="connect","wrong activity")
    return dict(automatic=decision,meter=dict(meter),checks=checks,
                skipped=dict(input=skip["response"]["input"],output=skip["response"]["output"],
                             original_elapsed_ns=skip["elapsed_ns"]))


def distinguish(order,d,target,xs,observed,pair):
    """Use the retained upstream and public specification, with no candidate code as input."""
    job = bridge.opportunity(order,d)
    require(job and job["target"]==target,"different service")
    rows = job["examples"]
    names = [job["provider"],target]
    full = composition.matches(job,cross_check=True)
    require(full,"no predictions")
    # Remove one public row at a time. Include every operation at the searched widths.
    reduced = [composition.matches(dict(job,examples=rows[:i]+rows[i+1:]),cross_check=True)
               for i in range(len(rows))]
    predictions = []
    for edit in full:
        body = composition.render(job,edit)
        product = content(workshop.combine(d,target,body),order)
        public = instruments.incident(order,product)
        require(public["verdict"]=="Pass","not publicly consistent")
        point, = linked_worker.sample(product,dict(names=names,probes=[xs]))
        predictions.append(dict(edit=edit,product=version(product),point=point))
    step = composition.confirmed(order,d,target)
    decision = dict(status="hold")
    if step:
        rule,body = step
        require(len(predictions)==1 and predictions[0]["edit"]==rule["operation"],"unsupported")
        expected = predictions[0]["point"][target]
        matches = [i for i,value in enumerate(observed) if value==expected]
        if len(matches)==1:
            i, = matches
            decision = dict(status="retain",expected=expected,kept=version(pair[i]),
                            withdrawn=version(pair[1-i]),same_implementation=predictions[0]["product"]==version(pair[i]))
    return dict(base=version(d["text"]),predictions=predictions,withheld=reduced,
                observed=observed,decision=decision)


def prior():
    studies = {}
    for label,order,target,pair,_,sample in inputs():
        if label=="press":
            _,book,_ = receipts(Path("records/e213"),"baseadapta","q1")
            d = book["attempts"][2]
        else:
            from study_witness211 import discover
            _,ds = material(205,"q3","b",None)
            d = ds[discover(order,ds)["parent"]-1]
        values = [sample[target][k] for k in "AB"]
        a = distinguish(order,d,target,sample["xs"],values,pair)
        b = distinguish(order,d,target,sample["xs"],values[::-1],pair[::-1])
        require(a["decision"]==b["decision"],"order dependency")
        studies[label] = a
    return studies


def history():
    runs = {}
    for era,n in {**ERAS,212:1,213:1}.items():
        for i in range(1,n+1):
            key = f"q{i}"
            for s in ("a","b"):
                order,drafts = material(era,key,s,None)
                entries = []
                for d in drafts:
                    task = construct.frontier(order,d)
                    if not task:
                        continue
                    ranking = composition.direction(order,d)
                    step = composition.confirmed(order,d,task[0])
                    if ranking or step:
                        entries.append(dict(number=d["number"],selected=d["selected"],calls=d["calls"],
                                            old=task[0],direction=ranking,automatic=step[0] if step else None))
                runs[f"e{era}-{key}-{s}"] = dict(drafts=len(drafts),evidence=entries)
    return runs


if __name__=="__main__":
    sys.stdout.buffer.write(encode(dict(shared=shared(),prior=prior(),history=history())))
