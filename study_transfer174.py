"""Post-seal only. Researcher chooses the factors, never submitted for shipment."""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode,digest,encode,read,require
from cpe.studio import lab_worker
from cpe.studio.workshop import combine
from study_movement153 import outcomes
from study_outcome import receipts
from studio_evidence import criteria,snapshot

ROOT = Path("records/e174")


def study(exam=None):
    order,data,_ = receipts(ROOT,"tracepair","t1")
    first,attempt,local,final = data["attempts"]
    name = "light_display"
    require(attempt["selected"]==1 and final["selected"]==4 and
            attempt["units"][name]==local["units"][name]==final["units"][name],
            "no observed carryover")
    record = decode(read(ROOT/"observations.json"))["t1"]
    code, = [e["details"]["response"]["text"] for e in record["session"]["events"]
             if e["event"]=="Inference"]
    update = decode(code.encode())
    # Bind to the actual expressions. The alternate input origin is irrelevant
    # for the array initializer, but would matter if copying update indices.
    donor = final["units"]["dim_panes"]
    assignment, = [s for s in donor.splitlines() if s.startswith("    pane_light = ")]
    literal = assignment.split("=",1)[1].split("#")[0].strip()
    require(literal=="[100] * 9" and update["lineA"]=="11" and record["proposal"]["lineA"]=="17",
            "factor drift")
    labels = dict(A=assignment.split("#")[0].strip(),B=update["codeA"],C=record["proposal"]["codeA"])
    base = first["units"][name].splitlines()
    expected = order["api"][0]["tests"]
    require(order["api"][0]["name"]==name and base[1].strip()=="panes = [0] * 9","wrong interface")
    if exam:
        source = Path("examples/e174")
        requests = {r["key"]:read(source/(r["key"]+".json"))
                    for r in decode(read(source/"manifest.json"))["orders"]}
        tests = decode(snapshot(exam,criteria(source,requests))["t1.exam.json"])
    rows = {}
    for a,b,c in product((False,True),repeat=3):
        lines = base.copy()
        if a:
            lines[1] = "    panes = "+literal
        if b:
            lines[10] = "            "+labels["B"]
        if c:
            lines[16] = "            "+labels["C"]
        unit = "\n".join(lines)+"\n"
        text = combine(final,name,unit)
        if c and not a and not b:
            require(unit==final["units"][name],"C is not the retained public attempt")
        label = "".join(k for k,take in zip("ABC",[a,b,c]) if take) or "base"
        passed = outcomes(order,text,{api["name"]:api["tests"] for api in order["api"]})
        require(passed is not None and passed.issuperset(range(5,9)),"sibling regression")
        matches = []
        public = []
        for i,test in enumerate(expected,1):
            res = lab_worker.run({"product.py":text},name,test["args"][0],trace=False)
            require(res["ok"] and len(res["value"])==len(test["expected"])==8,"alignment")
            public.append(res["value"])
            matches.extend([[i,j] for j,(x,y) in enumerate(zip(res["value"],test["expected"]),1)
                            if type(x) is int and x==y])
        example = lab_worker.run({"product.py":text},name,["1 8 50"],trace=True)
        require(example["ok"],"unobserved probe")
        if exam:
            checks = outcomes(order,text,tests)
            require(checks is not None,"partial independent run")
            rows[label] = dict(product=digest(text.encode()),passed=len(checks),cases=sum(map(len,tests.values())))
        else:
            rows[label] = dict(product=digest(text.encode()),public=sorted(passed),matched=matches,
                               readings=public,half=example)
    return dict(expressions=labels,results=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
