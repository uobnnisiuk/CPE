"""Post-seal diagnostic: set inclusion in both directions, never a production tool."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import refine, smt
from cpe.studio.lineage import Lineage
from study_workshop import ordered


def coverage(fields, accepted, evidence):
    result = evidence["result"]
    report = dict(formula=version(evidence["source"]),status=result["status"])
    terms = refine.assertions(fields,evidence)
    if not terms:
        return report
    if report["status"]=="sat":
        report["first_witness_valid"] = result["model"] in accepted
    # Anonymous acceptance sets are fixed before any production. No examples in report.
    permitted = ["(or "+" ".join("(and "+" ".join(
        f"(= {k} {x[k]})" for k in fields)+")" for x in accepted)+")"]
    for key,lhs,rhs in [("extra",terms,permitted),("lost",permitted,terms)]:
        answer = smt.run(refine.separation(fields,lhs,rhs))
        report[key] = answer["status"]
    report["exact"] = (report["extra"]==report["lost"]=="unsat"
        if {report["extra"],report["lost"]} <= {"sat","unsat"} else None)
    return report


def study(era, private):
    require(era in ("e138","e139","e141","e142","e144","e145","e146","e147","e149","e150","e151","e152","e157","e159","e177"),"cohort")
    base = Path("records")/era
    grades = decode(read(base/"results.json"))
    pins = decode(read(Path("examples")/era/"criteria.json"))
    output = {}
    for mode,rows in grades["arms"].items():
        with ZipFile(base/(mode+".zip")) as z:
            for key in sorted(rows):
                order = decode(z.read(key+"/input.json"))
                path = private/(key+".exam.json")
                raw = read(path)
                require(digest(raw)==pins[path.name],"changed criteria")
                accepted = decode(raw)
                data = decode(z.read(key+"/runs/job/g3.json"))["material"]
                trace = []
                if data:
                    graph = Lineage(**data["trial_graph"])
                    graph.check()
                    for node in ordered(graph):
                        if node["kind"]=="formulation":
                            trace.append(coverage(order["fields"],accepted,node["value"]))
                output.setdefault(key,{})[mode] = trace
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(sys.argv[1],Path(sys.argv[2]))))
