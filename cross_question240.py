"""Known-order comparison. Commission all public arms before any scoring."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, reframe
from cross_history236 import single
from study_outcome import receipts


def conditions():
    for era,key in [("e238","q1"),("e238","q2"),("e239","q1")]:
        for b in "ab":
            root = Path("records")/era
            order,book,calls = receipts(root,"basealone"+b,key)
            other,local,events = receipts(root,"baseunit"+b,key)
            first,direct = book["attempts"][:2]
            require(order==other and first["text"]==local["first"]
                    and events[1]["seed"]==calls[1]["seed"]==calls[0]["seed"]+1
                    and calls[1]["message"]==calls[0]["message"]==branching.instructions(order),
                    "unmatched start")
            yield era,key,b,order,calls[1]["seed"],first,direct,local["attempts"][1]


def run(folder,old=None):
    answers = {}
    for era,key,b,order,seed,first,*_ in conditions():
        modes = [("question",None),("observed",first["trace"]["issue"][0])]
        for kind,issue in (modes if b=="a" else reversed(modes)):
            name = "-".join((era,key,b,kind))
            answers[name] = single(folder,old,name,order,reframe.question(order,issue),seed)
    result = dict(calls=answers)
    require(old is None or encode(result)==encode(old),"changed archive")
    return result


def assess(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    results = {}
    for era,key,b,order,seed,first,direct,local in conditions():
        prefix = "-".join((era,key,b))
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        tests = decode(snapshot(private/era/"exam",pins)[key+".exam.json"])
        rows = results[prefix] = {}
        prior = outcomes(order,first["text"],tests)
        def score(kind,text,public):
            passed = outcomes(order,text,tests)
            row = dict(product=version(text),public=public,
                       independent=None if passed is None else len(passed))
            if passed is not None and prior is not None:
                row.update(gained=len(passed-prior),lost=len(prior-passed))
            rows[kind] = row
        for label,d in (("first",first),("direct",direct),("local",local)):
            score(label,d["text"],len(d["trace"]["passed"]))
        for kind in ("question","observed"):
            trial = data["calls"][prefix+"-"+kind]["record"]
            score(kind,trial["product"],len(branching.trace(order,trial["public"])["passed"]))
    return results


if __name__=="__main__":
    action,target,*args = sys.argv[1:]
    p = Path(target)
    if action=="run":
        p.mkdir(exist_ok=True)
        save_new(p/"questions.json",encode(run(p)))
    else:
        require(action in ("check","assess"),"unknown action")
        data = decode(read(p))
        value = run(p.parent,data) if action=="check" else assess(data,Path(args[0]))
        sys.stdout.buffer.write(encode(value))
