"""Post-seal diagnostic. Hold the production trajectory fixed until the end."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode,digest,encode,read,require,version
from cpe.studio import pool,salvage
from cpe.studio.work import content
from study_outcome import receipts
from study_recovery230 import evaluate


def compare(order,book,limit):
    names = {a["name"] for a in order["api"]}
    prior = book["attempts"]
    retained = prior[prior[-1]["selected"]-1]
    full = lambda d: salvage.observed(d) and pool.complete(d)==names
    extra,tests = [],[]
    seen = {d["text"] for d in prior}

    def test(text,parents,edit):
        result = evaluate(order,text)
        require(result["text"] not in seen,"duplicate material")
        seen.add(result["text"])
        extra.append(result)
        tests.append(dict(inputs=parents,edit=edit,product=version(result["text"]),
                          public=result["trace"]["passed"],observed=salvage.observed(result),
                          complete=sorted(pool.complete(result))))
        return full(result)

    if full(retained):
        return tests,extra
    for d in prior:
        option = salvage.alternative(order,d,True)
        if not option or content(option[1],order) in seen:
            continue
        if test(option[1],[d["number"]],option[0]):
            return tests,extra
        if len(extra)==limit:
            break
    items = prior+extra
    for j,donor in enumerate(extra,len(prior)+1):
        if not salvage.observed(donor):
            continue
        for i in range(j-1,0,-1):
            base = items[i-1]
            if not salvage.observed(base) or pool.complete(base)|pool.complete(donor)!=names:
                continue
            for edit,source in salvage.joins(order,base,donor):
                if content(source,order) not in seen:
                    test(source,[i,j],edit)
                    return tests,extra
    return tests,extra


def study():
    names = sorted(decode(read(Path("records/e231/visibility.json")))["rows"])
    names.extend(f"e232/base{kind}{b}/q1" for kind in ("unit","alone") for b in "ab")
    rows,material,totals = {},{},{}
    for name in names:
        era,mode,key = name.split("/")
        root = Path("records")/era
        manifest = decode(read(root/"results.json"))
        require(digest(read(root/(mode+".zip")))==manifest["archives"][mode],"archive")
        order,book,_ = receipts(root,mode,key)
        drafts = book["attempts"]
        kind = mode[4:-1]
        row = rows[name] = dict(count=len(drafts),old=version(book["current"]))
        c = totals.setdefault(kind,Counter())
        c.update(runs=1)
        for label,limit in (("one",1),("two",2)):
            tests,extra = compare(order,book,limit)
            require(len(tests)<=limit+1 and len(drafts)+len(tests)<=8 and
                    manifest["arms"][mode][key]["usage"]["tools"]+len(tests)<=21,"operation limit")
            take = bool(tests and tests[-1]["observed"] and
                        len(tests[-1]["complete"])==len(order["api"]))
            row[label] = dict(steps=tests,adopted=take)
            c.update({label+"_exercised":len(tests),label+"_tried":int(bool(tests)),
                      label+"_complete":int(take)})
            if tests:
                material[name,label] = (order,book,[d["text"] for d in extra])
    return dict(totals=totals,rows=rows),material


def assess(material,root):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = {}
    for (name,label),(order,book,extra) in material.items():
        era,mode,key = name.split("/")
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        tests = decode(snapshot(root/era/"exam",pins)[key+".exam.json"])
        prior = [d["text"] for d in book["attempts"]]
        scores = {text:outcomes(order,text,tests) for text in dict.fromkeys(prior+extra)}
        old = scores[book["current"]]
        history = [scores[text] for text in prior]
        observed = [s for s in history if s is not None]
        known = set().union(*observed)
        steps = []
        for text in extra:
            s = scores[text]
            steps.append(None if s is None else dict(passed=len(s),over_observed=len(s-known),
                         not_retained=len(known-s)))
            if s is not None:
                known.update(s)
        rows.setdefault(name,{})[label] = dict(original=None if old is None else len(old),
                  total=sum(map(len,tests.values())),unobserved=len(history)-len(observed),
                  best=max(map(len,observed),default=None),union=len(set().union(*observed)),steps=steps)
    return rows


if __name__=="__main__":
    report,material = study()
    if sys.argv[1:]:
        pin,root = map(Path,sys.argv[1:])
        require(read(pin)==encode(report),"decision drift")
        report = assess(material,root)
    sys.stdout.buffer.write(encode(report))
