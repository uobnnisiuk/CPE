"""Known histories. Hold all 4B outputs fixed, change only scope, then test guard substitutions."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, instruments, intervals, salvage, workshop
from cpe.studio.work import content
from study_relations205 import material, selected


def plans():
    rows = {}
    for key in ("q1","q2","q3"):
        for suffix in ("a","b"):
            order,book = material(208,key,suffix,None)
            current = selected(book)
            row = rows[key+suffix] = dict(current=current["number"],before=version(current["text"]),
                    public=current["trace"]["passed"],variants=[])
            choice = next(salvage.options(order,book,span=True),None)
            if not choice:
                continue
            plan,text = choice
            row["plan"] = plan
            edit = plan["edit"]
            if edit["kind"]!="interval":
                continue
            donor = book[plan["inputs"][0]-1]
            for guard in edit["guards"]:
                body = intervals.render(dict(edit,guard=guard))
                product = content(workshop.combine(donor,edit["target"],body),order)
                if guard==edit["guard"]:
                    require(product==text,"changed hypothesis")
                screen = instruments.incident(order,product)
                row["variants"].append(dict(guard=guard,text=product,
                    public=branching.trace(order,screen)["passed"]))
    return rows


def score(path,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = decode(read(path))
    require(rows==plans(),"probe drift")
    tests = snapshot(private/"e208/exam",decode(read(Path("records/e208/results.json")))["criteria"])
    results = {}
    for label,row in rows.items():
        order,book = material(208,label[:-1],label[-1],None)
        cases = decode(tests[label[:-1]+".exam.json"])
        def hits(text):
            result = outcomes(order,text,cases)
            return None if result is None else len(result)
        results[label] = dict(held=hits(selected(book)["text"]),total=sum(map(len,cases.values())),
            proposals=[hits(v["text"]) for v in row["variants"]])
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(score(*map(Path,sys.argv[1:])) if len(sys.argv)>1 else plans()))
