"""Sealed-order ablation, starting from the actual last shared workshop state."""
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import blocks, composition, instruments, workshop
from cpe.studio.runtime import allocation
from cpe.studio.work import content
from cross_capacity211 import trial
from study_outcome import receipts

ROOT = Path("records/e213")
ARM = "baseadapta"


def collect(root,archive=None):
    order,book,calls = receipts(ROOT,ARM,"q1")
    initial,old,ready,final = book["attempts"]
    require([d["calls"] for d in (initial,old,ready,final)]==[1,1,2,3]
            and calls[-1]["node"]=="connect","unexpected composition")
    (plan,repeated), = blocks.propose(order,ready)
    require(repeated==book["current"]==final["text"],"different installation")
    provider,target = plan["provider"],plan["target"]
    require(old["units"][target]==ready["units"][target] and
            ready["units"][provider]==final["units"][provider],"different change")
    products = {}
    for key,item in (("old",old),("new",ready)):
        for treatment,consumer in (("before",old),("after",final)):
            text = content(workshop.combine(item,target,consumer["units"][target]),order)
            products[key+"-"+treatment] = dict(text=text,screen=instruments.incident(order,text))
            if treatment=="before":
                require(text==item["text"],"changed control")
    require(products["new-after"]["text"]==repeated,"different product")
    meter,rows,seen = Counter(),{},[]
    cell = SimpleNamespace(style="adapt",mode="isolateunit",inference_limits=allocation(ARM),totals=meter)

    def exercise(text):
        n = meter["tools"]
        if n<3:
            require(text==book["attempts"][n]["text"],"different prefix")
            screen = book["attempts"][n]["screen"]
        else:
            screen = instruments.incident(order,text)
        meter.update(tools=1)
        seen.append(text)
        return screen

    def infer(node,role,msg,maximum):
        i = meter["calls"]
        seed = 71+i
        require(role=="L1" and maximum==1600,"new production contract")
        if i<2:
            saved = calls[i]
            require((saved["message"],saved["node"],saved["seed"],saved["maximum"])==
                    (msg,node,seed,maximum),"changed request")
            reply = saved["response"]
        else:
            require(2<=i<5 and node=="retry" and seen[:3]==[initial["text"],old["text"],ready["text"]],
                    "different beginning")
            key = str(seed)
            path = root/key
            known = archive["calls"][key] if archive is not None else decode(read(path)) if path.exists() else None
            start = cpu()
            call = trial(encode(order),"follow"+key,(msg,seed),known and known["call"],
                         record_unusable=True,maximum=maximum,arm="baseunit")
            elapsed = known["cpu_ns"] if known else cpu()-start
            require(elapsed>0,"missing duration")
            rows[key] = dict(cpu_ns=elapsed,call=call)
            if not known:
                save_new(path,encode(rows[key]))
                print(key,call["input"],call["output"],flush=True)
            reply, = [e["details"]["response"] for e in call["events"] if e["event"]=="Inference"]
        meter.update(calls=1,input_tokens=reply["input"],output_tokens=reply["output"])
        return reply["text"]

    # Only bypass the hypothesis offer, not the original eligibility, repair or QA gates.
    with patch.object(composition,"plan",return_value=None):
        other = workshop.run(cell,order,infer,None,exercise)
    attempts = other["attempts"]
    require([d["selected"] for d in attempts[:3]]==[1,2,3],"different selection")
    result = dict(calls=rows,plan=plan,identical=version(repeated),products=products,
                  trials=[dict(text=d["text"],screen=d["screen"],selected=d["selected"],
                               target=d["plan"]["target"]) for d in attempts[3:]],stop=other["stop"])
    require(archive is None or result==archive,"different replay")
    return result


def assess(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    order,_,_ = receipts(ROOT,ARM,"q1")
    bank = snapshot(private/"e213/exam",decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q1.exam.json"])
    def score(text):
        ids = outcomes(order,text,cases)
        if ids is None:
            return
        counts,offset = {},0
        for a in order["api"]:
            name = a["name"]
            end = offset+len(cases[name])
            counts[name] = sum(offset<i<=end for i in ids)
            offset = end
        return counts
    return dict(products={k:score(p["text"]) for k,p in data["products"].items()},
                trials=[score(t["text"]) for t in data["trials"]])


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
            data = assess(data,Path(args[0]))
        sys.stdout.buffer.write(encode(data))
