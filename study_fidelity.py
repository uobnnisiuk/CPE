"""Post-seal diagnostic: set inclusion in both directions, never a production tool."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import design, refine, smt
from cpe.studio.lineage import Lineage
from study_workshop import ordered


def decision(source):
    """Post-seal only. Do not change a formula or include a witness in the report."""
    from cpe.studio import alternate178
    answer = smt.run(source)
    if answer["status"]=="unknown":
        answer = smt.run(source,"simple")
    if answer["status"] in ("unavailable","unknown"):
        answer = alternate178.run(source)
    return answer["status"]


def coverage(fields, accepted, evidence, *, extended=False):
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
        source = refine.separation(fields,lhs,rhs)
        report[key] = decision(source) if extended else smt.run(source)["status"]
    if extended:
        # Even a wrong first witness may come from a partly useful formula.
        # Ask about a common solution without publishing any private designs.
        if report["status"]=="unsat":
            report["intersection"] = "unsat"
        elif report["first_witness_valid"]:
            report["intersection"] = "sat"
        else:
            source = evidence["source"]
            from cpe.studio import smt_worker
            _, script = smt_worker.constraints(source)
            report["intersection"] = decision(script.decode()+"\n(assert "+permitted[0]+")")
    report["exact"] = (report["extra"]==report["lost"]=="unsat"
        if {report["extra"],report["lost"]} <= {"sat","unsat"} else None)
    return report


def witness(order, accepted, assignment):
    """Test only the public fields, independently of whole-formula coverage."""
    product = design.projection(order,assignment)
    return product in accepted if product is not None else None


def study(era, private):
    require(era in ("e138","e139","e141","e142","e144","e145","e146","e147","e149","e150","e151","e152","e157","e159","e177","e179","e180","e182","e183","e184","e186","e187","e189","e191"),"cohort")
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
                            evidence = node["value"]
                            entry = coverage(order["fields"],accepted,evidence,
                                             extended=era in ("e179","e180","e182","e183","e184","e186","e187","e189","e191"))
                            if era in ("e183","e184","e186","e187","e189","e191"):
                                result = evidence["result"]
                                if result["status"]=="sat":
                                    entry["first_witness_valid"] = witness(order,accepted,result["model"])
                                entry["alternative_valid"] = witness(order,accepted,result.get("alternative"))
                            elif era in ("e180","e182"):
                                alternative = evidence["result"].get("alternative")
                                entry["alternative_valid"] = (alternative in accepted
                                                              if alternative is not None else None)
                            trace.append(entry)
                output.setdefault(key,{})[mode] = trace
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(sys.argv[1],Path(sys.argv[2]))))
