"""Identify the consumer actually installed and vary its feed and possible guards after seal."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, instruments, intervals, workshop
from cpe.studio.work import content
import study_bridge208 as shared


def report(root):
    return shared.report(root,style="span",keys=["q1"])


def probe(root):
    data = report(root)
    result = {}
    for suffix in ("a","b"):
        mode = "basespan"+suffix
        row = data["orders"]["q1"]["arms"][mode]
        order,book,_ = shared.receipts(root,mode,"q1")
        drafts = shared.materials(order,book)
        out = result[mode] = []
        for receipt in row["binding"]["salvage"] or []:
            plan = receipt["plan"]
            edit = plan["edit"]
            if edit["kind"] not in ("interval","filter"):
                continue
            step = receipt["step"]
            source = drafts[step-1]["text"]
            use = "    history = "+edit["provider"]+"(xs)\n"
            require(source.count(use)==1,"ambiguous feed")
            def view(label,text):
                check = instruments.incident(order,text)
                return dict(label=label,text=text,public=branching.trace(order,check)["passed"])
            sample = dict(step=step,version=version(source),public=receipt["cases"],
                blank=view("zero feed",source.replace(use,"    history = [0]*len(xs)\n")),variants=[])
            if edit["kind"]=="interval":
                base = drafts[plan["inputs"][0]-1]
                for guard in edit["guards"]:
                    body = intervals.render(dict(edit,guard=guard))
                    text = content(workshop.combine(base,edit["target"],body),order)
                    if guard==edit["guard"]:
                        require(text==source,"selected guard")
                    sample["variants"].append(view(guard,text))
            out.append(sample)
    return result


def score(root,exam):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    rows = decode(read(root/"probe.json"))
    require(rows==probe(root),"changed proposal")
    bank = snapshot(exam,decode(read(root/"results.json"))["criteria"])
    tests = decode(bank["q1.exam.json"])
    results = {}
    for mode,entries in rows.items():
        order,book,_ = shared.receipts(root,mode,"q1")
        def hits(text):
            ids = outcomes(order,text,tests)
            return len(ids) if ids is not None else None
        results[mode] = [dict(step=r["step"],actual=hits(book["attempts"][r["step"]-1]["text"]),
                        blank=hits(r["blank"]["text"]),alternatives=[hits(a["text"]) for a in r["variants"]])
                         for r in entries]
    return results


if __name__=="__main__":
    mode,*args = sys.argv[1:]
    sys.stdout.buffer.write(encode(dict(report=report,probe=probe,score=score)[mode](*map(Path,args))))
