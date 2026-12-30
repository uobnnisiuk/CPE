"""Timing diagnostic. Shift the first blind reference one seed, without showing any draft."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import branching, components, experience, instruments, reference
from cross_e108 import trial
from cross_early222 import skipped, score

ROOT = Path("records/e222")


def compare(prior=None):
    order,seed = skipped(ROOT)
    a,b = order["api"]
    name = a["name"]
    row = decode(read(ROOT/"early.json"))["models"][name]["base"+str(seed+1)+"B"]
    msg = experience.advise(experience.rechecked(order),reference.question(order,name))
    require([e["details"]["message"] for e in row["call"]["events"]
             if e["event"]=="Inference"]==[msg],"prompt drift")
    call = trial(encode(order),"early",(msg,seed),prior["call"] if prior else None,
                 arm="baseunit",maximum=900,assemble=lambda _:"")
    text, = [e["details"]["response"]["text"] for e in call["events"] if e["event"]=="Inference"]
    source = msg["start"]+text

    def observe(files,entry,xs,private):
        from cpe.studio.lab_worker import run
        return run(files,entry,xs,trace=False),None

    products,checks = {},{}
    for key,body in (("first",source),("reserved",row["spec"])):
        outcome,checked,_,witness = reference.measure(body,name,a["tests"],observe)
        checks[key] = dict(spec=body,checked=checked,outcome=outcome,witness=witness)
        if outcome!="consistent":
            continue
        choice = components.consumer(order,name,b["name"])
        if choice:
            product = body+"\n"+choice[1]
            report = branching.trace(order,instruments.incident(order,product))
            products[key] = dict(source=product,public=report["passed"],options=choice[0])
    result = dict(call=call,models={name:checks,b["name"]:{}},products=products)
    require(not prior or encode(result)==encode(prior),"replay")
    return result


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    if action=="run":
        save_new(Path(path),encode(compare()))
    else:
        require(action in ("check","assess"),"mode")
        prior = decode(read(Path(path)))
        require(type(prior) is dict and type(prior.get("call")) is dict,"recording")
        result = compare(prior)
        if action=="assess":
            result = score(ROOT,result,Path(args[0]))
        sys.stdout.buffer.write(encode(result))
