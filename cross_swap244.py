"""Diagnostic only. Exchange publicly ready siblings within one completed order."""
from pathlib import Path
import sys
from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import branching,conditions,construct,instruments,interventions
from cpe.studio.work import content
from cross_conditions242 import attach,trial
from cross_supply243 import opportunities


def pairs():
    group = [r for r in opportunities() if r[0].startswith("e243-q2-")]
    a,b = group
    for receiver,donor in ((a,b),(b,a)):
        key,order,current,name,call,_ = receiver
        other,match,base,target,_,_ = donor
        require(order==match and name==target and key!=other,"different task")
        provider,units,source = conditions.reference(base,construct.frontier(order,base))
        require(units==[provider] and provider!=name,"unexpected dependencies")
        text = content(interventions.transfer(order,current,base,units),order)
        screen = instruments.incident(order,text)
        trace = branching.trace(order,screen)
        require(trace["conditions"]==current["trace"]["conditions"],"changed public baseline")
        draft = dict(text=text,screen=screen,trace=trace,units=branching.files(text,trace["calls"]))
        require(draft["units"][name]==current["units"][name]
                and conditions.reference(draft,construct.frontier(order,draft))==(provider,units,source),
                "not a single provider change")
        yield key,order,draft,name,call,other,source


def run(folder,old=None):
    controls = decode(read(Path("records/e243/supply.json")))
    out = {}
    for key,order,draft,target,call,other,source in pairs():
        plain = branching.instructions(order,plan=dict(route="local",target=target))
        plain["start"] = "def "+target+"(xs):\n"
        plain["text"] += "\nOnly the function body remains to be completed. No other definitions."
        msg = conditions.example(plain,source,"source")
        require(version(msg)==controls[other]["rows"]["source"]["message"] and
                version(plain)==controls[key]["rows"]["plain"]["message"],"different commission")
        def assemble(raw):
            return attach(order,draft,target,call,raw)
        path = folder/key
        prior = old[key] if old is not None else decode(read(path)) if path.exists() else None
        if old is not None or path.exists():
            require(isinstance(prior,dict) and isinstance(prior.get("record"),dict)
                    and prior["record"].get("events"),"missing diagnostic")
        start = cpu()
        data = trial(encode(order),key,(msg,call["seed"]),prior and prior["record"],
                     record_unusable=True,maximum=1600,assemble=assemble,arm="baseunit")
        elapsed = prior["cpu_ns"] if prior else cpu()-start
        def unit(record):
            return branching.files(record["product"],record["public"].get("layout",{})).get(target)
        observed = unit(data)
        entry = dict(record=data,cpu_ns=elapsed,installed=version(draft["text"]),supplier=other,
                     message=version(msg),public=draft["screen"],same_target={
                         name:observed==unit(controls[name]["rows"]["source"]["record"]) if observed else None
                         for name in (key,other)})
        out[key] = entry
        if prior is None:
            save_new(path,encode(entry))
            print(key,flush=True)
    require(old is None or encode(out)==encode(old),"different exchanged products")
    return out


def assess(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    pins = decode(read(Path("records/e243/results.json")))["criteria"]
    bank = decode(snapshot(private/"e243/exam",pins)["q2.exam.json"])
    grades = {}
    for key,order,draft,*_ in pairs():
        a = outcomes(order,draft["text"],bank)
        b = outcomes(order,rows[key]["record"]["product"],bank)
        grades[key] = dict(baseline=len(a) if a is not None else None,after=len(b) if b is not None else None)
    return grades


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    folder = Path(path)
    if action=="run":
        folder.mkdir(exist_ok=True)
        save_new(folder/"swap.json",encode(run(folder)))
    else:
        data = decode(read(folder))
        require(action in ("check","assess") and isinstance(data,dict),"no recording")
        checked = run(folder.parent,data)
        sys.stdout.buffer.write(encode(checked if action=="check" else assess(checked,Path(args[0]))))
