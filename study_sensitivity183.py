"""Counterfactual ordering and out-of-menu replay, after all decisions are sealed."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import candidates, design, lab_worker
from study_outcome import receipts
from study_workshop import Lineage, ordered


def study(root, key, grades):
    pool, tests = {}, {}

    def register(row, status):
        if row is None:
            return
        require(type(status) is bool and pool.setdefault(version(row),(row,status))==(row,status),
                "inconsistent individual grade")

    for arm, grade in grades.items():
        if not grade:
            continue
        order, material, _ = receipts(root,arm,key)
        register(design.read_design(order,material["first"]),grade["initial"])
        graph = Lineage(**material["trial_graph"])
        graph.check()
        solutions = iter(grade["solutions"])
        for node in ordered(graph):
            kind,v = node["kind"],node["value"]
            if kind=="formulation":
                within = None
                result = v["result"]
                if result["status"]=="sat":
                    answer = next(solutions)
                    require(answer["formula"]==version(v["source"]),"wrong solution")
                    for name,valid in answer["valid"].items():
                        register(design.projection(order,result[name]),valid)
            elif kind=="binding":
                within = v["result"]["status"]
            elif kind=="comparison":
                files = graph.get(v["program"])["value"]["files"]
                tests.setdefault(arm,(order,files,[]))[2].append((v,within))
        require(next(solutions,None) is None,"unlinked solution")

    report = {}
    for arm,(order,files,turns) in tests.items():
        seen,measured,swaps = set(),{},[]
        for v,within in turns:
            ids = {k:version(r) for k,r in v["rows"].items()}
            seen.update(ids.values())
            for k in v["samples"]:
                measured[ids[k]] = v["checks"][k]
            if not {"model","alternative"} <= ids.keys() or ids["model"]==ids["alternative"]:
                continue
            swap = {"model":"alternative","alternative":"model","current":"current"}
            checks = {k:v["checks"][swap[k]] for k in ("current","model","alternative") if k in ids}
            pick = (candidates.joint_choice(checks,within) if arm.startswith("basejoint")
                    else candidates.decide(checks))
            def status(label):
                return pool[ids[label]][1] if label in ids else None
            swaps.append(dict(before=v["choice"],after=swap.get(pick,pick),
                              valid_before=status(v["choice"]),valid_after=status(swap.get(pick,pick))))
        counts = {}
        for name,subset in (("menu",seen),("outside",pool.keys()-seen)):
            stat = dict(n=len(subset),positive=0,unobserved=0,false_positive=0,false_negative=0)
            for uid in sorted(subset):
                proposal,valid = pool[uid]
                stat["positive"] += valid
                xs = [proposal[k] for k in order["fields"]]
                check = candidates.boolean(lab_worker.run(files,"probe",xs))
                if uid in measured:
                    require(check==measured[uid],"changed observation")
                if check is None:
                    stat["unobserved"] += 1
                elif valid!=check["feasible"]:
                    stat["false_negative" if valid else "false_positive"] += 1
            counts[name] = stat
        report[arm] = dict(program=version(files),swaps=swaps,**counts)
    return dict(n=len(pool),instruments=report)


def report(era):
    root = Path("records")/era
    return {k:study(root,k,g) for k,g in decode(read(root/"selection.json")).items()}


if __name__=="__main__":
    sys.stdout.buffer.write(encode({era:report(era) for era in ("e182","e183")}))
