"""Post-close assisted comparisons. No new use of acceptance examples for hypothesis selection."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require,version
from cpe.studio import components,instruments,workshop
from cpe.studio.work import content
from cross_pair264 import public,results
from study_outcome import receipts

ROOT = Path("records/e265")


def study(exam=None):
    o,m,c = receipts(ROOT,"baseobserveb","q1")
    ref,_,control = receipts(ROOT,"basepairworkb","q1")
    held = m["attempts"][1]
    a = o["api"][0]
    unit = dict(o,api=[a])
    call = control[1]
    msg = components.commission(o,a["name"],"")
    require(o==ref and held["plan"]["route"]=="exposure" and held["calls"]==1 and
            held["trace"]["passed"]==[5,6,7,8] and call["message"]==msg and
            call["node"]=="piece" and call["maximum"]==900 and call["seed"]==84==c[1]["seed"]
            and c[1]["device"]==call["device"] and c[1]["node"]=="retry","different opportunity")
    source = content(msg["start"]+call["response"]["text"],unit)
    check = instruments.incident(unit,source)
    require(check["verdict"]=="Pass","unsupported supplier")
    text = content(workshop.combine(held,a["name"],source),o)
    join = dict(recovered=held["text"],connected=text)
    earlier,book,_ = receipts(ROOT,"baseobservea","q1")
    last = book["attempts"][-1]
    require(o==earlier and last["calls"]==5 and last["plan"]["route"]=="exposure","different base")
    original = last["text"]
    use = "digit + digit"
    first,middle,tail = original.split(use)
    updated = "1 + digit"
    series = dict(base=original,A=first+updated+middle+use+tail,
                  B=first+use+middle+updated+tail,AB=first+updated+middle+updated+tail)
    if not exam:
        return dict(alternative=dict(slot=2,call=version(call),source=version(source),screen=check,
                                     **public(o,join)),changes=public(o,series))
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    tests = decode(snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])["q1.exam.json"])
    rows = {}
    for k,versions in (("alternative",join),("changes",series)):
        hits = {name:outcomes(o,body,tests) for name,body in versions.items()}
        rows[k] = dict(total=results(hits))
        i = 1
        for a in o["api"]:
            j = i+len(tests[a["name"]])
            rows[k][a["name"]] = results({n:s & set(range(i,j)) for n,s in hits.items()})
            i = j
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]) if sys.argv[1:] else None)))
