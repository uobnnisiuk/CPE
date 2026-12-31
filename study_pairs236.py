"""Diagnostic only. Hold the receiver fixed. No inference or dispatch."""
from pathlib import Path
import sys

from cpe.plant import Halt,decode,digest,encode,read,require,version
from cpe.studio import contextual,salvage
from cpe.studio.work import content
from study_context235 import cases,receipts
from study_recovery230 import evaluate


def trials(root,mode,key,meta):
    order,book,calls = receipts(root,mode,key)
    require(book and calls and len(calls)<=5 and
            digest(read(root/(mode+".zip")))==meta["archives"][mode],"not paired")
    drafts = book["attempts"]
    require(book["current"]==drafts[drafts[-1]["selected"]-1]["text"],"wrong recipient")
    return order,drafts


def compare(order,drafts,past,cache):
    base = drafts[drafts[-1]["selected"]-1]
    row = dict(base=base["number"],product=version(base["text"]),steps=[])
    if not salvage.observed(base) or base["screen"]["verdict"]=="Pass":
        row["skip"] = "unobserved" if not salvage.observed(base) else "public pass"
        return row,[]
    sources = [d for d in past if d["text"]!=base["text"]]
    seen = {d["text"] for d in drafts+past}
    before = set(base["trace"]["passed"])
    fresh = []
    def check(method,record):
        donor,edit,text = record
        if text not in cache:
            cache[text] = evaluate(order,text)
        hit = cache[text]
        after = set(hit["trace"]["passed"])
        row["steps"].append(dict(method=method,donor=donor["number"],edit=edit,
                product=version(text),observed=salvage.observed(hit),
                gained=sorted(after-before),lost=sorted(before-after),
                passed=sorted(after),full=len(after)==len(base["trace"]["conditions"])))
        fresh.append(text)

    reasons,change = contextual.match(order,base,sources,seen)
    row["inspection"] = reasons
    if change:
        check("contextual",change)
    for method in (salvage.joins,salvage.rebind):
        for d in reversed(sources):
            if not salvage.observed(d):
                continue
            for edit,raw in method(order,base,d):
                try:
                    text = content(raw,order)
                except Halt as exc:
                    if str(exc)!="unusable draft":
                        raise
                    continue
                if text not in seen:
                    check(method.__name__,(d,edit,text))
                    break
            else:
                continue
            break
    return row,fresh


def study(names):
    rows,material = {},{}
    for name in names:
        era,unit,key = name.split("/")
        alone = unit.replace("unit","alone")
        root = Path("records")/era
        if not (root/(alone+".zip")).exists():
            require(era!="e236","missing control")
            continue
        meta = decode(read(root/"results.json"))
        order,a = trials(root,unit,key,meta)
        other,b = trials(root,alone,key,meta)
        require(order==other and order["linkage"]=="dag/1","different orders")
        cache = {}
        r = rows[name] = {}
        for target,drafts in (("unit",a),("alone",b)):
            for source,past in (("unit",a),("alone",b)):
                label = target+" from "+source
                row,proposals = compare(order,drafts,past,cache)
                r[label] = row
                if proposals:
                    material[name+"/"+label] = order,drafts,past,proposals
        r["checks"] = len(cache)
    return dict(rows=rows),material


def score(material,exams):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = {}
    for name,(order,drafts,past,proposals) in material.items():
        era,_,key,_ = name.split("/")
        pins = decode(read(Path("records")/era/"results.json"))["criteria"]
        tests = decode(snapshot(exams/era/"exam",pins)[key+".exam.json"])
        visible = {d["text"] for d in drafts+past if salvage.observed(d)}
        hits = {text:outcomes(order,text,tests) for text in visible}
        require(None not in hits.values(),"missing receiver observations")
        union = set.union(*hits.values())
        base = hits[drafts[drafts[-1]["selected"]-1]["text"]]
        steps = []
        for text in proposals:
            result = outcomes(order,text,tests)
            steps.append(None if result is None else dict(count=len(result),
                         gain=len(result-base),loss=len(base-result),
                         new=len(result-union),missing=len(union-result)))
        rows[name] = dict(base=len(base),union=len(union),steps=steps)
    return rows


if __name__=="__main__":
    names = [*cases(),*(f"e236/baseunit{b}/q{q}" for b in "ab" for q in "12")]
    report,material = study(names)
    require(len(report["rows"])==24,"missing controls")
    if sys.argv[1:]:
        pin,root = map(Path,sys.argv[1:])
        require(read(pin)==encode(report),"changed comparison")
        report = score(material,root)
    sys.stdout.buffer.write(encode(report))
