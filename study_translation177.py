"""Offline consequences of the plotter proposals. No input reaches a producer."""
from itertools import accumulate, product
import sys
from pathlib import Path

from cpe.plant import decode, encode, read, require, version
from cpe.studio import smt
from cpe.studio.design import read_design
from cpe.studio.lineage import Lineage
from cross_plot177 import MODES, ROOT, checked, plans
from study_outcome import receipts
from study_workshop import ordered
from study_fidelity import coverage
from studio_evidence import snapshot


def use(values):
    if not values:
        return None
    a,b,c,d = (values[k] for k in ("ne","se","sw","nw"))
    x = list(accumulate([2*a, b, -3*c, -d],initial=0))
    y = list(accumulate([a, -2*b, -c, 3*d],initial=0))
    return dict(end=[x[-1],y[-1]], width=max(x)-min(x), height=max(y)-min(y),
                in_range=all(1<=v<=9 for v in (a,b,c,d)))


def originals():
    result = {}
    for mode in (*MODES,"basefree","midfree","largefree"):
        order, data, _ = receipts(ROOT,mode,"f2")
        info = result[mode] = dict(first=use(read_design(order,data["first"])),
                                   retained=use(read_design(order,data["current"])), formulas=[])
        for node in ordered(Lineage(**data["trial_graph"])):
            if node["kind"]!="formulation":
                continue
            evidence = node["value"]
            source, reply = evidence["source"], evidence["result"]
            row = dict(formula=version(source), status=reply["status"], witness=use(reply.get("model")))
            if mode=="midtrans":
                # Add only the original per-leg bounds to the actual recorded text.
                amended = source+"".join(
                    f"\n(assert (and (<= 1 {k}) (<= {k} 9)))" for k in order["fields"])
                a,b = (smt.run(amended,engine) for engine in ("default","simple"))
                row["bounded"] = dict(default=a["status"],simple=b["status"],
                                      witness=use(b.get("model")))
            info["formulas"].append(row)
    return result


def mapping_matches(accepted):
    # Independently replay the moves over the full ordered domain, then compare
    # the ordinary mathematical relations used ONLY in the assistance condition.
    supported = set()
    for a,b,c,d in product(range(1,10),repeat=4):
        values = dict(ne=a,se=b,sw=c,nw=d)
        actual = use(values)
        physical = (actual["end"] == [0,0] and 14<=actual["width"]<=21
                    and 12<=actual["height"]<=17)
        model = (2*a+b == 3*c+d and a+3*d == 2*b+c
                 and 14<=2*a+b<=21 and 12<=2*b+c<=17)
        require(physical==model, "assistance does not represent motion")
        if physical:
            supported.add(version(values))
    require(supported=={version(v) for v in accepted}, "acceptance mismatch")
    return True


def controlled(path, exam):
    records = checked(path)
    accepted = decode(snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])["f2.exam.json"])
    result = dict(rechecked_mapping=mapping_matches(accepted))
    for mode in MODES:
        for label,order,msg in plans(mode):
            run = records[mode][label]
            fields = order["fields"]
            call, = [e["details"] for e in run["events"] if e["event"]=="Inference"]
            response = call["response"]
            require(call["message"]==msg and call["maximum"]==1150 and response["seed"]==73,
                    "changed constraint prompt")
            source = ("".join("(declare-const "+k+" Int)\n" for k in fields)+
                      msg["start"]+response["text"])
            tools = [e["details"]["result"] for e in run["events"] if e["event"]=="Tool"]
            result.setdefault(mode,{})[label] = dict(
                outcomes=[t["status"] for t in tools], limited=response["limit"],
                semantics=coverage(fields,accepted,dict(source=source,result=tools[-1])),
                actual=use(read_design(order, run["product"])))
    return result


if __name__=="__main__":
    report = originals() if len(sys.argv)==1 else controlled(Path(sys.argv[1]),Path(sys.argv[2]))
    sys.stdout.buffer.write(encode(report))
