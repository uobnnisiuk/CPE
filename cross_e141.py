"""Known cases only. Keep the operation prompt fixed when ablating failed attempts."""
import ast
import inspect
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import ground, smt, workshop
from cpe.studio.lineage import Lineage
from cpe.studio.design import read_design
from cpe.studio.instruments import compact
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts
from study_workshop import ordered

ROOT = Path("records/e138")


def probes(existing=None):
    rows = {"z1":{},"z2":{}}
    def run(key, name, prompt, seed, maximum, project):
        old = existing[key][name] if existing else None
        rows[key][name] = trial(encode(order),name,(prompt,seed),old,
                                maximum=maximum,projection=project)

    order,data,_ = receipts(ROOT,"refine","z1")
    fields = order["fields"]
    attempts = [node["value"]["result"] for node in ordered(Lineage(**data["trial_graph"]))
                if node["kind"]=="formulation"]
    require(len(attempts)==2 and all(r["status"]=="sat" for r in attempts),"disputed pair")
    # Reuse the literal chunks of the actual blinded task, never execute an AST.
    question, = [n.value for n in ast.walk(ast.parse(inspect.getsource(ground.develop)))
                 if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)
                 and n.targets[0].id=="question"]
    task = question.left.left.value+compact(fields)+question.right.value
    text = workshop.experiment_prompt(order,"probe",[],{},task).replace(
        "with xs=[]","with xs=an integer list in field order",1)
    msg = dict(format="python",start=ground.HEADER,text=text.replace("<|","< |"))

    def compare(cell,reply):
        observations = []
        for r in attempts:
            raw = cell.tool("L1",workshop.DEVICE.spec,{"probe.py":ground.HEADER+reply},
                            "probe",[r["model"][k] for k in fields])
            observations.append(ground.checks(raw))
        a,b = observations
        if not a or not b or a.keys()!=b.keys() or all(a.values())==all(b.values()):
            return ""
        return encode(attempts[0 if all(a.values()) else 1]["model"]).decode()

    for seed in (74,75,76):
        run("z1","source"+str(seed),msg,seed,1200,compare)

    order,_,calls = receipts(ROOT,"translate","z2")
    prefix = "".join("(declare-const "+k+" Int)\n" for k in order["fields"])

    def project(cell,reply):
        source = prefix+original["start"]+reply
        answer = cell.tool("L1",smt.DEVICE.spec,source)
        if answer["status"]=="unknown":
            answer = cell.tool("L1",smt.DEVICE.spec,source,"simple")
        if answer["status"]!="sat":
            return ""
        product = encode({k:answer["model"][k] for k in order["fields"]}).decode()
        return product if read_design(order,product) else ""

    for call in calls[-2:]:
        seed = call["seed"]
        original = call["message"]
        before,rest = original["text"].split("Inconclusive attempt: ")
        _,after = rest.split("\nThe integer declarations below already exist.")
        require(call["node"]=="constraints" and seed in (74,75) and after.endswith(prefix),
                "unexpected retry")
        ablated = dict(original,text=before+"\nThe integer declarations below already exist."+after)
        run("z2","omit"+str(seed),ablated,seed,call["maximum"],project)
    return rows


def assess(rows,exam):
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    return {key:{name:evaluate(decode(read(Path("examples/e138")/(key+".json"))),row["product"],
                               decode(tests[key+".exam.json"])) for name,row in plans.items()}
            for key,plans in rows.items()}


if __name__=="__main__":
    cmd,path,*args = sys.argv[1:]
    path = Path(path)
    if cmd=="generate":
        require(not path.exists(),"existing file")
        save_new(path,encode(probes()))
    elif cmd=="grade":
        rows = decode(read(path))
        require(probes(rows)==rows,"replay")
        save_new(Path(args[1]),encode(dict(rows=rows,grades=assess(rows,Path(args[0])))))
    elif cmd=="check":
        data = decode(read(path))
        rows = data["rows"]
        require(probes(rows)==rows,"replay")
        if args:
            require(data["grades"]==assess(rows,Path(args[0])),"scores")
        sys.stdout.buffer.write(encode({k:{m:dict(
            passed=data["grades"][k][m]["verdict"]=="Pass",available=bool(v["product"]),
            tokens=v["input"]+v["output"],wall_ns=v["wall_ns"]) for m,v in a.items()}
            for k,a in rows.items()}))
    else:
        raise ValueError(cmd)
