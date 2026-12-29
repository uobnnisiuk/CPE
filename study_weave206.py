"""Identify whether an alternate provider, extra attempt, or the final connection mattered."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
import study_join205 as paired
from study_relations205 import material, contest, search
from study_pairing205 import support


def report(root):
    data = paired.baseline.report(root,styles=("unit","weave"),
        modes=["baseunita","baseweavea","baseweaveb","baseunitb"],
        keys=["q1","q2"],pairs=(("unit","weave"),),bind=paired.binding)
    for order in data["orders"].values():
        for suffix,seed in paired.baseline.SEEDS.items():
            a,b = (order["arms"][mode+suffix] for mode in ("baseunit","baseweave"))
            compare = paired.contrast(a,b)
            left,right = a["binding"],b["binding"]
            compare["same_first_four"] = all(
                left[k] is not None and right[k] is not None and left[k][:4]==right[k][:4]
                for k in ("inferences","prefix"))
            compare["changed_final_request"] = (
                len(left["inferences"])==len(right["inferences"])==5 and
                left["inferences"][4]["request"]!=right["inferences"][4]["request"])
            order["pairs"][str(seed)]["unit-weave"].update(compare)
    return data


def plans(live=None):
    result = {}
    for era,n in ((205,3),(206,2)):
        for i in range(1,n+1):
            key = f"q{i}"
            name = f"e{era}/{key}"
            origin = live if era==206 else None
            order,a = material(era,key,"a",origin)
            other,b = material(era,key,"b",origin)
            require(order==other,"order mismatch")
            if not a or not b:
                result[name] = None
                continue
            cache = {}
            rows = {}
            for suffix,one,two in (("a",a,b),("b",b,a)):
                rows[suffix] = dict(chain=search(order,one,cache,True),
                    split=search(order,contest(one,two,4),cache,True))
            result[name] = dict(order=version(order),rows=rows,
                products={version(t):t for t in [*(d["text"] for d in a+b),*cache]})
    return result


def score(path,private):
    from study_movement153 import outcomes
    from studio_evidence import snapshot,criteria
    data = decode(read(path))
    require(data==plans(),"public choices drift")
    result = {}
    for era,n in ((205,3),(206,2)):
        source = Path(f"examples/e{era}")
        orders = {f"q{i}":read(source/f"q{i}.json") for i in range(1,n+1)}
        tests = snapshot(private/f"e{era}/exam",criteria(source,orders))
        for key,raw in orders.items():
            name = f"e{era}/{key}"
            row = data[name]
            if not row:
                result[name] = None
                continue
            order = decode(raw)
            require(version(order)==row["order"],"order drift")
            cases = decode(tests[key+".exam.json"])
            def hits(code):
                seen = outcomes(order,code,cases)
                return None if seen is None else len(seen)
            result[name] = dict(total=sum(map(len,cases.values())),hits={
                k:hits(text) for k,text in row["products"].items()})
    return result


if __name__=="__main__":
    action,*args = sys.argv[1:]
    if action=="support":
        root = Path(args[0])
        answer = support(decode(read(root/"ceiling.json")),decode(read(root/"ceiling-score.json")))
    elif action=="plans":
        answer = plans(*map(Path,args))
    elif action=="score":
        answer = score(*map(Path,args))
    elif action=="report":
        answer = report(Path(args[0]))
    else:
        raise ValueError(action)
    sys.stdout.buffer.write(encode(answer))
