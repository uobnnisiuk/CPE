"""Post-seal diagnostic. Researcher chooses a cumulative interpretation and a zero case."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import pool,salvage
from study_outcome import receipts
from study_positions236 import observed
from study_recovery230 import evaluate


def observe(order,draft):
    first,last = order["api"]
    if not salvage.observed(draft) or pool.complete(draft)!={first["name"]}:
        return
    failures = dict(draft["screen"].get("failures",[]))
    table = {}
    n = len(first["tests"])
    for j,(a,b) in enumerate(zip(first["tests"],last["tests"],strict=True),n+1):
        require(a["args"]==b["args"],"different input order")
        actual = observed(failures[j]) if j in failures else b["expected"]
        if actual is None:
            return
        for h,y,v in zip(a["expected"],b["expected"],actual,strict=True):
            if table.setdefault(h,(y,v))!=(y,v):
                return
    if 1 not in table or len(table)<3 or min(table)<1:
        return
    goal,initial = table[1]
    matching = [h for h,(y,v) in table.items() if h!=1 and v-initial==y-goal]
    return dict(step=draft["number"],first=initial,requested=goal,
                matched=sorted(matching),levels=len(table),usable=len(matching)==len(table)-1)


def assembled(order,draft,bias,guard):
    p,q = [a["name"] for a in order["api"]]
    require(set(draft["units"])=={p,q} and not draft["trace"]["calls"][p]["uses"]
            and "part_1" not in draft["text"],"not separable")
    prior = draft["units"][q]
    require(prior.count(q)==1 and prior.startswith(f"def {q}(xs):"),"not a direct rename")
    helper = prior.replace(q,"part_1",1)
    body = (f"[(v + ({bias})) if n > 0 else v for n,v in zip({p}(xs),part_1(xs))]"
            if guard else f"[v + ({bias}) for v in part_1(xs)]")
    return draft["units"][p]+"\n"+helper+f"\ndef {q}(xs):\n    return "+body+"\n"


def study():
    root = Path("records/e239")
    rows,products,versions = {},{},{}
    for b in "ab":
        for method in ("unit","alone"):
            mode = "base"+method+b
            order,book,_ = receipts(root,mode,"q1")
            steps = book["attempts"]
            row = rows[mode] = dict(final=steps[-1]["selected"],evidence=[],choices={})
            receiver = witness = None
            for d in steps:
                test = observe(order,d)
                if not test:
                    continue
                row["evidence"].append(test)
                if test["usable"] and not receiver:
                    receiver = test
                if test["first"]==test["requested"] and not witness:
                    witness = test
            if not receiver:
                continue
            def try_it(label,supplier,guard):
                candidate = steps[receiver["step"]-1]
                at = max(receiver["step"],supplier["step"] if supplier else 0)
                value = supplier["first"] if supplier else receiver["requested"]
                delta = value-receiver["first"]
                text = assembled(order,candidate,delta,guard)
                pin = version(text)
                if pin not in versions:
                    trial = evaluate(order,text)
                    require(salvage.observed(trial),"incomplete proposal")
                    products[pin] = dict(public=trial["trace"]["passed"],text=text)
                    versions[pin] = text
                row["choices"][label] = dict(product=pin,recipient=receiver["step"],
                    donor=supplier and supplier["step"],after=at,calls=steps[at-1]["calls"],
                    still_held=steps[at-1]["selected"]==receiver["step"],
                    preserved_until_end=row["final"]==receiver["step"],offset=delta)
            try_it("from_public",None,True)
            try_it("also_at_zero",None,False)
            if witness:
                try_it("from_history",witness,True)
    return dict(rows=rows,products=products),order,versions


def survey(root,exam):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    public,order,versions = study()
    require(encode(public)==read(root/"increment.json"),"changed proposal")
    pins = decode(read(root/"results.json"))["criteria"]
    tests = decode(snapshot(exam,pins)["q1.exam.json"])
    cache = {}
    def measure(text):
        if text not in cache:
            cache[text] = outcomes(order,text,tests)
        return cache[text]

    def oracle(stock):
        used = ribbons = n = 0
        while used+(n+1)**2<=stock:
            n += 1
            used += n*n
            ribbons += sum(i in (0,n-1) or j in (0,n-1) for i in range(n) for j in range(n))
        return n,ribbons
    table = list(map(oracle,range(1000)))
    probes = {a["name"]:[dict(args=[xs],expected=[table[x][j] for x in xs])
              for xs in [[]]+[[i] for i in range(1000)]] for j,a in enumerate(order["api"])}
    sizes,rows = {},{}
    for pin,text in versions.items():
        extra = set()
        # Respect the unmodified instruction budget for each extra observation.
        for start in range(0,1001,64):
            batch = {k:seq[start:start+64] for k,seq in probes.items()}
            n = len(next(iter(batch.values())))
            results = outcomes(order,text,batch)
            require(results is not None,"unobserved coverage block")
            extra.update(j*1001+start+i for j in range(2) for i in range(1,n+1)
                         if j*n+i not in results)
        sizes[pin] = dict(passed=len(measure(text)),extra_lists=1001,extra_failures=sorted(extra))
    for mode,trial in public["rows"].items():
        _,book,_ = receipts(root,mode,"q1")
        row = rows[mode] = {}
        for method,p in trial["choices"].items():
            earlier = [measure(d["text"]) if salvage.observed(d) else None
                       for d in book["attempts"][:p["after"]]]
            history = set().union(*(v for v in earlier if v is not None))
            result = measure(versions[p["product"]])
            row[method] = dict(unobserved=earlier.count(None),observed_union=len(history),
                    obtained=len(result),gain=len(result-history),loss=len(history-result))
    return dict(products=sizes,rows=rows)


if __name__=="__main__":
    report = survey(Path("records/e239"),Path(sys.argv[1])) if sys.argv[1:] else study()[0]
    sys.stdout.buffer.write(encode(report))
