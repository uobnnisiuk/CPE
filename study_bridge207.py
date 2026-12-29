"""Reproduce public-only proposals before measuring them independently."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, bridge, instruments, projection, shape, workshop
from cpe.studio.work import content
from cross_projection207 import eligible
from study_relations205 import material, selected


def plans():
    rows = {}
    for label,order,d,job,*_ in eligible():
        era,key,suffix = label.split("-")
        _,book = material(int(era[1:]),key,suffix,None)
        row = rows[label] = dict(order=version(order))
        def exercise(base,body,edit):
            product = content(workshop.combine(base,edit["target"],body),order)
            screen = instruments.incident(order,product)
            return dict(parent=base["number"],source=version(base["text"]),text=product,edit=edit,
                        public=branching.trace(order,screen)["passed"],before=base["trace"]["passed"])
        if job:
            edit = projection.match(job)
            row["filter"] = None
            if edit:
                body = projection.render(edit)
                row["filter"] = exercise(d,body,edit)
                blank = body.replace("history = "+job["provider"]+"(xs)","history = [0]*len(xs)")
                row["ablation"] = exercise(d,blank,dict(edit,kind="ablation"))
        if book:
            current = selected(book)
            fix = shape.flatten(order,current)
            if fix:
                row["shape"] = exercise(current,fix[1],dict(fix[0],kind="shape"))
    return rows


def score(path,private):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    rows = decode(read(path))
    require(rows==plans(),"public plans drift")
    results = {}
    for label,row in rows.items():
        era,key,suffix = label.split("-")
        order,book = material(int(era[1:]),key,suffix,None)
        bank = snapshot(private/era/"exam",decode(read(Path("records")/era/"results.json"))["criteria"])
        tests = decode(bank[key+".exam.json"])
        def hits(text):
            passed = outcomes(order,text,tests)
            return len(passed) if passed is not None else None
        results[label] = {k:dict(parent=hits(book[r["parent"]-1]["text"]),proposal=hits(r["text"]),
                                 total=sum(map(len,tests.values())))
                          for k,r in row.items() if k!="order" and r}
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(score(*map(Path,sys.argv[1:])) if sys.argv[1:] else plans()))
