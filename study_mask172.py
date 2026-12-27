"""Post-seal diagnostic on an old mixed calculation. Never used by production."""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import digest, encode, require
from cpe.studio.interventions import omissions
from study_outcome import receipts
from study_parts168 import run
from study_movement153 import outcomes


def study():
    order, data, _ = receipts(Path("records/e170"), "renewlong", "u1")
    name = "pass_rates"
    donor, item = [data["attempts"][k-1] for k in (4,13)]
    # Carry over just the conversion from the earlier candidate, with local binding.
    express = "int(percentage // 1)"
    previous = "int(pass_percentage // 100 * 100)"
    require(express in donor["units"][name] and item["text"].count(previous)==1,"binding drift")
    update = next(t for e,t in omissions(order,item) if e["line"]==10 and e["unit"]==name)
    cases = {a["name"]:a["tests"] for a in order["api"]}
    rows = []
    for omit,convert in product([False,True],repeat=2):
        text = update if omit else item["text"]
        if convert:
            text = text.replace(previous,express.replace("percentage","pass_percentage"))
        checked, matches = [], []
        for i,test in enumerate(cases[name],1):
            xs,expected = test["args"][0],test["expected"]
            actual = run(text,name,tuple(xs))
            require(actual["ok"] and len(actual["value"])==len(expected)==len(xs),"alignment")
            checked.append(actual["value"])
            matches.extend([[i,j] for j,(a,b) in enumerate(zip(actual["value"],expected),1)
                            if type(a) is int and a==b])
        rows.append(dict(omit=omit,convert=convert,product=digest(text.encode()),
                         public=sorted(outcomes(order,text,cases)),outputs=checked,matches=matches))
    return rows


def probes():
    # New inputs derived after the runs from the original rules. No exam data.
    rows = []
    for key,name,inputs in [
            ("v1","morning_blockers",[[2,1],[3,2,1]]),
            ("v2","serve_log",[list("ALAA"),list("AAAAAA")])]:
        root = Path("records/e172")
        order,a,_ = receipts(root,"omittrial",key)
        other,b,_ = receipts(root,"retrywhole",key)
        require(order==other and a["current"]==b["current"],"different final products")
        sources = [a["current"]]
        if key=="v1":
            sources.insert(0,a["attempts"][1]["text"])
        for text in sources:
            for xs in inputs:
                observed = run(text,name,tuple(xs))
                require(observed["ok"],"unobserved")
                rows.append(dict(key=key,product=digest(text.encode()),name=name,xs=xs,
                                 value=observed["value"]))
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(dict(old=study(),new=probes())))
