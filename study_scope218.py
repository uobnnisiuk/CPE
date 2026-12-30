"""After sealing only. Researcher-specified changes to scope, timing and consumers."""
from itertools import batched, product
from pathlib import Path
import sys
from textwrap import dedent, indent

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, instruments, linked_worker
from study_outcome import receipts

ROOT = Path("records/e218")
LAP,BADGE = "lap_log","badge_order"


def sample(text,inputs):
    answers = []
    for group in batched(inputs,8):
        result = linked_worker.sample(text,dict(names=[LAP,BADGE],probes=list(group)))
        require(result is not None and len(result)==len(group),"incomplete measurement")
        answers.extend(result)
    return answers


def conflict(o,d):
    """Insert a different owner's event. Check that no immediate report gave it away."""
    tests = next(a["tests"] for a in o["api"] if a["name"]==BADGE)
    alphabet = sorted({x for t in tests for x in t["args"][0]})
    for t in tests:
        xs, = t["args"]
        target = t["expected"]
        if not target or len(xs)>=20 or len({x%10 for x in xs})!=1:
            continue
        original = sample(d["text"],[xs])[0][BADGE]
        if original!=target:
            continue
        changes = [(i,x,xs[:i]+[x]+xs[i:]) for i in range(1,len(xs))
                   for x in alphabet if x%10!=xs[0]%10]
        values = sample(d["text"],[case for _,_,case in changes])
        for (i,x,case),result in zip(changes,values,strict=True):
            if result[BADGE]==target:
                continue
            pairs = [(xs[:n],case[:n+1]) for n in range(i,len(xs)+1)]
            outputs = sample(d["text"],[seq for pair in pairs for seq in pair])
            series = [[a[BADGE],b[BADGE]] for a,b in batched(outputs,2)]
            if series[0][0]==series[0][1]:
                return dict(original=xs,expected=target,after=i,extra=x,modified=case,
                            pairs=series,delay=next(j for j,(a,b) in enumerate(series) if a!=b),
                            changed=sum(row[BADGE]!=target for row in values),compared=len(values))
    raise ValueError("no delayed witness")


def reuse(donor):
    """Use the existing per-lap counter and first occurrence order."""
    lines = donor["units"][BADGE].splitlines()
    i, = [n for n,line in enumerate(lines) if line.lstrip().startswith("lap_count[bib] = ")]
    body = indent(dedent("\n".join(lines[i:-1])),"        ")
    return "\n".join([lines[0],lines[1],lines[3],"    for bib in lap_log(xs):",
                      "        if not bib: continue",body,lines[-1],""])


def wrap(old,split,defer):
    code = """def lap_log(xs):
    windows = {}
    out = []
    for scan in xs:
        bib = scan % 10
        key = """+("bib" if split else "0")+"""
        if key not in windows:
            windows[key] = []
        entries = windows[key]
"""
    if defer:
        code += """        if scan // 10 == 3:
            out.append(bib if part_1(entries) else 0)
            windows[key] = []
        else:
            entries.append(scan)
            out.append(0)
"""
    else:
        code += """        size = len(part_1(entries))
        entries.append(scan)
        now = part_1(entries)
        out.append(now[-1] if len(now) > size else 0)
"""
    return old.replace("def lap_log(","def part_1(",1).rstrip()+"\n\n"+code+"    return out\n"


def collect():
    source = {}
    for block in "ab":
        o,b,_ = receipts(ROOT,"baseunit"+block,"q1")
        d = b["attempts"][b["attempts"][-1]["selected"]-1]
        source[block] = d
    consumer = reuse(source["b"])
    report = {}
    for block,d in source.items():
        witness = conflict(o,d)
        edits = {}
        for flags in product((0,1),repeat=3):
            split,defer,connect = flags
            text = wrap(d["units"][LAP],split,defer)+"\n"+(consumer if connect else d["units"][BADGE])
            screen = instruments.incident(o,text)
            view = branching.trace(o,screen)
            require(view["calls"] and all(t["result"]!="unobserved" for t in view["conditions"]),
                    "not fully inspected")
            pair = sample(text,[witness["original"],witness["modified"]])
            edits["".join(map(str,flags))] = dict(text=text,public=view["passed"],witness=pair)
        report[block] = dict(source=version(d["text"]),witness=witness,variants=edits)
    return report


def assess(rows,exam):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    o,_,_ = receipts(ROOT,"baseunitb","q1")
    cases = decode(snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])["q1.exam.json"])
    require([a["name"] for a in o["api"]]==[LAP,BADGE] and len(cases[LAP])==len(cases[BADGE])==24,
            "exam shape")
    def score(text):
        ids = outcomes(o,text,cases)
        require(ids is not None,"incomplete test")
        lap = sum(i<=24 for i in ids)
        return dict(laps=lap,badges=len(ids)-lap,total=len(ids))
    return {k:{n:score(e["text"]) for n,e in row["variants"].items()} for k,row in rows.items()}


if __name__=="__main__":
    data = collect()
    if len(sys.argv)>1:
        require(encode(data)==read(ROOT/"scope.json"),"unbound edits")
        data = assess(data,Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(data))
