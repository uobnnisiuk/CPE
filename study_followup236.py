"""After closure only. Separate human connections, extra generation and existing production."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from study_movement153 import outcomes
from study_outcome import receipts
from study_receiver236 import study


def sampling(order,versions):
    # A separate derivation from G1: enumerate sampled locations and stop when they fit.
    # Explicitly count asymmetry of spare space; do not execute either product as an oracle.
    def display(w):
        return next(len(range(0,w,s)) for s in range(1,w+1) if len(range(0,w,s))<=96)
    def margin(shown):
        return max(m for m in range(97) if m+shown+m<=96)
    widths = list(range(1,2049))
    lists = [[]]+[widths[i:i+20] for i in range(0,len(widths),20)]
    rows = {}
    for label,text in versions.items():
        if not label.endswith("-combined"):
            continue
        require(text.encode()==read(Path("records/e236/diagnostic-only")/(label+".py.txt")),
                "different assisted product")
        measured = passed = 0
        for i in range(0,len(lists),4):
            cases = {k:[] for k in ("preview_widths","left_margins")}
            for xs in lists[i:i+4]:
                sizes = [display(w) for w in xs]
                cases["preview_widths"].append(dict(args=[xs],expected=sizes))
                cases["left_margins"].append(dict(args=[xs],expected=list(map(margin,sizes))))
            hits = outcomes(order,text,cases)
            if hits is not None:
                measured += sum(map(len,cases.values()))
                passed += len(hits)
        rows[label] = dict(widths=len(widths),lists=len(lists),measured=measured,passed=passed)
    return rows


def score(root,order,versions):
    from studio_evidence import snapshot
    def exam(era):
        criteria = decode(read(Path("records")/era/"results.json"))["criteria"]
        return decode(snapshot(root/era/"exam",criteria)["q1.exam.json"])
    cases = exam("e236")
    def measured(o,text,battery):
        hits = outcomes(o,text,battery)
        return None if hits is None else len(hits)
    history = decode(read(Path("records/e236/history.json")))
    totals = dict(assisted={k:measured(order,v,cases) for k,v in versions.items()},extra={})
    for label,entry in history["calls"].items():
        if label=="independent202":
            o,book,_ = receipts(Path("records/e202"),"baseunitb","q1")
            tests = exam("e202")
            if "combined" in history:
                totals["combined202"] = measured(o,history["combined"],tests)
        else:
            o,tests = order,cases
        require(entry["order"]==version(o),"different order")
        text = entry["record"]["product"]
        totals["extra"][label] = measured(o,text,tests) if text else None
    return totals


if __name__=="__main__":
    r,order,versions = study()
    require(encode(r)==read(Path("records/e236/receiver.json")),"changed reconstruction")
    result = score(Path(sys.argv[1]),order,versions) if sys.argv[1:] else sampling(order,versions)
    sys.stdout.buffer.write(encode(result))
