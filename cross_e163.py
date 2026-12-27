"""Frozen E162 retry, one call per arm; never substitute a draft or change an order."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, save_new, version
from cpe.studio import branching, construct, workshop
from cpe.studio.work import content
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts

ROOT = Path("records/e162")
BODY = "\nOnly the function body remains to be completed. No other definitions."


def conditions():
    order,original,calls = receipts(ROOT,"observedpair","j1")
    other,baseline,blind = receipts(ROOT,"planonly","j1")
    for m in ("observedpair","planonly"):
        require(digest(read(ROOT/(m+".zip")))==decode(read(ROOT/"results.json"))["archives"][m],
                "different archive")
    base = original["attempts"][8]
    fixed = calls[13]["message"]
    require(order==other and base["text"]==baseline["attempts"][8]["text"] and
            calls[13]["node"]==blind[13]["node"]=="retry" and
            calls[13]["maximum"]==blind[13]["maximum"]==1600 and
            calls[13]["seed"]==blind[13]["seed"]==84,"unmatched call")
    unit = original["attempts"][9]["plan"]["target"]
    prefix = branching.instructions(order, plan=dict(route="local",target=unit))["text"]
    def open_scope(msg):
        require(msg["text"].startswith(prefix) and msg["text"].endswith(BODY)
                and msg["start"]=="def "+unit+"(xs):\n","different contract")
        packet = msg["text"][len(prefix):-len(BODY)]
        result = branching.instructions(order,plan=dict(route="replan"))
        result["text"] += packet + ("\nThe observations describe this code, not guaranteed answers. "
                                   "If the cause is elsewhere, change the repair scope now.")
        return result
    visible = open_scope(fixed)
    hidden = open_scope(blind[13]["message"])
    require(visible["text"].partition('"runs":[')[0]==hidden["text"].partition('"runs":[')[0]
            and '"runs":[]' in hidden["text"] and '"observed":' in visible["text"],"not paired")
    return order,base,unit,{"fixed":fixed,"open":visible,"open_without_rows":hidden}


def sample(prior=None, *, produce=False):
    require(produce==(prior is None),"offline only")
    order,base,unit,messages = conditions()
    rows = {}
    for name,msg in messages.items():
        def assemble(raw):
            if name=="fixed":
                head=msg["start"]
                src=content(raw if raw.lstrip().startswith(head.rstrip()) else head+raw,order)
                target=unit
            else:
                src=content(raw,order)
                target=construct.repair_scope(order,base,src)
                require(target is not None,"unusable draft")
            return content(workshop.combine(base,target,src) if target else src,order)
        recorded = None if produce else prior[name]
        require(produce or isinstance(recorded,dict),"missing recording")
        rows[name] = trial(encode(order),name,(msg,84),recorded,maximum=1600,
                           record_unusable=True,assemble=assemble)
        if produce:
            print(name,"finished",flush=True)
    return rows


def report(rows,exam):
    order,original,_ = receipts(ROOT,"observedpair","j1")
    cases = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"]) if exam else None
    result = {}
    for mode,row in rows.items():
        text = row["product"]
        layout = row["public"].get("layout",{})
        units = branching.files(text,layout) if layout else {}
        old = original["attempts"][8]["units"]
        item = dict(product=version(text),same_as_old_retry=text==original["attempts"][9]["text"],
                    changed=sorted(k for k in units.keys()|old.keys() if old.get(k)!=units.get(k)) if units else None,
                    public_passed=branching.trace(order,row["public"])["passed"] if text else None)
        if exam:
            item["technical"] = evaluate(order,text,decode(cases["j1.exam.json"]))
        result[mode] = item
    return result


if __name__=="__main__":
    cmd,path,*args = sys.argv[1:]
    path = Path(path)
    if cmd=="generate":
        require(not args and not path.exists(),"no additional inputs")
        save_new(path,encode(sample(produce=True)))
    elif cmd=="grade":
        rows=decode(read(path))
        require(sample(rows)==rows,"record mismatch")
        save_new(Path(args[1]),encode(dict(rows=rows,results=report(rows,Path(args[0])))))
    else:
        require(cmd=="check","command")
        data=decode(read(path))
        rows=data["rows"]
        require(sample(rows)==rows,"cannot replay")
        expected=report(rows,Path(args[0]) if args else None)
        for name,fields in expected.items():
            require(all(data["results"][name][k]==v for k,v in fields.items()),"assessment drift")
        sys.stdout.buffer.write(encode(data))
