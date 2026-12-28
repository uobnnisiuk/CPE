"""Post-seal comparisons. No substitutions. Reuse public candidate judgments only."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require, version
from cpe.studio import candidates
from study_candidates182 import generation, match
from study_outcome import receipts
from study_workshop import Lineage, ordered


def decisions(root, arm, key, record):
    if not record:
        return []
    _,material,_ = receipts(root,arm,key)
    graph = Lineage(**material["trial_graph"])
    graph.check()
    turns = []
    sat = -1
    for node in ordered(graph):
        kind,v = node["kind"],node["value"]
        if kind=="formulation":
            within = None
            if v["result"]["status"]=="sat":
                sat += 1
        elif kind=="binding":
            within = v["result"]["status"]
        elif kind=="comparison":
            require(sat>=0,"no model")
            row = record["solutions"][sat]["comparison"]
            # Recover the declared ranking order. Serialized G3 maps are key-sorted.
            checks = {k:v["checks"][k] for k in ("current","model","alternative") if k in v["rows"]}
            plain = candidates.decide(checks)
            joint = candidates.joint_choice(checks,within)
            observed = joint if arm.startswith("basejoint") else plain
            require(observed==v["choice"]==row["choice"],"mismatched turn")
            evidence = dict(within=within,rows=v["rows"],checks=checks,
                            implementation=graph.get(v["program"])["value"],
                            executions={k:graph.get(ref)["value"] for k,ref in v["samples"].items()})
            turns.append(dict(input=version(evidence),within=within,original=plain,joint=joint,
                              changed=plain!=joint,original_valid=row["actual"].get(plain),
                              joint_valid=row["actual"].get(joint)))
    return turns


def prefix(root, arm, key):
    with ZipFile(root/(arm+".zip")) as archive:
        return generation(map(decode,archive.read(key+"/runs/job/events.jsonl").splitlines()))


def report():
    old, new = {}, {}
    for era in ("e182","e183"):
        root = Path("records")/era
        grades = decode(read(root/"selection.json"))
        for key,arms in grades.items():
            for seed in ("a","b"):
                def inspect(style):
                    arm = "base"+style+seed
                    return decisions(root,arm,key,arms[arm])
                name = key+"-"+seed
                if era=="e182":
                    old[name] = {s:inspect(s) for s in ("probe","scope")}
                else:
                    a,b = inspect("probe"),inspect("joint")
                    pair = match(prefix(root,"baseprobe"+seed,key),prefix(root,"basejoint"+seed,key))
                    pair["joint_sat"] = pair["probe_sat"]
                    pair["probe_sat"] = pair.pop("plain_sat")
                    new[name] = dict(probe=a,joint=b,same_observation=(a==b if a and b else None),
                                     generation=pair)
    return dict(counterfactual=old,replication=new)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
