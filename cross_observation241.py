"""Post-freeze E240 ablation. Remove the entire question; preserve the observation."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,save_new
from cpe.studio import branching,reframe
from cross_history236 import single
from cross_question240 import conditions


def run(folder,old=None):
    answers = {}
    for era,key,b,order,seed,first,*_ in conditions():
        issue = first["trace"]["issue"][0]
        plain = branching.instructions(order)
        method = reframe.question(order)
        full = reframe.question(order,issue)
        suffix = method["text"][len(plain["text"]):]
        require(suffix and full["text"].endswith(suffix),"question boundary")
        msg = dict(full,text=full["text"][:-len(suffix)])
        require(msg["text"].startswith(plain["text"]+"\nOne earlier public observation"),
                "wrong observation boundary")
        name = "-".join((era,key,b))
        answers[name] = single(folder,old,name,order,msg,seed)
    result = dict(calls=answers)
    require(old is None or encode(result)==encode(old),"changed ablation")
    return result


def assess(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = {}
    for era,key,b,order,*_ in conditions():
        name = "-".join((era,key,b))
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        cases = decode(snapshot(private/era/"exam",pins)[key+".exam.json"])
        trial = data["calls"][name]["record"]
        passed = outcomes(order,trial["product"],cases)
        rows[name] = dict(public=len(branching.trace(order,trial["public"])["passed"]),
                          independent=None if passed is None else len(passed))
    return rows


if __name__=="__main__":
    action,target,*args = sys.argv[1:]
    p = Path(target)
    if action=="run":
        p.mkdir(exist_ok=True)
        save_new(p/"observation.json",encode(run(p)))
    else:
        require(action in ("check","assess"),"unknown action")
        data = decode(read(p))
        result = run(p.parent,data) if action=="check" else assess(data,Path(args[0]))
        sys.stdout.buffer.write(encode(result))
