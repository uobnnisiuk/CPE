"""Offline prefix interventions. Freeze decisions without reading grades or tests."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, pool, salvage
from study_outcome import receipts
from study_salvage204 import screen
from study_supply204 import ORDERS


def material(era,key,suffix,live):
    mode = "baseunit"+suffix
    if era in (205,206) and live:
        root = live/mode/key
        order = decode(read(root/"input.json"))
        path = root/"runs/job"
        book = decode(read(path/"g3.json"))["material"]
        calls = [e["details"] for e in map(decode,read(path/"events.jsonl").splitlines())
                 if e["event"]=="Inference"]
    else:
        order,book,calls = receipts(Path("records")/f"e{era}",mode,key)
    if not book:
        return order,[]
    history = []
    for i,d in enumerate(book["attempts"],1):
        trace = branching.trace(order,d["screen"])
        units = branching.files(d["text"],trace["calls"])
        require(i==d["number"] and trace==d["trace"] and units==d["units"]
                and d["plan"]["route"] in ("direct","isolateunit"),"invalid history")
        history.append(dict(d,units=units,origins=[suffix]))
    if len(calls)!=len(history) or any(d["calls"]!=d["number"] for d in history):
        return order,[]
    return order,history


def selected(book):
    return book[book[-1]["selected"]-1]


def passes(item):
    return set(item["trace"]["passed"])


def solved(book):
    return selected(book)["screen"]["verdict"]=="Pass"


def contest(a,b,cut=3):
    """After a split (default 3+2) prefer a strict improvement. No grades or prompt mixing."""
    first = a[:cut]
    if solved(first):
        return first
    second = b[:5-cut]
    k = len(first)
    result = first+[dict(d,number=k+d["number"],selected=k+d["selected"]) for d in second]
    if not passes(selected(second))>passes(selected(first)):
        result[-1]["selected"] = selected(first)["number"]
    return result


def search(order,original,cache,weave=False,*,bridge=False):
    book = list(original)
    start = selected(book)
    def report(item):
        return dict(source=version(item["text"]),public=sorted(passes(item)),
                    complete=sorted(pool.complete(item)),origins=item["origins"])
    rows = []
    for _ in range(3):
        if solved(book):
            break
        choice = next(salvage.options(order,book,weave=weave,bridge=bridge),None)
        if not choice:
            break
        plan,source = choice
        if source not in cache:
            cache[source] = screen(order,source,0)
        parents = [book[i-1] for i in plan["inputs"]]
        origins = sorted({s for p in parents for s in p["origins"]})
        item = dict(cache[source],number=len(book)+1,origins=origins)
        keep = salvage.observed(item) and passes(item)>passes(selected(book))
        item["selected"] = item["number"] if keep else selected(book)["number"]
        rows.append(dict(plan=plan,inputs=[report(d) for d in parents],kept=keep,
                         outcome=report(item)))
        book.append(item)
    return dict(calls=len(original),start=report(start),checks=rows,
                final=report(selected(book)),met=solved(book))


def plans(live=None,known=False):
    results = {}
    for era,n in (ORDERS if known else {205:3}).items():
        for i in range(1,n+1):
            key = f"q{i}"
            label = f"e{era}/{key}"
            order,a = material(era,key,"a",live)
            other,b = material(era,key,"b",live)
            require(order==other,"order mismatch")
            if not a or not b:
                results[label] = None
                continue
            cache = {}
            rows = {}
            for suffix,one,two in (("a",a,b),("b",b,a)):
                early = []
                for j in range(1,len(one)):
                    trial = search(order,one[:j],cache)
                    early.append(trial)
                    if trial["met"]:
                        break
                rows[suffix] = dict(chain=search(order,one,cache),
                                    split=search(order,contest(one,two),cache),early=early)
            results[label] = dict(order=version(order),rows=rows,
                products={version(t):t for t in [*(d["text"] for d in a+b),*cache]})
    return results


def assess(path,private,known):
    from studio_evidence import snapshot,criteria
    from study_movement153 import outcomes
    data = decode(read(path))
    require(data==plans(known=known),"public reconstruction drift")
    result = {}
    for era,n in (ORDERS if known else {205:3}).items():
        source = Path(f"examples/e{era}")
        orders = {f"q{i}":read(source/f"q{i}.json") for i in range(1,n+1)}
        bank = snapshot(private/f"e{era}/exam",criteria(source,orders))
        for key,raw in orders.items():
            label = f"e{era}/{key}"
            row = data[label]
            if not row:
                result[label] = None
                continue
            order = decode(raw)
            require(version(order)==row["order"],"order drift")
            tests = decode(bank[key+".exam.json"])
            def score(text):
                passed = outcomes(order,text,tests)
                return len(passed) if passed is not None else None
            result[label] = dict(total=sum(map(len,tests.values())),
                                 hits={k:score(t) for k,t in row["products"].items()})
    return result


if __name__=="__main__":
    args = sys.argv[1:]
    known = args[0]=="known"
    require(known or args[0]=="new","unknown population")
    if len(args)==3:
        report = assess(Path(args[1]),Path(args[2]),known)
    else:
        require(len(args)==1 or len(args)==2 and not known,"unexpected inputs")
        report = plans(Path(args[1]) if len(args)==2 else None,known)
    sys.stdout.buffer.write(encode(report))
