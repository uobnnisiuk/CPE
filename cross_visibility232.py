"""Known orders only. The observation policy has no access to post-seal scoring."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cross_accumulate229 import public, score
from cross_continue227 import branch
from study_outcome import receipts
from study_preservation229 import replay
from study_visibility232 import opportunities


def measure(order, left, right, tests):
    from study_movement153 import outcomes
    a,b = [outcomes(order,book["current"],tests) for book in (left,right)]
    delta = None if a is None or b is None else dict(gained=len(b-a),lost=len(a-b),kept=len(a&b))
    step = [score(order,book["attempts"],tests) for book in (left,right)]
    return dict(watch=step[0],refocus=step[1],delta=delta)


def run(folder, saved=None, exams=None):
    require(exams is None or type(saved) is dict,"sealed trials required")
    selection = decode(read(Path("records/e231/retention.json")))
    rows,grades = {},{}
    for k,r in sorted(selection.items()):
        if "product" not in r["watch"] or "next_request" not in r["refocus"]:
            continue
        era,mode,key = k.split("/")
        source = Path("records")/era
        order,_,calls = receipts(source,mode,key)
        holding,cost = replay(encode(order),"basewatch"+mode[-1],calls)
        require(version(holding["current"])==r["watch"]["product"],"watch changed")
        label = k.replace("/","-")
        path = folder/label
        prior = None
        if saved is not None or path.exists():
            prior = saved[label] if saved is not None else decode(read(path))
            require(type(prior) is dict and type(prior.get("run")) is dict and
                    type(prior["run"].get("events")) is list,"missing transcript")
        active = "baserefocus"+mode[-1]
        record,book = branch(active,order,calls,prior["run"] if prior else None)
        issued = [e["details"] for e in record["events"] if e["event"]=="Inference"]
        obs = opportunities(order,active,book,issued)
        anchor = r["refocus"]["matched"]
        require(len(obs["follow_up"])==1 and obs["follow_up"][0]["call"]==anchor+1 and
                version(issued[anchor]["message"])==r["refocus"]["next_request"] and
                record["from_receipt"].index(None)==anchor,"wrong commission")
        matched = []
        for i,c in enumerate(issued):
            earlier = calls[i] if i<len(calls) else None
            reused = record["from_receipt"][i] is not None
            if reused:
                require(earlier and earlier["node"]==c["node"] and
                        record["from_receipt"][i]==version(earlier),"wrong source")
            matched.append(dict(reused=reused,seed=c["seed"],
                                same_reply=earlier["response"]["text"]==c["response"]["text"]
                                if earlier and "response" in c and "response" in earlier else None))
        result = rows[label] = dict(run=record,observations=obs,matched=matched,watch=public(holding),
                                    costs=cost["costs"],refocus=public(book),
                                    same_product=book["current"]==holding["current"])
        if prior is None:
            save_new(path,encode(result))
            print(label,len(issued),record["from_receipt"].count(None),flush=True)
        else:
            require(encode(result)==encode(prior),"changed result")
        if exams:
            from studio_evidence import snapshot
            pins = decode(read(source/"results.json"))["criteria"]
            tests = decode(snapshot(exams/era/"exam",pins)[key+".exam.json"])
            grades[label] = measure(order,holding,book,tests)
    require(len(rows)==7 and (saved is None or rows==saved),"missing cases")
    return grades if exams else rows


if __name__=="__main__":
    task,where,*args = sys.argv[1:]
    path = Path(where)
    if task=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"continued.json",encode(run(path)))
    else:
        require(task in ("check","assess") and len(args)==int(task=="assess"),"input")
        saved = decode(read(path))
        require(type(saved) is dict,"missing trials")
        sys.stdout.buffer.write(encode(run(path.parent,saved,*map(Path,args))))
